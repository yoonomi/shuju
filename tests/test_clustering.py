"""聚类分析测试"""
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))
from src.mining.clustering import evaluate_k_values, train_kmeans, run_clustering
from src.mining.data_preparation import load_wide_table, prepare_features
from sklearn.preprocessing import StandardScaler

WIDE_TABLE = Path(__file__).parent.parent / 'data' / 'warehouse' / 'marts' / 'product_analysis_wide_table.csv'

class TestClustering:
    @classmethod
    def setup_class(cls):
        df = load_wide_table(str(WIDE_TABLE))
        X, _, _ = prepare_features(df, {'option': 'A', 'scale': False, 'handle_missing': 'median'})
        # Use non-redundant features
        cls.feature_cols = ['promotion_price', 'source_discount_rate', 'discount_amount', 'price_reduction_rate']
        available = [c for c in cls.feature_cols if c in X.columns]
        cls.X = X[available].values
        cls.scaler = StandardScaler()
        cls.X_scaled = cls.scaler.fit_transform(cls.X)
    
    def test_evaluate_k_values(self):
        results = evaluate_k_values(self.X_scaled, range(2, 6))
        assert len(results) == 4
        for k, metrics in results.items():
            assert 'silhouette' in metrics
            assert -1 <= metrics['silhouette'] <= 1
    
    def test_train_kmeans(self):
        model, labels = train_kmeans(self.X_scaled, n_clusters=4)
        assert model.n_clusters == 4
        assert len(labels) == len(self.X_scaled)
    
    def test_labels_no_nan(self):
        _, labels = train_kmeans(self.X_scaled, n_clusters=4)
        assert not pd.isna(labels).any(), "聚类标签存在空值"

class TestClusteringOutput:
    def test_cluster_count_matches_data(self):
        df = load_wide_table(str(WIDE_TABLE))
        result = run_clustering(df, 
            feature_cols=['promotion_price', 'source_discount_rate', 'discount_amount', 'price_reduction_rate'],
            n_clusters=4,
            output_dir=None)
        if result.get('success'):
            assert len(result['labels']) == len(df)
