"""
Visualization spec builder — generates Plotly-compatible chart specification dicts.
The frontend renders these using Plotly.js. No actual rendering happens here.
"""
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np


def _safe_float(val):
    try:
        return float(val)
    except Exception:
        return None


def line_chart_spec(
    data: List[Dict],
    x_key: str,
    y_key: str,
    title: str,
    color: str = "#6366f1",
) -> Dict[str, Any]:
    return {
        "type": "line",
        "title": title,
        "traces": [{
            "x": [str(row.get(x_key, "")) for row in data],
            "y": [_safe_float(row.get(y_key)) for row in data],
            "mode": "lines+markers",
            "line": {"color": color, "width": 2},
            "marker": {"size": 5},
        }],
        "layout": {
            "xaxis": {"title": x_key},
            "yaxis": {"title": y_key},
            "hovermode": "x unified",
        },
    }


def bar_chart_spec(
    data: List[Dict],
    x_key: str,
    y_key: str,
    title: str,
    color: str = "#8b5cf6",
    orientation: str = "v",
) -> Dict[str, Any]:
    xs = [str(row.get(x_key, "")) for row in data]
    ys = [_safe_float(row.get(y_key)) for row in data]
    if orientation == "h":
        xs, ys = ys, xs
    return {
        "type": "bar",
        "title": title,
        "traces": [{
            "x": xs,
            "y": ys,
            "type": "bar",
            "orientation": orientation,
            "marker": {"color": color},
        }],
        "layout": {
            "xaxis": {"title": y_key if orientation == "h" else x_key},
            "yaxis": {"title": x_key if orientation == "h" else y_key},
        },
    }


def pie_chart_spec(
    data: List[Dict],
    label_key: str,
    value_key: str,
    title: str,
) -> Dict[str, Any]:
    return {
        "type": "pie",
        "title": title,
        "traces": [{
            "labels": [str(row.get(label_key, "")) for row in data],
            "values": [_safe_float(row.get(value_key)) for row in data],
            "type": "pie",
            "hole": 0.4,
        }],
        "layout": {},
    }


def scatter_chart_spec(
    data: List[Dict],
    x_key: str,
    y_key: str,
    title: str,
    color_key: Optional[str] = None,
) -> Dict[str, Any]:
    return {
        "type": "scatter",
        "title": title,
        "traces": [{
            "x": [_safe_float(row.get(x_key)) for row in data],
            "y": [_safe_float(row.get(y_key)) for row in data],
            "mode": "markers",
            "text": [str(row.get(color_key, "")) for row in data] if color_key else None,
        }],
        "layout": {
            "xaxis": {"title": x_key},
            "yaxis": {"title": y_key},
        },
    }


