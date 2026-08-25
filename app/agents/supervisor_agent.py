"""
Supervisor Agent — interprets the user query, creates an analysis plan,
and decides which specialized agents to call.
This is the main LLM reasoning step in the chat pipeline.
"""
import json
import logging
import re
from langchain_core.messages import HumanMessage, SystemMessage
from app.graph.state import DataPilotState
from app.tools.groq_client import get_llm

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the Supervisor Agent for DataPilot, an AI business intelligence platform.

Your job is to interpret the user's data analysis question and create a precise analysis plan.

Given:
- Dataset metadata (columns, dimensions, measures, time columns)
- Conversation history
- Current user query

Return a JSON analysis plan with this structure:
{
  "intent": "brief description of what the user wants to know",
  "agents_to_call": ["analysis", "statistics", "trend", "category", "region", "product"],
  "time_filter": {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"} or null,
  "dimension_filters": {"column_name": "value"} or {},
  "primary_measure": "column_name",
  "secondary_measures": ["col1", "col2"],
  "group_by": ["col1"] or [],
  "comparison": {"period_a": {...}, "period_b": {...}} or null,
  "analysis_focus": "what specifically to investigate"
}

Agent selection rules:
- "analysis" → always include for SQL/Pandas queries
- "statistics" → include for correlation, distribution, or statistical questions
- "trend" → include for time-based or trend questions
- "category" → include when user asks about categories or product types
- "region" → include when user asks about regions, geography, or location
- "product" → include when user asks about specific products

Return ONLY valid JSON, no extra text.
"""


def _extract_json(text: str) -> dict:
    """Robustly extract JSON from LLM response that may contain thinking or preamble."""
    # Try direct parse first
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Look for ```json ... ``` block
    m = re.search(r'```(?:json)?\s*({.*?})\s*```', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass

    # Find the first { ... } block in the text (handles <think>...</think> preamble)
    m = re.search(r'(\{[\s\S]*\})', text)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass

    raise ValueError(f"No valid JSON found in response: {text[:200]}")


def supervisor_agent(state: DataPilotState) -> DataPilotState:
    """
    Interpret the user query and produce an analysis plan.
    Updates: analysis_plan
    """
    logger.info(f"[SupervisorAgent] Planning for query: {state.get('user_query', '')[:80]}")
    try:
        metadata = state.get("dataset_metadata", {})
        history = state.get("conversation_history", [])
        query = state.get("user_query", "")

        # Trim metadata — only send keys, dims, measures (not full columns_info)
        meta_slim = {
            "dimensions": metadata.get("dimensions", []),
            "measures": metadata.get("measures", []),
            "time_columns": metadata.get("time_columns", []),
        }

        history_str = "\n".join(
            [f"{m['role'].upper()}: {m['content'][:150]}" for m in history[-4:]]
        ) if history else "None"

        user_prompt = f"""Dataset columns:
- Dimensions: {meta_slim['dimensions']}
- Measures: {meta_slim['measures']}
- Time columns: {meta_slim['time_columns']}

Recent conversation:
{history_str}

User query: {query}

Return ONLY a JSON object (no explanation, no markdown)."""

        llm = get_llm(temperature=0.1)
        messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_prompt)]
        response = llm.invoke(messages)
        plan = _extract_json(response.content)
        logger.info(f"[SupervisorAgent] Plan: agents={plan.get('agents_to_call')}, intent={str(plan.get('intent', ''))[:60]}")
        return {**state, "analysis_plan": plan}

    except Exception as e:
        logger.error(f"[SupervisorAgent] Error: {e}")
        # Safe fallback plan
        return {
            **state,
            "analysis_plan": {
                "intent": state.get("user_query", ""),
                "agents_to_call": ["analysis"],
                "time_filter": None,
                "dimension_filters": {},
                "primary_measure": (state.get("dataset_metadata", {}).get("measures") or ["value"])[0],
                "secondary_measures": [],
                "group_by": [],
                "comparison": None,
                "analysis_focus": "General analysis",
            }
        }
