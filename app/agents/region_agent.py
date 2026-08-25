"""
Region Agent — breaks down metrics by geographic/region dimensions.
"""
import logging
import pandas as pd
from app.graph.state import DataPilotState
from app.tools.statistics_tools import category_breakdown
from app.tools.pandas_tools import top_n

logger = logging.getLogger(__name__)


def region_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Analyze metrics broken down by region/geography dimensions.
    Updates: tool_results["region"]
    """
    logger.info("[RegionAgent] Running region analysis")
    plan = state.get("analysis_plan", {})
    tool_results = dict(state.get("tool_results", {}))
    results = {}

    try:
        metadata = state.get("dataset_metadata", {})
        dimensions = metadata.get("dimensions", [])
        primary = plan.get("primary_measure")

        # Find region-like columns
        region_keywords = ["region", "state", "city", "country", "location", "area", "zone", "territory"]
        region_cols = [
            d for d in dimensions
            if any(kw in d.lower() for kw in region_keywords) and d in df.columns
        ]

        if not region_cols:
            region_cols = [d for d in dimensions[2:4] if d in df.columns]

        if primary and primary in df.columns:
            for region_col in region_cols[:2]:
                results[f"breakdown_{region_col}"] = category_breakdown(df, region_col, primary, top_n=10)
                results[f"top_{region_col}"] = top_n(df, region_col, primary, n=10)

        tool_results["region"] = results
        return {**state, "tool_results": tool_results}

    except Exception as e:
        logger.error(f"[RegionAgent] Error: {e}")
        tool_results["region"] = {"error": str(e)}
        return {**state, "tool_results": tool_results}