def generate_initial_charts(
    df: pd.DataFrame,
    dimensions: List[str],
    measures: List[str],
    time_columns: List[str],
) -> List[Dict[str, Any]]:
    """
    Auto-generate a rich, diverse set of chart specs from the dataset schema.
    Includes: line, bar, pie, scatter, histogram, heatmap, box plot.
    """
    charts = []

    # ── 1. Time series line chart ──────────────────────────────
    if time_columns and measures:
        date_col = time_columns[0]
        for measure in measures[:2]:
            try:
                df_copy = df.copy()
                df_copy[date_col] = pd.to_datetime(df_copy[date_col], errors="coerce")
                ts = (
                    df_copy.dropna(subset=[date_col])
                    .set_index(date_col)[measure]
                    .resample("ME")
                    .sum()
                    .reset_index()
                )
                data = ts.to_dict(orient="records")
                charts.append(line_chart_spec(
                    data, "period", measure,
                    title=f"{measure.replace('_', ' ').title()} Over Time",
                ))
            except Exception:
                pass

    # ── 2. Horizontal bar — top category by first measure ──────
    if dimensions and measures:
        measure = measures[0]
        for dim in dimensions[:2]:
            try:
                top = (
                    df.groupby(dim)[measure]
                    .sum()
                    .sort_values(ascending=False)
                    .head(8)
                    .reset_index()
                )
                charts.append(bar_chart_spec(
                    top.to_dict(orient="records"), dim, measure,
                    title=f"{measure.replace('_', ' ').title()} by {dim.replace('_', ' ').title()}",
                    orientation="h",
                ))
            except Exception:
                pass

    # ── 3. Pie chart — share by first dimension ────────────────
    if dimensions and measures:
        dim     = dimensions[0]
        measure = measures[0]
        try:
            top = (
                df.groupby(dim)[measure]
                .sum()
                .sort_values(ascending=False)
                .head(6)
                .reset_index()
            )
            charts.append(pie_chart_spec(
                top.to_dict(orient="records"), dim, measure,
                title=f"{measure.replace('_', ' ').title()} Share by {dim.replace('_', ' ').title()}",
            ))
        except Exception:
            pass

    # ── 4. Scatter plot — two numeric measures ─────────────────
    if len(measures) >= 2:
        x_m, y_m = measures[0], measures[1]
        color_dim = dimensions[0] if dimensions else None
        try:
            sample = df[[x_m, y_m] + ([color_dim] if color_dim else [])].dropna().head(300)
            data   = sample.to_dict(orient="records")
            charts.append(scatter_chart_spec(
                data, x_m, y_m, color_dim,
                title=f"{x_m.replace('_',' ').title()} vs {y_m.replace('_',' ').title()}",
            ))
        except Exception:
            pass

    # ── 5. Histogram — distribution of first measure ───────────
    if measures:
        m = measures[0]
        try:
            vals = df[m].dropna().tolist()[:1000]
            charts.append({
                "type": "histogram",
                "title": f"Distribution of {m.replace('_', ' ').title()}",
                "traces": [{
                    "x": vals,
                    "type": "histogram",
                    "nbinsx": 30,
                    "marker": {"color": "#6366f1", "opacity": 0.8},
                }],
                "layout": {
                    "xaxis": {"title": m.replace("_", " ").title()},
                    "yaxis": {"title": "Count"},
                    "bargap": 0.05,
                },
            })
        except Exception:
            pass

    # ── 6. Box plot — spread of measures by dimension ──────────
    if dimensions and len(measures) >= 1:
        dim = dimensions[0]
        m   = measures[0]
        try:
            cats = df[dim].dropna().unique().tolist()[:8]
            traces = []
            colors = ["#6366f1","#06b6d4","#10b981","#f59e0b","#f43f5e","#8b5cf6","#ec4899","#14b8a6"]
            for i, cat in enumerate(cats):
                vals = df[df[dim] == cat][m].dropna().tolist()[:200]
                if vals:
                    traces.append({
                        "type": "box",
                        "y": vals,
                        "name": str(cat),
                        "marker": {"color": colors[i % len(colors)]},
                        "boxpoints": "outliers",
                    })
            if traces:
                charts.append({
                    "type": "box",
                    "title": f"{m.replace('_',' ').title()} Distribution by {dim.replace('_',' ').title()}",
                    "traces": traces,
                    "layout": {
                        "yaxis": {"title": m.replace("_", " ").title()},
                        "xaxis": {"title": dim.replace("_", " ").title()},
                        "showlegend": False,
                    },
                })
        except Exception:
            pass

    # ── 7. Heatmap — correlation matrix of measures ────────────
    if len(measures) >= 3:
        try:
            corr = df[measures[:6]].corr().round(2)
            labels = [m.replace("_", " ").title() for m in corr.columns]
            charts.append({
                "type": "heatmap",
                "title": "Correlation Heatmap",
                "traces": [{
                    "type": "heatmap",
                    "z": corr.values.tolist(),
                    "x": labels,
                    "y": labels,
                    "colorscale": "RdBu",
                    "zmid": 0,
                    "text": corr.values.round(2).tolist(),
                    "texttemplate": "%{text}",
                    "showscale": True,
                }],
                "layout": {
                    "xaxis": {"tickangle": -30},
                    "margin": {"l": 100},
                },
            })
        except Exception:
            pass

    # ── 8. Grouped bar — second measure by first dimension ─────
    if dimensions and len(measures) >= 2:
        dim = dimensions[0]
        try:
            grp = (
                df.groupby(dim)[measures[:3]]
                .sum()
                .reset_index()
                .sort_values(measures[0], ascending=False)
                .head(8)
            )
            traces = []
            colors = ["#6366f1", "#06b6d4", "#10b981"]
            for i, m in enumerate(measures[:3]):
                traces.append({
                    "type": "bar",
                    "name": m.replace("_", " ").title(),
                    "x": grp[dim].tolist(),
                    "y": grp[m].tolist(),
                    "marker": {"color": colors[i % 3]},
                })
            charts.append({
                "type": "bar",
                "title": f"Metrics by {dim.replace('_', ' ').title()}",
                "traces": traces,
                "layout": {
                    "barmode": "group",
                    "xaxis": {"title": dim.replace("_", " ").title()},
                    "yaxis": {"title": "Value"},
                    "legend": {"orientation": "h"},
                },
            })
        except Exception:
            pass

    return charts


def generate_kpis(df: pd.DataFrame, measures: List[str]) -> List[Dict[str, Any]]:
    """Generate KPI card specs for the dashboard."""
    kpis = []
    for measure in measures[:6]:
        try:
            total    = df[measure].sum()
            mean_val = df[measure].mean()
            kpis.append({
                "id":     f"kpi_{measure}",
                "label":  measure.replace("_", " ").title(),
                "value":  round(float(total), 2),
                "mean":   round(float(mean_val), 2),
                "format": "number",
            })
        except Exception:
            pass
    return kpis


def generate_filters(df: pd.DataFrame, dimensions: List[str], time_columns: List[str]) -> List[Dict[str, Any]]:
    """Generate filter definitions for the dashboard sidebar."""
    filters = []
    for dim in dimensions[:5]:
        try:
            unique_vals = sorted(df[dim].dropna().unique().tolist())
            filters.append({
                "id":      f"filter_{dim}",
                "label":   dim.replace("_", " ").title(),
                "column":  dim,
                "type":    "multiselect",
                "options": [str(v) for v in unique_vals[:50]],
            })
        except Exception:
            pass
    for tc in time_columns[:1]:
        try:
            filters.append({
                "id":     f"filter_{tc}",
                "label":  tc.replace("_", " ").title(),
                "column": tc,
                "type":   "daterange",
                "min":    str(df[tc].min()),
                "max":    str(df[tc].max()),
            })
        except Exception:
            pass
    return filters


