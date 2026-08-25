"""
Dashboard state manager service.
Stores and updates the live dashboard state for each dataset in PostgreSQL.
"""
import json
import logging
import numpy as np
from datetime import datetime
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models.schemas import DashboardState

logger = logging.getLogger(__name__)


def _sanitize(obj):
    """Recursively convert numpy scalars to Python native types."""
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj

def get_dashboard_state(db: Session, dataset_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve the current dashboard state for a dataset."""
    record = db.query(DashboardState).filter(DashboardState.dataset_id == dataset_id).first()
    if not record:
        return None
    return {
        "dataset_id": dataset_id,
        "kpis": record.kpis or [],
        "charts": record.charts or [],
        "filters": record.filters or [],
        "active_filters": record.active_filters or {},
        "active_analysis": record.active_analysis,
        "insight_panel": record.insight_panel,
        "updated_at": str(record.updated_at),
    }


def save_dashboard_state(
    db: Session,
    dataset_id: str,
    kpis: list,
    charts: list,
    filters: list,
) -> DashboardState:
    """Create the initial dashboard state after the upload pipeline."""
    kpis_clean = _sanitize(kpis)
    charts_clean = _sanitize(charts)
    filters_clean = _sanitize(filters)
    existing = db.query(DashboardState).filter(DashboardState.dataset_id == dataset_id).first()
    if existing:
        existing.kpis = kpis_clean
        existing.charts = charts_clean
        existing.filters = filters_clean
        existing.updated_at = datetime.utcnow()
        db.commit()
        return existing

    record = DashboardState(
        dataset_id=dataset_id,
        kpis=kpis_clean,
        charts=charts_clean,
        filters=filters_clean,
        active_filters={},
        active_analysis=None,
        insight_panel=None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update_dashboard_from_analysis(
    db: Session,
    dataset_id: str,
    active_analysis: Dict,
    insight_panel: str,
    chart_updates: Optional[list] = None,
    filter_updates: Optional[Dict] = None,
) -> DashboardState:
    """Update the dashboard state after a successful chat query."""
    record = db.query(DashboardState).filter(DashboardState.dataset_id == dataset_id).first()
    if not record:
        raise ValueError(f"No dashboard state for dataset {dataset_id}")

    record.active_analysis = active_analysis
    record.insight_panel = insight_panel
    if chart_updates:
        record.charts = chart_updates
    if filter_updates:
        record.active_filters = filter_updates
    record.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(record)
    return record
