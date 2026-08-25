"""
Statistics Agent — computes correlations, distributions, and statistical summaries.
"""
import logging
import pandas as pd
from app.graph.state import DataPilotState
from app.tools.statistics_tools import (
    correlation_analysis,
    distribution_summary,
    category_breakdown,
)

logger = logging.getLogger(__name__)


def statistics_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Run statistical analysis based on the plan.
    Updates: tool_results["statistics"]
    """
    logger.info("[StatisticsAgent] Running statistical analysis")
    plan = state.get("analysis_plan", {})
    tool_results = dict(state.get("tool_results", {}))
    results = {}

    try:
        primary = plan.get("primary_measure")
        secondary = plan.get("secondary_measures", [])
        metadata = state.get("dataset_metadata", {})
        measures = metadata.get("measures", [])
        dimensions = metadata.get("dimensions", [])

        # Distribution of primary measure
        if primary and primary in df.columns:
            results["distribution"] = distribution_summary(df, primary)

        # Correlation between primary and secondary measures
        for sec_measure in secondary[:2]:
            if sec_measure in df.columns and primary and primary in df.columns:
                key = f"correlation_{primary}_vs_{sec_measure}"
                results[key] = correlation_analysis(df, primary, sec_measure)

        # Auto-correlate primary measure with all other measures
        if primary and primary in df.columns and len(measures) > 1:
            other_measures = [m for m in measures if m != primary and m in df.columns][:3]
            for m in other_measures:
                key = f"correlation_{primary}_vs_{m}"
                if key not in results:
                    results[key] = correlation_analysis(df, primary, m)

        tool_results["statistics"] = results
        return {**state, "tool_results": tool_results}

    except Exception as e:
        logger.error(f"[StatisticsAgent] Error: {e}")
        tool_results["statistics"] = {"error": str(e)}
        return {**state, "tool_results": tool_results}
