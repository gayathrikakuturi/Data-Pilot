"""
Data preprocessing and cleaning service.
Handles type normalization, missing values, duplicates, and date parsing.
The LLM never touches raw data — all transformations are deterministic.
"""
import re
import logging
from typing import Dict, Any, Tuple
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


def preprocess_dataframe(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Full preprocessing pipeline.
    Returns (cleaned_df, preprocessing_report).
    """
    report = {
        "original_shape": df.shape,
        "steps": [],
        "warnings": [],
    }

    # 1. Normalize column names
    df, step = _normalize_columns(df)
    report["steps"].append(step)

    # 2. Remove fully empty rows and columns
    df, step = _drop_empty(df)
    report["steps"].append(step)

    # 3. Remove exact duplicates
    df, step = _remove_duplicates(df)
    report["steps"].append(step)

    # 4. Infer and coerce data types
    df, step = _coerce_types(df)
    report["steps"].append(step)

    # 5. Handle missing values
    df, step = _handle_missing(df)
    report["steps"].append(step)

    # 6. Flag outliers (no removal — just annotate in report)
    step = _flag_outliers(df)
    report["steps"].append(step)

    report["final_shape"] = df.shape
    logger.info(f"Preprocessing complete: {report['original_shape']} → {report['final_shape']}")
    return df, report


def _normalize_columns(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """Lowercase, strip spaces, replace special chars with underscore."""
    original_cols = list(df.columns)
    df.columns = [
        re.sub(r"[^a-z0-9_]", "_", col.strip().lower().replace(" ", "_"))
        for col in df.columns
    ]
    # Deduplicate renamed columns
    seen = {}
    new_cols = []
    for col in df.columns:
        if col in seen:
            seen[col] += 1
            new_cols.append(f"{col}_{seen[col]}")
        else:
            seen[col] = 0
            new_cols.append(col)
    df.columns = new_cols
    return df, {
        "name": "normalize_columns",
        "original": original_cols,
        "normalized": list(df.columns),
    }


def _drop_empty(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """Drop rows and columns that are entirely null."""
    rows_before = len(df)
    cols_before = len(df.columns)
    df = df.dropna(how="all").dropna(axis=1, how="all")
    return df, {
        "name": "drop_empty",
        "rows_dropped": rows_before - len(df),
        "cols_dropped": cols_before - len(df.columns),
    }


def _remove_duplicates(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """Remove exact duplicate rows."""
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    return df, {
        "name": "remove_duplicates",
        "duplicates_removed": before - len(df),
    }


def _coerce_types(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """
    Attempt to infer better types:
    - Parse date-like string columns to datetime
    - Convert object columns that look numeric to float
    """
    conversions = {}
    for col in df.columns:
        original_dtype = str(df[col].dtype)
        if df[col].dtype == object:
            # Try datetime
            try:
                parsed = pd.to_datetime(df[col], errors="raise")
                df[col] = parsed
                conversions[col] = f"object → datetime64"
                continue
            except Exception:
                pass
            # Try numeric
            try:
                numeric = pd.to_numeric(df[col].str.replace(",", "").str.replace("₹", "").str.replace("$", "").str.strip(), errors="raise")
                df[col] = numeric
                conversions[col] = f"object → numeric"
                continue
            except Exception:
                pass
        elif "int" in original_dtype:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df, {"name": "coerce_types", "conversions": conversions}


def _handle_missing(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """
    Strategy:
    - Numeric: fill with median
    - Categorical (low cardinality): fill with mode
    - High cardinality string / dates: leave as NaN (noted in report)
    """
    filled = {}
    left_null = {}
    for col in df.columns:
        null_count = df[col].isna().sum()
        if null_count == 0:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            median_val = df[col].median()
            df[col] = df[col].fillna(median_val)
            filled[col] = {"strategy": "median", "value": float(median_val), "count": int(null_count)}
        elif pd.api.types.is_object_dtype(df[col]):
            cardinality = df[col].nunique()
            if cardinality <= 20:
                mode_val = df[col].mode()
                if len(mode_val) > 0:
                    df[col] = df[col].fillna(mode_val[0])
                    filled[col] = {"strategy": "mode", "value": str(mode_val[0]), "count": int(null_count)}
            else:
                left_null[col] = int(null_count)
        else:
            left_null[col] = int(null_count)
    return df, {
        "name": "handle_missing",
        "filled": filled,
        "left_null": left_null,
    }


def _flag_outliers(df: pd.DataFrame) -> Dict:
    """Flag numeric columns with significant outliers using IQR method."""
    outlier_info = {}
    for col in df.select_dtypes(include=[np.number]).columns:
        q1 = df[col].quantile(0.25)
        q3 = df[col].quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outlier_count = int(((df[col] < lower) | (df[col] > upper)).sum())
        if outlier_count > 0:
            outlier_info[col] = {
                "count": outlier_count,
                "pct": round(outlier_count / len(df) * 100, 2),
                "lower_bound": round(float(lower), 4),
                "upper_bound": round(float(upper), 4),
            }
    return {"name": "flag_outliers", "outliers": outlier_info}
