"""
Dashboard route — returns the current dashboard state for a dataset.
"""
import logging
from flask import Blueprint, jsonify
from app.models.database import SessionLocal
from app.services.dashboard import get_dashboard_state
from app.services.dataset_service import get_dataset_record, get_metadata

logger = logging.getLogger(__name__)
dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/api/dashboard/<dataset_id>", methods=["GET"])
def get_dashboard(dataset_id: str):
    """
    GET /api/dashboard/<dataset_id>
    Returns the full dashboard state: KPIs, charts, filters, active analysis, insight panel.
    """
    db = SessionLocal()
    try:
        record = get_dataset_record(db, dataset_id)
        if not record:
            return jsonify({"error": "Dataset not found"}), 404

        dashboard = get_dashboard_state(db, dataset_id)
        if not dashboard:
            return jsonify({"error": "Dashboard not yet generated"}), 404

        meta = get_metadata(db, dataset_id)
        metadata = {}
        if meta:
            metadata = {
                "columns_info": meta.columns_info,
                "dimensions": meta.dimensions,
                "measures": meta.measures,
                "time_columns": meta.time_columns,
                "quality_score": meta.quality_score,
                "quality_report": meta.quality_report,
            }

        return jsonify({
            "dataset_id": dataset_id,
            "original_filename": record.original_filename,
            "row_count": record.row_count,
            "column_count": record.column_count,
            "metadata": metadata,
            "dashboard": dashboard,
        }), 200

    except Exception as e:
        logger.exception(f"Dashboard fetch failed: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()
