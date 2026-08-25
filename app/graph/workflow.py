"""
LangGraph workflow definitions for DataPilot.

Two graphs:
1. upload_pipeline  — runs on dataset upload
2. chat_pipeline    — runs on each user chat query
"""
import logging
import pandas as pd
from typing import Any
from langgraph.graph import StateGraph, END

from app.graph.state import DataPilotState
from app.agents.quality_agent import quality_agent
from app.agents.dataset_agent import dataset_agent
from app.agents.dashboard_agent import dashboard_agent
from app.agents.supervisor_agent import supervisor_agent
from app.agents.analysis_agent import analysis_agent
from app.agents.statistics_agent import statistics_agent
from app.agents.trend_agent import trend_agent
from app.agents.category_agent import category_agent
from app.agents.region_agent import region_agent
from app.agents.product_agent import product_agent
from app.agents.insight_agent import insight_agent
from app.agents.critic_agent import critic_agent, should_retry

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Upload Pipeline
# ---------------------------------------------------------------------------

def build_upload_pipeline(df: pd.DataFrame):
    """
    Build the upload pipeline graph.
    Nodes receive df via closure so LangGraph state stays clean.
    """

    def _quality(state: DataPilotState) -> DataPilotState:
        return quality_agent(state, df)

    def _dataset(state: DataPilotState) -> DataPilotState:
        return dataset_agent(state, df)

    def _dashboard(state: DataPilotState) -> DataPilotState:
        return dashboard_agent(state, df)

    graph = StateGraph(DataPilotState)
    graph.add_node("quality_agent", _quality)
    graph.add_node("dataset_agent", _dataset)
    graph.add_node("dashboard_agent", _dashboard)

    graph.set_entry_point("quality_agent")
    graph.add_edge("quality_agent", "dataset_agent")
    graph.add_edge("dataset_agent", "dashboard_agent")
    graph.add_edge("dashboard_agent", END)

    return graph.compile()


def run_upload_pipeline(df: pd.DataFrame, dataset_id: str) -> DataPilotState:
    """Run the upload pipeline and return the final state."""
    pipeline = build_upload_pipeline(df)
    initial_state: DataPilotState = {
        "dataset_id": dataset_id,
        "dataset_metadata": {},
        "quality_report": {},
        "quality_score": 0.0,
        "dashboard_state": {},
        "user_query": "",
        "conversation_history": [],
        "analysis_plan": {},
        "tool_results": {},
        "insights": "",
        "validation_result": {},
        "final_response": "",
        "retry_count": 0,
        "error": None,
    }
    logger.info(f"[UploadPipeline] Starting for dataset {dataset_id}")
    result = pipeline.invoke(initial_state)
    logger.info(f"[UploadPipeline] Complete for dataset {dataset_id}")
    return result


# ---------------------------------------------------------------------------
# Chat Pipeline
# ---------------------------------------------------------------------------

def build_chat_pipeline(df: pd.DataFrame):
    """
    Build the chat pipeline graph.
    Supports parallel agent fan-out and critic retry loop.
    """

    def _supervisor(state: DataPilotState) -> DataPilotState:
        return supervisor_agent(state)

    def _analysis(state: DataPilotState) -> DataPilotState:
        return analysis_agent(state, df)

    def _statistics(state: DataPilotState) -> DataPilotState:
        return statistics_agent(state, df)

    def _trend(state: DataPilotState) -> DataPilotState:
        return trend_agent(state, df)

    def _category(state: DataPilotState) -> DataPilotState:
        return category_agent(state, df)

    def _region(state: DataPilotState) -> DataPilotState:
        return region_agent(state, df)

    def _product(state: DataPilotState) -> DataPilotState:
        return product_agent(state, df)

    def _insight(state: DataPilotState) -> DataPilotState:
        return insight_agent(state)

    def _critic(state: DataPilotState) -> DataPilotState:
        return critic_agent(state)

    def _increment_retry(state: DataPilotState) -> DataPilotState:
        """Bump retry counter and clear insights for re-generation."""
        return {**state, "retry_count": state.get("retry_count", 0) + 1, "insights": ""}

    graph = StateGraph(DataPilotState)

    # Add all nodes
    graph.add_node("supervisor", _supervisor)
    graph.add_node("analysis_agent", _analysis)
    graph.add_node("statistics_agent", _statistics)
    graph.add_node("trend_agent", _trend)
    graph.add_node("category_agent", _category)
    graph.add_node("region_agent", _region)
    graph.add_node("product_agent", _product)
    graph.add_node("insight_agent", _insight)
    graph.add_node("critic_agent", _critic)
    graph.add_node("retry", _increment_retry)

    # Entry
    graph.set_entry_point("supervisor")

    # Supervisor → all analysis agents (sequential, not parallel — LangGraph 0.1 limitation)
    # Analysis agents run based on plan; each checks plan to decide if it should act
    graph.add_edge("supervisor", "analysis_agent")
    graph.add_edge("analysis_agent", "statistics_agent")
    graph.add_edge("statistics_agent", "trend_agent")
    graph.add_edge("trend_agent", "category_agent")
    graph.add_edge("category_agent", "region_agent")
    graph.add_edge("region_agent", "product_agent")
    graph.add_edge("product_agent", "insight_agent")
    graph.add_edge("insight_agent", "critic_agent")

    # Critic → conditional: retry or done
    graph.add_conditional_edges(
        "critic_agent",
        should_retry,
        {
            "retry": "retry",
            "done": END,
        }
    )
    graph.add_edge("retry", "insight_agent")

    return graph.compile()


def run_chat_pipeline(
    df: pd.DataFrame,
    dataset_id: str,
    user_query: str,
    conversation_history: list,
    dataset_metadata: dict,
) -> DataPilotState:
    """Run the chat pipeline and return the final state."""
    pipeline = build_chat_pipeline(df)
    initial_state: DataPilotState = {
        "dataset_id": dataset_id,
        "dataset_metadata": dataset_metadata,
        "quality_report": {},
        "quality_score": 0.0,
        "dashboard_state": {},
        "user_query": user_query,
        "conversation_history": conversation_history,
        "analysis_plan": {},
        "tool_results": {},
        "insights": "",
        "validation_result": {},
        "final_response": "",
        "retry_count": 0,
        "error": None,
    }
    logger.info(f"[ChatPipeline] Starting for dataset {dataset_id}, query: {user_query[:60]}")
    result = pipeline.invoke(initial_state)
    logger.info(f"[ChatPipeline] Complete. Validation passed={result.get('validation_result', {}).get('passed')}")
    return result
