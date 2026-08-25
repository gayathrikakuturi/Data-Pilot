"""
Deterministic Pandas analysis tools.
The LLM calls these tools to get actual computed results — never guesses numbers.
"""
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np


def aggregate(df: pd.DataFrame, group_by: Optional[List[str]], agg_col: str, agg_func: str = "sum") -> Dict[str, Any]:
    """
    Perform a group-by aggregation.
    agg_func: sum | mean | count | min | max | median
    """
    valid_funcs = {"sum", "mean", "count", "min", "max", "median", "std"}
    if agg_func not in valid_funcs:
        raise ValueError(f"agg_func must be one of {valid_funcs}")

    if agg_col not in df.columns:
        return {"error": f"Column '{agg_col}' not found"}

    if group_by:
        missing = [c for c in group_by if c not in df.columns]
        if missing:
            return {"error": f"Group-by columns not found: {missing}"}
        result = df.groupby(group_by)[agg_col].agg(agg_func).reset_index()
        result = result.rename(columns={agg_col: f"{agg_func}_{agg_col}"})
        return {
            "type": "grouped_aggregation",
            "group_by": group_by,
            "agg_col": agg_col,
            "agg_func": agg_func,
            "result": result.to_dict(orient="records"),
            "row_count": len(result),
        }
    else:
        val = getattr(df[agg_col], agg_func)()
        return {
            "type": "scalar_aggregation",
            "agg_col": agg_col,
            "agg_func": agg_func,
            "result": float(val),
        }


def filter_dataframe(df: pd.DataFrame, filters: Dict[str, Any]) -> pd.DataFrame:
    """
    Apply filters to a DataFrame.
    filters: {"col": value} or {"col": {"op": ">", "val": 100}}
    """
    for col, condition in filters.items():
        if col not in df.columns:
            continue
        if isinstance(condition, dict):
            op = condition.get("op", "==")
            val = condition.get("val")
            if op == "==":
                df = df[df[col] == val]
            elif op == "!=":
                df = df[df[col] != val]
            elif op == ">":
                df = df[df[col] > val]
            elif op == ">=":
                df = df[df[col] >= val]
            elif op == "<":
                df = df[df[col] < val]
            elif op == "<=":
                df = df[df[col] <= val]
            elif op == "in":
                df = df[df[col].isin(val)]
        else:
            df = df[df[col] == condition]
    return df


def top_n(df: pd.DataFrame, group_col: str, value_col: str, n: int = 10, ascending: bool = False) -> Dict[str, Any]:
    """Return top-N groups by value_col."""
    if group_col not in df.columns or value_col not in df.columns:
        return {"error": "Column not found"}
    result = (
        df.groupby(group_col)[value_col]
        .sum()
        .sort_values(ascending=ascending)
        .head(n)
        .reset_index()
    )
    return {
        "type": "top_n",
        "group_col": group_col,
        "value_col": value_col,
        "n": n,
        "ascending": ascending,
        "result": result.to_dict(orient="records"),
    }


def period_comparison(
    df: pd.DataFrame,
    date_col: str,
    value_col: str,
    period_a: Dict,
    period_b: Dict,
    agg_func: str = "sum",
) -> Dict[str, Any]:
    """
    Compare a metric between two time periods.
    period: {"start": "2023-01-01", "end": "2023-03-31"}
    """
    if date_col not in df.columns:
        return {"error": f"Date column '{date_col}' not found"}
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    mask_a = (df[date_col] >= period_a["start"]) & (df[date_col] <= period_a["end"])
    mask_b = (df[date_col] >= period_b["start"]) & (df[date_col] <= period_b["end"])

    df_a = df[mask_a]
    df_b = df[mask_b]

    val_a = float(getattr(df_a[value_col], agg_func)()) if len(df_a) > 0 else 0.0
    val_b = float(getattr(df_b[value_col], agg_func)()) if len(df_b) > 0 else 0.0

    change = val_b - val_a
    pct_change = round((change / val_a) * 100, 2) if val_a != 0 else None

    return {
        "type": "period_comparison",
        "value_col": value_col,
        "period_a": {"label": str(period_a), "value": val_a, "rows": len(df_a)},
        "period_b": {"label": str(period_b), "value": val_b, "rows": len(df_b)},
        "absolute_change": round(change, 4),
        "pct_change": pct_change,
    }


def time_series(df: pd.DataFrame, date_col: str, value_col: str, freq: str = "M") -> Dict[str, Any]:
    """Resample a metric by time frequency (D/W/M/Q/Y)."""
    if date_col not in df.columns:
        return {"error": f"Date column '{date_col}' not found"}
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df = df.dropna(subset=[date_col])
    ts = df.set_index(date_col)[value_col].resample(freq.replace('M', 'ME') if freq == 'M' else freq).sum().reset_index()
    ts.columns = ["period", "value"]
    ts["period"] = ts["period"].astype(str)
    return {
        "type": "time_series",
        "freq": freq,
        "value_col": value_col,
        "result": ts.to_dict(orient="records"),
    }
