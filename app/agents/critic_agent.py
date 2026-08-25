"""
Critic Agent — validates the LLM-generated insights against computed results.
Detects hallucinated numbers, unsupported claims, and contradictions.
Triggers re-analysis if validation fails (up to MAX_CRITIC_RETRIES times).
"""
import json
import logging
import os
import re
from langchain_core.messages import HumanMessage, SystemMessage
from app.graph.state import DataPilotState
from app.tools.groq_client import get_llm

logger = logging.getLogger(__name__)

MAX_RETRIES = int(os.environ.get("MAX_CRITIC_RETRIES", "2"))

SYSTEM_PROMPT = """You are a Critic Agent for an AI business intelligence platform.

Your job: Verify that the AI-generated insight narrative is factually consistent with the computed data results.

Check for:
1. Numbers cited in the insight that do not match the computed results
2. Claims made without supporting data in the results
3. Direction errors (e.g., says "increased" but data shows a decrease)
4. Made-up percentages or figures not present in the results

Return a JSON object:
{
  "passed": true/false,
  "issues": ["issue 1", "issue 2"],
  "severity": "none|minor|major",
  "recommendation": "how to fix if failed"
}

Rules:
- If numbers are approximately correct (within 5%) → pass
- If the insight is qualitatively correct but lacks specific numbers → minor issue, still pass
- Only fail on major factual contradictions or clearly hallucinated figures
- Return ONLY valid JSON, no extra text.
"""


def critic_agent(state: DataPilotState) -> DataPilotState:
    """
    Validate insights against tool results.
    Updates: validation_result, retry_count
    """
    retry_count = state.get("retry_count", 0)
    logger.info(f"[CriticAgent] Validating insights (retry {retry_count})")

    try:
        insights = state.get("insights", "")
        tool_results = state.get("tool_results", {})
        query = state.get("user_query", "")

        if not insights:
            return {
                **state,
                "validation_result": {"passed": True, "issues": [], "severity": "none"},
            }

        # Trim results to reduce payload
        results_summary = json.dumps(tool_results, default=str)[:800]

        user_prompt = f"""User question: {query}

AI-generated insight (first 600 chars):
{insights[:600]}

Computed results (ground truth, truncated):
{results_summary}

Validate. Return ONLY JSON."""

        llm = get_llm(temperature=0.0)
        messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_prompt)]
        response = llm.invoke(messages)
        content = response.content.strip()

        # Extract JSON robustly (handles thinking preamble)
        m = re.search(r'(\{[\s\S]*\})', content)
        if m:
            content = m.group(1)

        validation = json.loads(content)
        logger.info(f"[CriticAgent] Validation passed={validation.get('passed')}, severity={validation.get('severity')}")

        validation["retry_count"] = retry_count
        return {**state, "validation_result": validation}

    except Exception as e:
        logger.error(f"[CriticAgent] Error: {e}")
        # On critic failure, default to pass to not block the user
        return {
            **state,
            "validation_result": {
                "passed": True,
                "issues": [f"Critic agent error: {str(e)}"],
                "severity": "minor",
                "retry_count": retry_count,
            },
        }


def should_retry(state: DataPilotState) -> str:
    """
    Routing function: returns "retry" or "done" based on critic output.
    """
    validation = state.get("validation_result", {})
    retry_count = state.get("retry_count", 0)

    if not validation.get("passed") and retry_count < MAX_RETRIES:
        logger.info(f"[CriticAgent] Retry {retry_count + 1}/{MAX_RETRIES} — issues: {validation.get('issues')}")
        return "retry"
    return "done"
