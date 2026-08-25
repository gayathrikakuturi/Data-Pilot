"""
Filter route — applies active filters to a dataset and returns updated KPIs + charts.
"""
import logging
import pandas as pd
from flask import Blueprint, request, jsonify
from app.models.database import SessionLocal
from app.services.dataset_service import load_dataset, get_metadata
from app.services.dashboard import _sanitize
from app.tools.visualization_tools import generate_kpis, generate_initial_charts

logger = logging.getLogger(__name__)
filter_bp = Blueprint("filter", __name__)


@filter_bp.route("/api/filter/<dataset_id>", methods=["POST"])
def apply_filters(dataset_id: str):
    """
    POST /api/filter/<dataset_id>
    Body: { filters: { column: [values] | { start, end } } }
    Returns: { kpis, charts, row_count, filtered }
    """
    data = request.get_json() or {}
    active_filters = data.get("filters", {})

    db = SessionLocal()
    try:
        df = load_dataset(db, dataset_id)
        meta = get_metadata(db, dataset_id)
        if not meta:
            return jsonify({"error": "Metadata not found"}), 404

        df_filtered = df.copy()

        for col, values in active_filters.items():
            if col not in df_filtered.columns:
                continue
            if isinstance(values, list) and values:
                # Multiselect — filter to selected values
                df_filtered = df_filtered[
                    df_filtered[col].astype(str).isin([str(v) for v in values])
                ]
            elif isinstance(values, dict):
                # Date range
                start = values.get("start")
                end = values.get("end")
                try:
                    df_filtered[col] = pd.to_datetime(df_filtered[col], errors="coerce")
                    if start:
                        df_filtered = df_filtered[df_filtered[col] >= pd.to_datetime(start)]
                    if end:
                        df_filtered = df_filtered[df_filtered[col] <= pd.to_datetime(end)]
                except Exception as e:
                    logger.warning(f"Date filter error on {col}: {e}")

        if df_filtered.empty:
            return jsonify({"kpis": [], "charts": [], "row_count": 0, "filtered": True}), 200

        metadata = {
            "dimensions": meta.dimensions or [],
            "measures": meta.measures or [],
            "time_columns": meta.time_columns or [],
        }

        kpis = generate_kpis(df_filtered, metadata["measures"])
        charts = generate_initial_charts(
            df_filtered,
            metadata["dimensions"],
            metadata["measures"],
            metadata["time_columns"],
        )

        return jsonify({
            "kpis": _sanitize(kpis),
            "charts": _sanitize(charts),
            "row_count": len(df_filtered),
            "filtered": True,
        }), 200

    except FileNotFoundError:
        return jsonify({"error": "Dataset file not found"}), 404
    except Exception as e:
        logger.exception(f"Filter failed: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        db.close()
