"""
Trend Agent — detects trends and anomalies in time-series data.
"""
import logging
import pandas as pd
from app.graph.state import DataPilotState
from app.tools.statistics_tools import detect_trend, detect_anomalies

logger = logging.getLogger(__name__)


def trend_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Detect trends and anomalies in time-based data.
    Updates: tool_results["trend"]
    """
    logger.info("[TrendAgent] Running trend analysis")
    plan = state.get("analysis_plan", {})
    tool_results = dict(state.get("tool_results", {}))
    results = {}

    try:
        metadata = state.get("dataset_metadata", {})
        time_cols = metadata.get("time_columns", [])
        primary = plan.get("primary_measure")
        measures = metadata.get("measures", [])

        if not time_cols:
            tool_results["trend"] = {"note": "No time column found for trend analysis"}
            return {**state, "tool_results": tool_results}

        date_col = time_cols[0]

        # Trend for primary measure
        if primary and primary in df.columns:
            results["trend_monthly"] = detect_trend(df, date_col, primary, freq="M")
            results["anomalies"] = detect_anomalies(df, primary)

        # Trend for top measures
        for measure in measures[:2]:
            if measure != primary and measure in df.columns:
                results[f"trend_{measure}"] = detect_trend(df, date_col, measure, freq="M")

        tool_results["trend"] = results
        return {**state, "tool_results": tool_results}

    except Exception as e:
        logger.error(f"[TrendAgent] Error: {e}")
        tool_results["trend"] = {"error": str(e)}
        return {**state, "tool_results": tool_results}
