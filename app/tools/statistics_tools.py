"""
Statistical analysis tools — correlation, distribution, trend detection, anomaly detection.
All computations are deterministic (scipy + numpy).
"""
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np
from scipy import stats


def correlation_analysis(df: pd.DataFrame, col_a: str, col_b: str) -> Dict[str, Any]:
    """Pearson and Spearman correlation between two numeric columns."""
    for col in [col_a, col_b]:
        if col not in df.columns:
            return {"error": f"Column '{col}' not found"}
    subset = df[[col_a, col_b]].dropna()
    if len(subset) < 3:
        return {"error": "Not enough non-null rows for correlation"}
    pearson_r, pearson_p = stats.pearsonr(subset[col_a], subset[col_b])
    spearman_r, spearman_p = stats.spearmanr(subset[col_a], subset[col_b])
    return {
        "type": "correlation",
        "col_a": col_a,
        "col_b": col_b,
        "sample_size": len(subset),
        "pearson": {"r": round(pearson_r, 4), "p_value": round(pearson_p, 6)},
        "spearman": {"r": round(spearman_r, 4), "p_value": round(spearman_p, 6)},
        "interpretation": _interpret_correlation(pearson_r),
    }


def _interpret_correlation(r: float) -> str:
    abs_r = abs(r)
    direction = "positive" if r > 0 else "negative"
    if abs_r >= 0.8:
        strength = "strong"
    elif abs_r >= 0.5:
        strength = "moderate"
    elif abs_r >= 0.2:
        strength = "weak"
    else:
        strength = "negligible"
    return f"{strength} {direction} correlation"


def distribution_summary(df: pd.DataFrame, col: str) -> Dict[str, Any]:
    """Full distributional summary of a numeric column."""
    if col not in df.columns:
        return {"error": f"Column '{col}' not found"}
    s = df[col].dropna()
    if len(s) < 2:
        return {"error": "Not enough data"}
    skew = float(s.skew())
    kurt = float(s.kurtosis())
    _, normality_p = stats.normaltest(s)
    q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
    iqr = q3 - q1
    return {
        "type": "distribution",
        "col": col,
        "count": int(len(s)),
        "mean": round(float(s.mean()), 4),
        "median": round(float(s.median()), 4),
        "std": round(float(s.std()), 4),
        "min": round(float(s.min()), 4),
        "max": round(float(s.max()), 4),
        "q1": round(q1, 4),
        "q3": round(q3, 4),
        "iqr": round(iqr, 4),
        "skewness": round(skew, 4),
        "kurtosis": round(kurt, 4),
        "is_normal_dist": bool(normality_p > 0.05),
        "normality_p_value": round(float(normality_p), 6),
    }


def detect_trend(df: pd.DataFrame, date_col: str, value_col: str, freq: str = "M") -> Dict[str, Any]:
    """
    Detect trend direction and strength using linear regression on resampled time series.
    """
    if date_col not in df.columns or value_col not in df.columns:
        return {"error": "Column not found"}
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df = df.dropna(subset=[date_col])
    ts = df.set_index(date_col)[value_col].resample(freq.replace('M', 'ME') if freq == 'M' else freq).sum().dropna()
    if len(ts) < 3:
        return {"error": "Not enough time periods for trend detection"}

    x = np.arange(len(ts))
    slope, intercept, r_value, p_value, std_err = stats.linregress(x, ts.values)
    trend_dir = "upward" if slope > 0 else "downward"
    return {
        "type": "trend",
        "value_col": value_col,
        "freq": freq,
        "periods": len(ts),
        "slope": round(float(slope), 4),
        "r_squared": round(float(r_value ** 2), 4),
        "p_value": round(float(p_value), 6),
        "trend_direction": trend_dir,
        "is_significant": bool(p_value < 0.05),
        "series": [{"period": str(k), "value": float(v)} for k, v in ts.items()],
    }


def detect_anomalies(df: pd.DataFrame, col: str, z_threshold: float = 2.5) -> Dict[str, Any]:
    """Detect anomalous values using Z-score method."""
    if col not in df.columns:
        return {"error": f"Column '{col}' not found"}
    s = df[col].dropna()
    z_scores = np.abs(stats.zscore(s))
    anomaly_mask = z_scores > z_threshold
    anomalies = s[anomaly_mask]
    return {
        "type": "anomaly_detection",
        "col": col,
        "z_threshold": z_threshold,
        "total_points": int(len(s)),
        "anomaly_count": int(anomaly_mask.sum()),
        "anomaly_pct": round(float(anomaly_mask.mean() * 100), 2),
        "anomaly_values": [round(float(v), 4) for v in anomalies.head(20).tolist()],
    }


def category_breakdown(df: pd.DataFrame, cat_col: str, value_col: str, top_n: int = 10) -> Dict[str, Any]:
    """Breakdown a value column by category with share percentages."""
    if cat_col not in df.columns or value_col not in df.columns:
        return {"error": "Column not found"}
    grouped = df.groupby(cat_col)[value_col].sum().sort_values(ascending=False)
    total = grouped.sum()
    result = []
    for cat, val in grouped.head(top_n).items():
        result.append({
            "category": str(cat),
            "value": round(float(val), 4),
            "share_pct": round(float(val / total * 100), 2) if total else 0.0,
        })
    return {
        "type": "category_breakdown",
        "cat_col": cat_col,
        "value_col": value_col,
        "total": round(float(total), 4),
        "breakdown": result,
    }
