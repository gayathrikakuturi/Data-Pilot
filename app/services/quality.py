"""
Data quality scoring and reporting service.
Produces a human-readable quality report and a 0-100 quality score.
"""
from typing import Dict, Any, Tuple
import pandas as pd
import numpy as np


def compute_quality_report(df: pd.DataFrame) -> Tuple[Dict[str, Any], float]:
    """
    Compute a full data quality report and an overall quality score (0–100).
    Returns (report_dict, score).
    """
    report = {}
    penalties = 0.0
    max_penalty = 100.0

    # --- Completeness ---
    total_cells = df.shape[0] * df.shape[1]
    missing_cells = df.isna().sum().sum()
    completeness_pct = round((1 - missing_cells / total_cells) * 100, 2) if total_cells > 0 else 100.0
    missing_penalty = (missing_cells / total_cells) * 30  # up to 30 points
    penalties += missing_penalty

    missing_by_col = {
        col: {"count": int(df[col].isna().sum()), "pct": round(df[col].isna().mean() * 100, 2)}
        for col in df.columns if df[col].isna().sum() > 0
    }
    report["completeness"] = {
        "score": completeness_pct,
        "total_cells": int(total_cells),
        "missing_cells": int(missing_cells),
        "missing_by_column": missing_by_col,
    }

    # --- Uniqueness ---
    dup_count = int(df.duplicated().sum())
    uniqueness_pct = round((1 - dup_count / len(df)) * 100, 2) if len(df) > 0 else 100.0
    dup_penalty = (dup_count / max(len(df), 1)) * 20
    penalties += dup_penalty
    report["uniqueness"] = {
        "score": uniqueness_pct,
        "duplicate_rows": dup_count,
    }

    # --- Validity (type consistency) ---
    invalid_cols = []
    for col in df.columns:
        if df[col].dtype == object:
            sample = df[col].dropna().head(100)
            mixed_types = sample.apply(type).nunique() > 1
            if mixed_types:
                invalid_cols.append(col)
    validity_score = round((1 - len(invalid_cols) / max(len(df.columns), 1)) * 100, 2)
    penalties += (len(invalid_cols) / max(len(df.columns), 1)) * 15
    report["validity"] = {
        "score": validity_score,
        "mixed_type_columns": invalid_cols,
    }

    # --- Outliers ---
    outlier_cols = {}
    for col in df.select_dtypes(include=[np.number]).columns:
        q1 = df[col].quantile(0.25)
        q3 = df[col].quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        n_out = int(((df[col] < q1 - 1.5 * iqr) | (df[col] > q3 + 1.5 * iqr)).sum())
        if n_out > 0:
            outlier_cols[col] = {"count": n_out, "pct": round(n_out / len(df) * 100, 2)}
    avg_outlier_pct = (
        np.mean([v["pct"] for v in outlier_cols.values()]) if outlier_cols else 0.0
    )
    outlier_penalty = min(avg_outlier_pct / 100 * 20, 20)
    penalties += outlier_penalty
    report["outliers"] = {
        "columns_with_outliers": outlier_cols,
        "avg_outlier_pct": round(float(avg_outlier_pct), 2),
    }

    # --- Column statistics ---
    col_stats = {}
    for col in df.columns:
        stat: Dict[str, Any] = {
            "dtype": str(df[col].dtype),
            "null_count": int(df[col].isna().sum()),
            "unique_count": int(df[col].nunique()),
        }
        if pd.api.types.is_numeric_dtype(df[col]):
            stat.update({
                "min": float(df[col].min()) if not df[col].isna().all() else None,
                "max": float(df[col].max()) if not df[col].isna().all() else None,
                "mean": float(df[col].mean()) if not df[col].isna().all() else None,
                "median": float(df[col].median()) if not df[col].isna().all() else None,
                "std": float(df[col].std()) if not df[col].isna().all() else None,
            })
        elif pd.api.types.is_object_dtype(df[col]):
            top_values = df[col].value_counts().head(5).to_dict()
            stat["top_values"] = {str(k): int(v) for k, v in top_values.items()}
        elif pd.api.types.is_datetime64_any_dtype(df[col]):
            stat.update({
                "min_date": str(df[col].min()),
                "max_date": str(df[col].max()),
            })
        col_stats[col] = stat

    report["column_statistics"] = col_stats

    # --- Overall score ---
    score = round(max(0.0, 100.0 - penalties), 1)
    report["overall_score"] = score
    report["row_count"] = len(df)
    report["column_count"] = len(df.columns)

    # --- Summary label ---
    if score >= 85:
        report["quality_label"] = "Excellent"
    elif score >= 70:
        report["quality_label"] = "Good"
    elif score >= 50:
        report["quality_label"] = "Fair"
    else:
        report["quality_label"] = "Poor"

    return report, score
