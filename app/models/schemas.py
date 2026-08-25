"""
SQLAlchemy ORM models for DataPilot.
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, JSON, Boolean
from app.models.database import Base


def _uuid():
    return str(uuid.uuid4())


class Dataset(Base):
    """Tracks every uploaded dataset."""
    __tablename__ = "datasets"

    id = Column(String(36), primary_key=True, default=_uuid)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    processed_path = Column(String(512), nullable=True)
    row_count = Column(Integer, nullable=True)
    column_count = Column(Integer, nullable=True)
    file_size_bytes = Column(Integer, nullable=True)
    upload_status = Column(String(50), default="pending")  # pending | processing | ready | error
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DatasetMetadata(Base):
    """Stores schema understanding output from Dataset Agent."""
    __tablename__ = "dataset_metadata"

    id = Column(String(36), primary_key=True, default=_uuid)
    dataset_id = Column(String(36), nullable=False, index=True)
    columns_info = Column(JSON, nullable=True)       # {col: {type, role, stats}}
    dimensions = Column(JSON, nullable=True)         # list of categorical columns
    measures = Column(JSON, nullable=True)           # list of numeric columns
    time_columns = Column(JSON, nullable=True)       # list of date/time columns
    quality_report = Column(JSON, nullable=True)     # full quality report dict
    quality_score = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class DashboardState(Base):
    """Stores the live dashboard state for a dataset, updated after each chat query."""
    __tablename__ = "dashboard_states"

    id = Column(String(36), primary_key=True, default=_uuid)
    dataset_id = Column(String(36), nullable=False, unique=True, index=True)
    kpis = Column(JSON, nullable=True)              # list of KPI specs
    charts = Column(JSON, nullable=True)            # list of chart specs
    filters = Column(JSON, nullable=True)           # available filter definitions
    active_filters = Column(JSON, nullable=True)    # currently applied filter values
    active_analysis = Column(JSON, nullable=True)   # last analysis result
    insight_panel = Column(Text, nullable=True)     # last AI explanation
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class QueryLog(Base):
    """Audit log for every chat query processed."""
    __tablename__ = "query_logs"

    id = Column(String(36), primary_key=True, default=_uuid)
    dataset_id = Column(String(36), nullable=False, index=True)
    user_query = Column(Text, nullable=False)
    analysis_plan = Column(JSON, nullable=True)
    agents_used = Column(JSON, nullable=True)       # list of agent names
    tool_results = Column(JSON, nullable=True)
    insights = Column(Text, nullable=True)
    validation_passed = Column(Boolean, nullable=True)
    critic_retries = Column(Integer, default=0)
    total_latency_ms = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
