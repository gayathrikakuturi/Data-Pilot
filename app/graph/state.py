"""
LangGraph shared state for DataPilot.
All agents read from and write to this TypedDict.
"""
from typing import TypedDict, Optional, List, Dict, Any


class DataPilotState(TypedDict, total=False):
    # Dataset context
    dataset_id: str
    dataset_metadata: Dict[str, Any]       # Schema, dimensions, measures, time_cols

    # Upload pipeline outputs
    quality_report: Dict[str, Any]
    quality_score: float
    dashboard_state: Dict[str, Any]         # KPIs, charts, filters

    # Chat pipeline inputs
    user_query: str
    conversation_history: List[Dict]        # [{role, content}]

    # Planning
    analysis_plan: Dict[str, Any]           # Supervisor output: {agents, intent, filters}

    # Tool results (aggregated from all analysis agents)
    tool_results: Dict[str, Any]            # {agent_name: result_dict}

    # Insight + Critic
    insights: str                           # LLM-generated narrative
    validation_result: Dict[str, Any]       # {passed: bool, issues: list, retry_count: int}

    # Final response
    final_response: str

    # Control flow
    retry_count: int
    error: Optional[str]
