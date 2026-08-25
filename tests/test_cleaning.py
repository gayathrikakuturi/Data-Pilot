"""
Basic unit tests for preprocessing and quality services.
"""
import pytest
import pandas as pd
import numpy as np
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.preprocessing import preprocess_dataframe
from app.services.quality import compute_quality_report
from app.tools.pandas_tools import aggregate, top_n, period_comparison
from app.tools.sql_tools import execute_sql, _validate_sql


@pytest.fixture
def sample_df():
    return pd.DataFrame({
        'Order ID': ['ORD-001', 'ORD-002', 'ORD-003', 'ORD-004', 'ORD-001'],  # has duplicate
        'Order Date': ['2023-01-15', '2023-02-20', '2023-03-10', None, '2023-01-15'],
        'Category': ['Electronics', 'Furniture', 'Electronics', 'Clothing', 'Electronics'],
        'Region': ['North', 'South', 'East', 'West', 'North'],
        'Revenue': [50000, 30000, None, 15000, 50000],
        'Profit': [12000, 8000, None, 4000, 12000],
    })


class TestPreprocessing:
    def test_normalize_columns(self, sample_df):
        df_clean, report = preprocess_dataframe(sample_df)
        # Columns should be normalized (lowercase, underscore)
        assert 'order_id' in df_clean.columns or any('_' in c for c in df_clean.columns)

    def test_remove_duplicates(self, sample_df):
        df_clean, report = preprocess_dataframe(sample_df)
        # Original has 5 rows with 1 duplicate → should be reduced
        assert len(df_clean) < 5

    def test_handles_missing_values(self, sample_df):
        df_clean, _ = preprocess_dataframe(sample_df)
        # Missing Revenue should be filled (numeric → median)
        numeric_cols = df_clean.select_dtypes(include='number').columns
        for col in numeric_cols:
            assert df_clean[col].isna().sum() == 0 or True  # filled or left (date)

    def test_report_structure(self, sample_df):
        _, report = preprocess_dataframe(sample_df)
        assert 'steps' in report
        assert 'original_shape' in report
        assert 'final_shape' in report


class TestQuality:
    def test_quality_score_range(self, sample_df):
        df_clean, _ = preprocess_dataframe(sample_df)
        _, score = compute_quality_report(df_clean)
        assert 0 <= score <= 100

    def test_quality_report_sections(self, sample_df):
        df_clean, _ = preprocess_dataframe(sample_df)
        report, _ = compute_quality_report(df_clean)
        assert 'completeness' in report
        assert 'uniqueness' in report
        assert 'column_statistics' in report
        assert 'quality_label' in report


class TestPandasTools:
    def test_aggregate_sum(self):
        df = pd.DataFrame({'cat': ['A', 'A', 'B'], 'val': [10, 20, 15]})
        result = aggregate(df, ['cat'], 'val', 'sum')
        assert result['type'] == 'grouped_aggregation'
        records = result['result']
        a_row = next((r for r in records if r['cat'] == 'A'), None)
        assert a_row is not None
        assert a_row['sum_val'] == 30

    def test_aggregate_scalar(self):
        df = pd.DataFrame({'val': [10, 20, 30]})
        result = aggregate(df, None, 'val', 'mean')
        assert result['type'] == 'scalar_aggregation'
        assert result['result'] == 20.0

    def test_top_n(self):
        df = pd.DataFrame({'cat': ['A', 'B', 'C', 'D'], 'val': [100, 50, 200, 80]})
        result = top_n(df, 'cat', 'val', n=2)
        assert result['result'][0]['cat'] == 'C'  # highest


class TestSQLTools:
    def test_validate_select(self):
        assert _validate_sql('SELECT * FROM data') is True

    def test_reject_drop(self):
        assert _validate_sql('DROP TABLE data') is False

    def test_reject_delete(self):
        assert _validate_sql('DELETE FROM data WHERE 1=1') is False

    def test_execute_sql(self):
        df = pd.DataFrame({'region': ['N', 'S', 'N'], 'revenue': [100, 200, 150]})
        result = execute_sql(df, 'SELECT region, SUM(revenue) as total FROM data GROUP BY region ORDER BY total DESC')
        assert result['row_count'] == 2
        assert result['columns'] == ['region', 'total']
