"""
Product Agent — breaks down metrics by product-level dimensions.
"""
import logging
import pandas as pd
from app.graph.state import DataPilotState
from app.tools.statistics_tools import category_breakdown
from app.tools.pandas_tools import top_n

logger = logging.getLogger(__name__)


def product_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Analyze metrics broken down by product/SKU dimensions.
    Updates: tool_results["product"]
    """
    logger.info("[ProductAgent] Running product analysis")
    plan = state.get("analysis_plan", {})
    tool_results = dict(state.get("tool_results", {}))
    results = {}

    try:
        metadata = state.get("dataset_metadata", {})
        dimensions = metadata.get("dimensions", [])
        primary = plan.get("primary_measure")

        product_keywords = ["product", "sku", "item", "name", "brand", "model"]
        product_cols = [
            d for d in dimensions
            if any(kw in d.lower() for kw in product_keywords) and d in df.columns
        ]

        if not product_cols:
            # Use a dimension with moderate cardinality (5–100 unique values)
            for d in dimensions:
                if d in df.columns and 5 <= df[d].nunique() <= 100:
                    product_cols = [d]
                    break

        if primary and primary in df.columns:
            for prod_col in product_cols[:2]:
                results[f"top_{prod_col}"] = top_n(df, prod_col, primary, n=10)
                results[f"breakdown_{prod_col}"] = category_breakdown(df, prod_col, primary, top_n=10)

        tool_results["product"] = results
        return {**state, "tool_results": tool_results}

    except Exception as e:
        logger.error(f"[ProductAgent] Error: {e}")
        tool_results["product"] = {"error": str(e)}
        return {**state, "tool_results": tool_results}
