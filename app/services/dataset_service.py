"""
Dataset CRUD service — saves, loads, and manages dataset files and DB records.
"""
import os
import uuid
import json
import logging
import numpy as np
import pandas as pd
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.schemas import Dataset, DatasetMetadata

logger = logging.getLogger(__name__)

PROCESSED_FOLDER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "processed"
)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)


def save_dataset_to_db(
    db: Session,
    original_filename: str,
    stored_filename: str,
    df: pd.DataFrame,
    file_size_bytes: int,
) -> Dataset:
    """Create a Dataset record and save the cleaned DataFrame as Parquet."""
    dataset_id = str(uuid.uuid4())
    parquet_path = os.path.join(PROCESSED_FOLDER, f"{dataset_id}.parquet")
    df.to_parquet(parquet_path, index=False)

    record = Dataset(
        id=dataset_id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        processed_path=parquet_path,
        row_count=len(df),
        column_count=len(df.columns),
        file_size_bytes=file_size_bytes,
        upload_status="ready",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info(f"Saved dataset {dataset_id} ({len(df)} rows, {len(df.columns)} cols)")
    return record


def load_dataset(db: Session, dataset_id: str) -> pd.DataFrame:
    """Load a previously processed dataset from Parquet."""
    record = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not record or not record.processed_path:
        raise FileNotFoundError(f"Dataset {dataset_id} not found or not yet processed.")
    if not os.path.exists(record.processed_path):
        raise FileNotFoundError(f"Parquet file missing: {record.processed_path}")
    return pd.read_parquet(record.processed_path)


def get_dataset_record(db: Session, dataset_id: str) -> Dataset:
    return db.query(Dataset).filter(Dataset.id == dataset_id).first()


def _sanitize_for_json(obj):
    """Recursively convert numpy types to native Python types for JSON serialization."""
    if isinstance(obj, dict):
        return {k: _sanitize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_sanitize_for_json(v) for v in obj]
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    elif isinstance(obj, (np.ndarray,)):
        return obj.tolist()
    return obj


def save_metadata(db: Session, dataset_id: str, metadata: dict, quality_report: dict, quality_score: float) -> DatasetMetadata:
    """Upsert DatasetMetadata record."""
    # Sanitize all values — convert numpy types to Python native types
    metadata_clean = _sanitize_for_json(metadata)
    quality_report_clean = _sanitize_for_json(quality_report)
    quality_score_clean = float(quality_score)

    existing = db.query(DatasetMetadata).filter(DatasetMetadata.dataset_id == dataset_id).first()
    if existing:
        for key, val in {
            "columns_info": metadata_clean.get("columns_info"),
            "dimensions": metadata_clean.get("dimensions"),
            "measures": metadata_clean.get("measures"),
            "time_columns": metadata_clean.get("time_columns"),
            "quality_report": quality_report_clean,
            "quality_score": quality_score_clean,
        }.items():
            setattr(existing, key, val)
        db.commit()
        return existing
    record = DatasetMetadata(
        dataset_id=dataset_id,
        columns_info=metadata_clean.get("columns_info"),
        dimensions=metadata_clean.get("dimensions"),
        measures=metadata_clean.get("measures"),
        time_columns=metadata_clean.get("time_columns"),
        quality_report=quality_report_clean,
        quality_score=quality_score_clean,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_metadata(db: Session, dataset_id: str) -> DatasetMetadata:
    return db.query(DatasetMetadata).filter(DatasetMetadata.dataset_id == dataset_id).first()
