"""
Insight Agent — uses LLM to convert computed tool results into a natural-language explanation.
The LLM ONLY interprets pre-computed results — it does NOT perform calculations.
"""
import json
import logging
from langchain_core.messages import HumanMessage, SystemMessage
from app.graph.state import DataPilotState
from app.tools.groq_client import get_llm

logger = logging.getLogger(__name__)

# Compact system prompt to stay under token limits
SYSTEM_PROMPT = """You are a data analyst. Given a user question and computed results, write a clear 2-4 sentence insight that directly answers the question using only the numbers provided. Be specific and concise."""


def insight_agent(state: DataPilotState) -> DataPilotState:
    """
    Generate a natural-language insight narrative from computed tool results.
    Updates: insights
    """
    logger.info("[InsightAgent] Generating insight narrative")
    query   = state.get("user_query", "")
    plan    = state.get("analysis_plan", {})
    results = state.get("tool_results", {})

    # Always try direct answer first as the primary path
    direct = _direct_answer(query, results)

    try:
        # Keep prompt very short to avoid 413
        results_mini = _summarize_results(results, max_chars=500)
        user_prompt  = f"Question: {query}\nData: {results_mini}\nAnswer directly in 2-3 sentences."

        llm      = get_llm(temperature=0.2)
        messages = [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=user_prompt)]
        response = llm.invoke(messages)
        insights = response.content.strip()

        if not insights or len(insights) < 20:
            raise ValueError("Empty response from LLM")

        logger.info(f"[InsightAgent] Generated {len(insights)} char narrative")
        return {**state, "insights": insights}

    except Exception as e:
        logger.error(f"[InsightAgent] Error: {e} — using direct answer fallback")
        return {**state, "insights": direct}


def _summarize_results(tool_results: dict, max_chars: int = 500) -> str:
    """Convert tool results to a very concise string (strict limit to avoid 413)."""
    lines = []
    for agent_name, results in tool_results.items():
        if not isinstance(results, dict):
            continue
        for key, val in list(results.items())[:3]:   # max 3 keys per agent
            if isinstance(val, dict):
                val_copy = {k: (v[:3] if isinstance(v, list) else v)
                            for k, v in list(val.items())[:4]}
                lines.append(f"[{key}] {json.dumps(val_copy, default=str)[:200]}")
            elif isinstance(val, (int, float, str)):
                lines.append(f"[{key}] {str(val)[:100]}")
    summary = "\n".join(lines)
    return summary[:max_chars]


def _direct_answer(query: str, tool_results: dict) -> str:
    """
    Build a formatted answer directly from tool_results without any LLM call.
    This handles all common result shapes: breakdown dicts, top-N lists, scalars.
    """
    lines = [f"**{query}**\n"]
    found_any = False

    for agent_name, results in tool_results.items():
        if not isinstance(results, dict):
            continue
        if "error" in results:
            continue

        for key, val in results.items():
            if not val:
                continue

            # ── Breakdown dict: {category: {sum: X, count: Y, share: Z%}} ──
            if isinstance(val, dict) and not isinstance(next(iter(val.values()), None), dict):
                # simple key→scalar dict
                items = sorted(val.items(), key=lambda x: _to_num(x[1]), reverse=True)[:8]
                if items:
                    found_any = True
                    title = key.replace("_", " ").title()
                    lines.append(f"**{title}:**")
                    for k, v in items:
                        lines.append(f"  • {k}: {_fmt(v)}")
                    lines.append("")

            elif isinstance(val, dict):
                # nested dict of dicts
                found_any = True
                title = key.replace("_", " ").title()
                lines.append(f"**{title}:**")
                for cat, metrics in list(val.items())[:10]:
                    if isinstance(metrics, dict):
                        parts = ", ".join(f"{k}: {_fmt(v)}" for k, v in list(metrics.items())[:3])
                        lines.append(f"  • {cat}: {parts}")
                    else:
                        lines.append(f"  • {cat}: {_fmt(metrics)}")
                lines.append("")

            elif isinstance(val, list) and val:
                found_any = True
                title = key.replace("_", " ").title()
                lines.append(f"**{title}:**")
                for row in val[:8]:
                    if isinstance(row, dict):
                        parts = "  |  ".join(f"{k}: {_fmt(v)}" for k, v in list(row.items())[:4])
                        lines.append(f"  • {parts}")
                    else:
                        lines.append(f"  • {row}")
                lines.append("")

            elif isinstance(val, (int, float, str)) and val not in ("", None):
                found_any = True
                title = key.replace("_", " ").title()
                lines.append(f"**{title}:** {_fmt(val)}\n")

    if not found_any:
        return (
            f"**{query}**\n\n"
            "The analysis ran successfully but no specific numeric results were found "
            "for this query. Try rephrasing with a specific column name, e.g. "
            "*'top ship modes by sales'* or *'count by state'*."
        )

    return "\n".join(lines)


def _fmt(v) -> str:
    """Format a value nicely."""
    if isinstance(v, float):
        if abs(v) >= 1_000_000: return f"{v/1_000_000:.2f}M"
        if abs(v) >= 1_000:     return f"{v/1_000:.1f}K"
        return f"{v:.2f}"
    return str(v)


def _to_num(v):
    """Convert to number for sorting, return 0 on failure."""
    try:
        return float(v)
    except Exception:
        return 0
