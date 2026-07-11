"""数据挖掘数据准备测试"""
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))
from src.mining.data_preparation import load_wide_table, check_modeling_data, prepare_features

WIDE_TABLE = Path(__file__).parent.parent / 'data' / 'warehouse' / 'marts' / 'product_analysis_wide_table.csv'

class TestDataLoading:
    def test_wide_table_exists(self):
        assert WIDE_TABLE.exists()
    
    def test_load_wide_table(self):
        df = load_wide_table(str(WIDE_TABLE))
        assert len(df) > 0
        assert 'promotion_fact_key' in df.columns
    
    def test_promotion_key_unique(self):
        df = load_wide_table(str(WIDE_TABLE))
        assert df['promotion_fact_key'].is_unique, "promotion_fact_key 不唯一"
    
    def test_check_modeling_data(self):
        df = load_wide_table(str(WIDE_TABLE))
        profile = check_modeling_data(df)
        assert profile['row_count'] == len(df)

class TestFeaturePreparation:
    def test_option_a_features(self):
        df = load_wide_table(str(WIDE_TABLE))
        X, _, info = prepare_features(df, {'option': 'A', 'scale': False, 'handle_missing': 'median'})
        assert X is not None
        assert 'quality_issue_count' in X.columns
    
    def test_no_inf_values(self):
        df = load_wide_table(str(WIDE_TABLE))
        X, _, _ = prepare_features(df, {'option': 'A', 'scale': False, 'handle_missing': 'median'})
        assert not np.isinf(X.values).any(), "特征矩阵包含无穷值"
