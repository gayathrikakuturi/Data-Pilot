"""
Upload route — handles CSV/Excel file upload, runs the LangGraph upload pipeline,
and stores the results in PostgreSQL.
"""
import os
import uuid
import logging
import time
from flask import Blueprint, request, jsonify, current_app
import pandas as pd

from app.models.database import SessionLocal
from app.services.preprocessing import preprocess_dataframe
from app.services.dataset_service import save_dataset_to_db, save_metadata
from app.services.dashboard import save_dashboard_state
from app.graph.workflow import run_upload_pipeline

logger = logging.getLogger(__name__)
upload_bp = Blueprint("upload", __name__)

UPLOAD_FOLDER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "uploads"
)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


ALLOWED_EXTENSIONS = {
    "csv", "tsv",                          # Delimited text
    "xlsx", "xls", "xlsm", "xlsb",         # Excel variants
    "json",                                # JSON (records or orient)
    "parquet", "feather",                  # Columnar formats
}

def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@upload_bp.route("/api/upload", methods=["POST"])
def upload_dataset():
    """
    POST /api/upload
    Accepts: multipart/form-data with file field "file"
    Returns: { dataset_id, quality_score, quality_label, row_count, column_count, columns, dashboard_ready }
    """
    start_time = time.time()

    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not _allowed_file(file.filename):
        supported = ", ".join(sorted(ALLOWED_EXTENSIONS))
        return jsonify({"error": f"Unsupported format. Supported: {supported}"}), 400

    # Save raw upload
    stored_filename = f"{uuid.uuid4()}_{file.filename}"
    raw_path = os.path.join(UPLOAD_FOLDER, stored_filename)
    file.save(raw_path)
    file_size = os.path.getsize(raw_path)

    try:
        ext = file.filename.rsplit(".", 1)[1].lower()
        # Read based on file extension
        if ext == "csv":
            df_raw = pd.read_csv(raw_path, encoding="utf-8", encoding_errors="replace")
        elif ext == "tsv":
            df_raw = pd.read_csv(raw_path, sep="\t", encoding="utf-8", encoding_errors="replace")
        elif ext in {"xlsx", "xlsm"}:
            df_raw = pd.read_excel(raw_path, engine="openpyxl")
        elif ext == "xls":
            df_raw = pd.read_excel(raw_path, engine="xlrd")
        elif ext == "xlsb":
            df_raw = pd.read_excel(raw_path, engine="pyxlsb")
        elif ext == "json":
            df_raw = pd.read_json(raw_path)
        elif ext == "parquet":
            df_raw = pd.read_parquet(raw_path)
        elif ext == "feather":
            df_raw = pd.read_feather(raw_path)
        else:
            return jsonify({"error": f"Unsupported file format: .{ext}"}), 400

        if df_raw.empty:
            return jsonify({"error": "Uploaded file is empty"}), 400

        if len(df_raw) > 500_000:
            return jsonify({"error": "Dataset too large. Maximum 500,000 rows."}), 400

        # Preprocessing (deterministic)
        df_clean, preprocess_report = preprocess_dataframe(df_raw)

        # Save to DB
        db = SessionLocal()
        try:
            dataset_record = save_dataset_to_db(
                db, file.filename, stored_filename, df_clean, file_size
            )
            dataset_id = dataset_record.id

            # Run LangGraph upload pipeline
            final_state = run_upload_pipeline(df_clean, dataset_id)

            # Save metadata and quality results
            save_metadata(
                db,
                dataset_id,
                final_state.get("dataset_metadata", {}),
                final_state.get("quality_report", {}),
                final_state.get("quality_score", 0.0),
            )

            # Save initial dashboard state
            dashboard_state = final_state.get("dashboard_state", {})
            save_dashboard_state(
                db,
                dataset_id,
                dashboard_state.get("kpis", []),
                dashboard_state.get("charts", []),
                dashboard_state.get("filters", []),
            )

            quality_report = final_state.get("quality_report", {})
            elapsed = round((time.time() - start_time) * 1000)

            return jsonify({
                "dataset_id": dataset_id,
                "original_filename": file.filename,
                "row_count": len(df_clean),
                "column_count": len(df_clean.columns),
                "columns": list(df_clean.columns),
                "quality_score": final_state.get("quality_score", 0.0),
                "quality_label": quality_report.get("quality_label", "Unknown"),
                "dataset_summary": final_state.get("dataset_metadata", {}).get("dataset_summary", ""),
                "dimensions": final_state.get("dataset_metadata", {}).get("dimensions", []),
                "measures": final_state.get("dataset_metadata", {}).get("measures", []),
                "time_columns": final_state.get("dataset_metadata", {}).get("time_columns", []),
                "dashboard_ready": True,
                "processing_time_ms": elapsed,
                "preprocess_report": preprocess_report,
            }), 200

        finally:
            db.close()

    except Exception as e:
        logger.exception(f"Upload failed: {e}")
        return jsonify({"error": f"Processing failed: {str(e)}"}), 500
