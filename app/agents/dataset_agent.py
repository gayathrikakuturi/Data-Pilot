"""
Dataset Understanding Agent — uses PURE HEURISTIC classification.
No LLM call here to conserve Groq TPM quota for supervisor + insight agents.
The heuristic is accurate enough for standard business datasets.
"""
import logging
import pandas as pd
from app.graph.state import DataPilotState

logger = logging.getLogger(__name__)


def dataset_agent(state: DataPilotState, df: pd.DataFrame) -> DataPilotState:
    """
    Heuristic-only schema classification — no LLM, no token usage.
    Updates: dataset_metadata
    """
    logger.info(f"[DatasetAgent] Analyzing schema for dataset {state.get('dataset_id')}")
    try:
        metadata = _heuristic_classify(df)
        logger.info(
            f"[DatasetAgent] Found {len(metadata.get('measures', []))} measures, "
            f"{len(metadata.get('dimensions', []))} dimensions"
        )
        return {**state, "dataset_metadata": metadata}
    except Exception as e:
        logger.error(f"[DatasetAgent] Error: {e}")
        return {**state, "dataset_metadata": {
            "dimensions": [], "measures": [], "time_columns": [],
            "dataset_summary": "Dataset", "columns_info": {},
        }}


def _heuristic_classify(df: pd.DataFrame) -> dict:
    """
    Accurate heuristic classification for business datasets.
    Rules:
    - datetime dtype → time
    - numeric with high cardinality (>20 unique) → measure
    - string/object with low cardinality (<50 unique) → dimension
    - string ID-like columns (high cardinality, contains 'id'/'key'/'code') → id
    - numeric with very low cardinality (<=20) → dimension (e.g. year, flag)
    """
    dimensions, measures, time_cols = [], [], []
    columns_info = {}

    # Common measure keyword hints
    measure_hints   = {"sales","revenue","profit","cost","price","amount","qty","quantity",
                       "count","total","sum","value","income","discount","margin","score"}
    id_hints        = {"id","key","code","num","number","uuid","ref","index","row"}
    time_hints      = {"date","time","year","month","quarter","period","week","day","timestamp"}

    for col in df.columns:
        dtype  = str(df[col].dtype)
        col_lo = col.lower().replace(" ", "_").replace("-", "_")
        uniq   = int(df[col].nunique())
        n      = len(df)

        # Detect datetime
        if "datetime" in dtype or any(h in col_lo for h in time_hints):
            try:
                pd.to_datetime(df[col], errors="raise")
                role = "time"
                time_cols.append(col)
                columns_info[col] = {"role": role, "dtype": dtype,
                                      "description": col.replace("_", " ").title()}
                continue
            except Exception:
                pass  # fall through to other rules

        # Numeric columns
        if pd.api.types.is_numeric_dtype(df[col]):
            if any(h in col_lo for h in id_hints) and uniq > n * 0.8:
                role = "id"
            elif uniq <= 20 and not any(h in col_lo for h in measure_hints):
                role = "dimension"
                dimensions.append(col)
            else:
                role = "measure"
                measures.append(col)
        else:
            # String/object
            if any(h in col_lo for h in id_hints) and uniq > 500:
                role = "id"
            elif uniq <= 60:
                role = "dimension"
                dimensions.append(col)
            else:
                role = "id"  # high-cardinality string = ID-like, skip in analysis

        columns_info[col] = {"role": role, "dtype": dtype,
                              "description": col.replace("_", " ").title()}

    # Build concise summary
    summary = f"Dataset with {len(df)} rows — {len(measures)} measures ({', '.join(measures[:4])})"
    if dimensions:
        summary += f", {len(dimensions)} dimensions ({', '.join(dimensions[:4])})"

    return {
        "columns_info": columns_info,
        "dimensions":   dimensions,
        "measures":     measures,
        "time_columns": time_cols,
        "dataset_summary": summary,
    }
