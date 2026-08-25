"""
Category Agent — breaks down metrics by category dimension.
"""
import logging
import pandas as pd
from app.graph.state import DataPilotState
from app.tools.statistics_tools import category_breakdown
from app.tools.pandas_tools import top_n

logger = logging.getLogger(__name__)


def category_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Analyze metrics broken down by category-type dimensions.
    Updates: tool_results["category"]
    """
    logger.info("[CategoryAgent] Running category analysis")
    plan = state.get("analysis_plan", {})
    tool_results = dict(state.get("tool_results", {}))
    results = {}

    try:
        metadata = state.get("dataset_metadata", {})
        dimensions = metadata.get("dimensions", [])
        primary = plan.get("primary_measure")

        # Find category-like columns (low cardinality strings like "category", "type")
        cat_keywords = ["category", "type", "segment", "class", "group", "product_type"]
        cat_cols = [
            d for d in dimensions
            if any(kw in d.lower() for kw in cat_keywords) and d in df.columns
        ]
        # Fallback: use first 2 dimensions
        if not cat_cols:
            cat_cols = [d for d in dimensions[:2] if d in df.columns]

        if primary and primary in df.columns:
            for cat_col in cat_cols[:2]:
                results[f"breakdown_{cat_col}"] = category_breakdown(df, cat_col, primary, top_n=10)
                results[f"top_{cat_col}"] = top_n(df, cat_col, primary, n=10)

        tool_results["category"] = results
        return {**state, "tool_results": tool_results}

    except Exception as e:
        logger.error(f"[CategoryAgent] Error: {e}")
        tool_results["category"] = {"error": str(e)}
        return {**state, "tool_results": tool_results}
