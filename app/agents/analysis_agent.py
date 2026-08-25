"""
Analysis Agent (SQL/Pandas) — executes deterministic queries based on the analysis plan.
Uses both SQL (for complex joins/filters) and Pandas tools (for aggregations).
"""
import logging
import json
import os
import pandas as pd
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage
from app.graph.state import DataPilotState
from app.tools.pandas_tools import aggregate, filter_dataframe, top_n, period_comparison, time_series
from app.tools.sql_tools import execute_sql, get_table_schema

logger = logging.getLogger(__name__)

SQL_SYSTEM_PROMPT = """You are a SQL expert. Given a database schema and an analysis goal, write a precise SQL SELECT query.

Rules:
- Use only SELECT statements
- The table name is always "data"
- Be precise with column names (use exact names from the schema)
- Return ONLY the SQL query, no explanation, no markdown fences
"""


def analysis_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Execute SQL and Pandas analysis based on the supervisor's plan.
    Updates: tool_results["analysis"]
    """
    logger.info(f"[AnalysisAgent] Running deterministic analysis")
    plan = state.get("analysis_plan", {})
    tool_results = dict(state.get("tool_results", {}))
    results = {}

    try:
        primary_measure = plan.get("primary_measure")
        group_by = plan.get("group_by", [])
        time_filter = plan.get("time_filter")
        dim_filters = plan.get("dimension_filters", {})

        # Apply filters if any
        df_filtered = df.copy()
        if dim_filters:
            df_filtered = filter_dataframe(df_filtered, dim_filters)

        metadata = state.get("dataset_metadata", {})
        time_cols = metadata.get("time_columns", [])

        # Apply time filter
        if time_filter and time_cols:
            tc = time_cols[0]
            df_filtered[tc] = pd.to_datetime(df_filtered[tc], errors="coerce")
            start = pd.to_datetime(time_filter.get("start"), errors="coerce")
            end = pd.to_datetime(time_filter.get("end"), errors="coerce")
            if pd.notna(start):
                df_filtered = df_filtered[df_filtered[tc] >= start]
            if pd.notna(end):
                df_filtered = df_filtered[df_filtered[tc] <= end]

        # 1. Group-by aggregation
        if primary_measure and primary_measure in df_filtered.columns:
            results["aggregation"] = aggregate(df_filtered, group_by if group_by else None, primary_measure, "sum")

            if group_by:
                results["top_10"] = top_n(df_filtered, group_by[0], primary_measure, n=10)

        # 2. Period comparison
        comparison = plan.get("comparison")
        if comparison and time_cols and primary_measure:
            results["period_comparison"] = period_comparison(
                df, time_cols[0], primary_measure,
                comparison.get("period_a", {}),
                comparison.get("period_b", {}),
            )

        # 3. Time series
        if time_cols and primary_measure and primary_measure in df.columns:
            results["time_series"] = time_series(df, time_cols[0], primary_measure, freq="M")

        # 4. LLM-generated SQL for complex queries
        sql_result = _run_sql_agent(df, plan, state)
        if sql_result and "error" not in sql_result:
            results["sql_query"] = sql_result

        tool_results["analysis"] = results
        return {**state, "tool_results": tool_results}

    except Exception as e:
        logger.error(f"[AnalysisAgent] Error: {e}")
        tool_results["analysis"] = {"error": str(e)}
        return {**state, "tool_results": tool_results}


def _run_sql_agent(df: pd.DataFrame, plan: dict, state: DataPilotState) -> dict:
    """Use LLM to generate a SQL query, then execute it deterministically."""
    try:
        schema = get_table_schema(df)
        user_prompt = f"""Schema:
{schema}

Analysis goal: {plan.get('analysis_focus', plan.get('intent', ''))}
Primary measure: {plan.get('primary_measure')}
Group by: {plan.get('group_by', [])}

Write a SQL SELECT query to answer this analysis goal."""

        llm = ChatGroq(
            api_key=os.environ.get("GROQ_API_KEY"),
            model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
            temperature=0.0,
        )
        messages = [SystemMessage(content=SQL_SYSTEM_PROMPT), HumanMessage(content=user_prompt)]
        response = llm.invoke(messages)
        sql_query = response.content.strip().strip("`").strip()
        if sql_query.lower().startswith("sql"):
            sql_query = sql_query[3:].strip()

        return execute_sql(df, sql_query)
    except Exception as e:
        logger.warning(f"[AnalysisAgent] SQL sub-agent error: {e}")
        return {}
