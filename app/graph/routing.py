"""
Routing logic for LangGraph conditional edges.
"""
from app.graph.state import DataPilotState
from app.agents.critic_agent import should_retry as _should_retry


def route_after_critic(state: DataPilotState) -> str:
    """Route to 'retry' or 'done' based on critic validation."""
    return _should_retry(state)


def route_analysis_agents(state: DataPilotState) -> list:
    """
    Decide which analysis agents to run in parallel based on the supervisor's plan.
    Returns a list of node names to fan out to.
    """
    plan = state.get("analysis_plan", {})
    agents = plan.get("agents_to_call", ["analysis"])

    node_map = {
        "analysis": "analysis_agent",
        "statistics": "statistics_agent",
        "trend": "trend_agent",
        "category": "category_agent",
        "region": "region_agent",
        "product": "product_agent",
    }

    # Always run analysis agent
    selected = ["analysis_agent"]
    for agent_key, node_name in node_map.items():
        if agent_key in agents and node_name not in selected:
            selected.append(node_name)

    return selected
