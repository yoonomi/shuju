"""
Web 应用预检测试
验证所有必要文件是否存在、数据是否一致。
"""

import pytest
import sys
from pathlib import Path

# 添加项目根目录
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.app.config import (
    WIDE_TABLE_PATH, DATABASE_PATH,
    CLUSTER_SUMMARY_PATH, CLASSIFICATION_FEASIBILITY_PATH,
    ASSOCIATION_RULES_PATH, MODEL_METADATA_PATH,
    CLEANING_LOG_PATH, MINING_MODELS_DIR,
)


class TestAppPreflight:
    """Web 应用预检测试"""

    def _check_file(self, path: Path) -> bool:
        return path.exists()

    @pytest.mark.order1
    def test_wide_table_exists(self):
        """宽表文件必须存在"""
        assert self._check_file(WIDE_TABLE_PATH), \
            f"宽表文件不存在: {WIDE_TABLE_PATH}"

    @pytest.mark.order2
    def test_database_exists(self):
        """SQLite 数据库必须存在"""
        assert self._check_file(DATABASE_PATH), \
            f"数据库文件不存在: {DATABASE_PATH}"

    @pytest.mark.order3
    def test_cluster_summary_exists(self):
        """聚类结果摘要文件必须存在"""
        assert self._check_file(CLUSTER_SUMMARY_PATH), \
            f"聚类结果不存在: {CLUSTER_SUMMARY_PATH}"

    @pytest.mark.order4
    def test_classification_feasibility_exists(self):
        """分类可行性评估文件必须存在"""
        assert self._check_file(CLASSIFICATION_FEASIBILITY_PATH), \
            f"分类可行性文件不存在: {CLASSIFICATION_FEASIBILITY_PATH}"

    @pytest.mark.order5
    def test_association_rules_exists(self):
        """关联规则文件必须存在"""
        assert self._check_file(ASSOCIATION_RULES_PATH), \
            f"关联规则文件不存在: {ASSOCIATION_RULES_PATH}"

    @pytest.mark.order6
    def test_model_metadata_exists(self):
        """模型元数据文件必须存在"""
        assert self._check_file(MODEL_METADATA_PATH), \
            f"模型元数据不存在: {MODEL_METADATA_PATH}"

    @pytest.mark.order7
    def test_cleaning_log_exists(self):
        """清洗日志文件必须存在"""
        assert self._check_file(CLEANING_LOG_PATH), \
            f"清洗日志不存在: {CLEANING_LOG_PATH}"

    @pytest.mark.order8
    def test_models_exist(self):
        """关键模型文件必须存在"""
        models = [
            MINING_MODELS_DIR / 'kmeans_model.joblib',
            MINING_MODELS_DIR / 'clustering_scaler.joblib',
            MINING_MODELS_DIR / 'pca_model.joblib',
            MINING_MODELS_DIR / 'best_classifier.joblib',
        ]
        for model in models:
            assert self._check_file(model), f"模型文件不存在: {model}"

    @pytest.mark.order9
    def test_wide_table_has_data(self):
        """宽表应有数据记录"""
        import pandas as pd
        df = pd.read_csv(WIDE_TABLE_PATH, encoding='utf-8-sig', nrows=5)
        assert len(df) > 0, "宽表为空"

    @pytest.mark.order10
    def test_wide_table_has_required_columns(self):
        """宽表应包含必需列"""
        import pandas as pd
        df = pd.read_csv(WIDE_TABLE_PATH, encoding='utf-8-sig', nrows=0)
        required = ['product_name', 'category_name', 'merchant_name',
                     'promotion_price', 'price_reduction_rate']
        for col in required:
            assert col in df.columns, f"宽表缺少必需列: {col}"

    @pytest.mark.order11
    def test_cluster_features_no_source_discount_rate(self):
        """聚类特征不应包含 source_discount_rate"""
        import pandas as pd
        df = pd.read_csv(CLUSTER_SUMMARY_PATH, encoding='utf-8-sig')
        # 验证结果为3个特征的聚类
        assert 'source_discount_rate' not in ' '.join(df.columns), \
            "聚类结果中不应包含 source_discount_rate"
        # 验证使用的3个特征
        feature_cols = [c for c in df.columns if '均值' in c or '中心' in c]
        assert len(feature_cols) == 6, f"应恰有 6 个特征列（3均值+3中心），实际: {len(feature_cols)}"

    @pytest.mark.order12
    def test_database_has_tables(self):
        """SQLite 数据库应包含数据仓库表"""
        import sqlite3
        conn = sqlite3.connect(f'file:{DATABASE_PATH}?mode=ro', uri=True)
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        required_tables = [
            'dim_product', 'dim_category', 'dim_merchant',
            'dim_source', 'dim_price_level', 'dim_stock_status',
            'dim_discount_type', 'fact_product_promotion',
        ]
        for table in required_tables:
            assert table in tables, f"数据库缺少表: {table}"
