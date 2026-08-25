"""
Quality Agent — runs the data quality report and quality score.
Purely deterministic: calls quality.py service, no LLM.
"""
import logging
from app.graph.state import DataPilotState
from app.services.quality import compute_quality_report

logger = logging.getLogger(__name__)


def quality_agent(state: DataPilotState, df) -> DataPilotState:
    """
    Compute quality report and score for the uploaded dataset.
    Updates: quality_report, quality_score
    """
    logger.info(f"[QualityAgent] Running for dataset {state.get('dataset_id')}")
    try:
        report, score = compute_quality_report(df)
        return {
            **state,
            "quality_report": report,
            "quality_score": score,
        }
    except Exception as e:
        logger.error(f"[QualityAgent] Error: {e}")
        return {**state, "error": str(e), "quality_report": {}, "quality_score": 0.0}
