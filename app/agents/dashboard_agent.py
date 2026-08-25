"""
Dashboard Agent — combines Dashboard Planner and Dashboard Builder.
Uses the dataset metadata to auto-generate KPIs, charts, and filter specs.
This is deterministic (no LLM needed) — the schema already tells us what to visualize.
"""
import logging
import pandas as pd
from app.graph.state import DataPilotState
from app.tools.visualization_tools import (
    generate_initial_charts,
    generate_kpis,
    generate_filters,
)

logger = logging.getLogger(__name__)


def dashboard_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Build initial dashboard specs: KPIs, charts, filters.
    Updates: dashboard_state
    """
    logger.info(f"[DashboardAgent] Building dashboard for dataset {state.get('dataset_id')}")
    try:
        metadata = state.get("dataset_metadata", {})
        dimensions = metadata.get("dimensions", [])
        measures = metadata.get("measures", [])
        time_columns = metadata.get("time_columns", [])

        # Filter to columns that actually exist in the dataframe
        dimensions = [c for c in dimensions if c in df.columns]
        measures = [c for c in measures if c in df.columns]
        time_columns = [c for c in time_columns if c in df.columns]

        kpis = generate_kpis(df, measures)
        charts = generate_initial_charts(df, dimensions, measures, time_columns)
        filters = generate_filters(df, dimensions, time_columns)

        dashboard_state = {
            "dataset_id": state.get("dataset_id"),
            "kpis": kpis,
            "charts": charts,
            "filters": filters,
            "active_filters": {},
            "active_analysis": None,
            "insight_panel": None,
        }

        logger.info(f"[DashboardAgent] Generated {len(kpis)} KPIs, {len(charts)} charts, {len(filters)} filters")
        return {**state, "dashboard_state": dashboard_state}

    except Exception as e:
        logger.error(f"[DashboardAgent] Error: {e}")
        return {**state, "error": str(e), "dashboard_state": {}}
