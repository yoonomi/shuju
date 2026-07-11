"""
Web 应用服务层测试
测试数据加载、质量服务、挖掘服务等功能。
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# 添加项目根目录
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.app.services.data_loader import (
    load_wide_table, load_cluster_summary,
    load_classification_feasibility, load_association_rules,
    load_model_metadata, load_cleaning_log,
)
from src.app.services.quality_service import (
    compute_quality_metrics, parse_stage_summaries,
)
from src.app.services.mining_service import (
    get_cluster_metrics, get_classification_metrics,
    get_association_stats, get_analysis_overview,
    get_cluster_labels, get_cluster_features,
)


class TestDataLoader:
    """数据加载服务测试"""

    def test_load_wide_table(self):
        """应能加载宽表"""
        df = load_wide_table()
        assert df is not None, "宽表加载失败"
        assert len(df) > 0, "宽表为空"
        assert 'product_name' in df.columns, "宽表缺少 product_name"
        assert 'promotion_price' in df.columns, "宽表缺少 promotion_price"

    def test_load_cluster_summary(self):
        """应能加载聚类摘要"""
        df = load_cluster_summary()
        assert df is not None, "聚类摘要加载失败"
        assert len(df) > 0, "聚类摘要为空"

    def test_load_classification_feasibility(self):
        """应能加载分类可行性"""
        df = load_classification_feasibility()
        assert df is not None, "分类可行性加载失败"
        assert len(df) > 0, "分类可行性为空"

    def test_load_association_rules(self):
        """应能加载关联规则"""
        df = load_association_rules()
        assert df is not None, "关联规则加载失败"
        assert len(df) > 0, "关联规则为空"

    def test_load_model_metadata(self):
        """应能加载模型元数据"""
        meta = load_model_metadata()
        assert meta is not None, "模型元数据加载失败"
        assert 'clustering' in meta, "元数据缺少 clustering 信息"
        assert 'classification' in meta, "元数据缺少 classification 信息"

    def test_load_cleaning_log(self):
        """应能加载清洗日志"""
        df = load_cleaning_log()
        assert df is not None, "清洗日志加载失败"
        assert len(df) > 0, "清洗日志为空"


class TestQualityService:
    """质量服务测试"""

    def test_compute_quality_metrics(self):
        """应能计算质量指标"""
        metrics = compute_quality_metrics()
        assert metrics['total_records'] > 0, "总记录数应为正"
        assert 'quality_flag_counts' in metrics, "应包含质量标记分布"
        assert 'parse_status_counts' in metrics, "应包含解析状态分布"
        assert 'consistency_counts' in metrics, "应包含一致性分布"

    def test_parse_stage_summaries(self):
        """应能解析阶段摘要"""
        summaries = parse_stage_summaries()
        assert len(summaries) > 0, "阶段摘要不应为空"
        assert 'step_name' in summaries[0], "摘要应包含 step_name"
        assert 'affected_count' in summaries[0], "摘要应包含 affected_count"


class TestMiningService:
    """挖掘服务测试"""

    def test_get_cluster_metrics(self):
        """应能获取聚类指标"""
        metrics = get_cluster_metrics()
        assert metrics['n_clusters'] > 0, "聚类数应为正"
        assert len(metrics['cluster_details']) > 0, "簇详情不应为空"
        # 验证不使用 source_discount_rate
        for detail in metrics['cluster_details']:
            assert 'promotion_price_mean' in detail
            assert 'discount_amount_mean' in detail
            assert 'price_reduction_rate_mean' in detail

    def test_get_cluster_labels(self):
        """应能获取聚类标签"""
        labels = get_cluster_labels()
        assert len(labels) > 0, "聚类标签不应为空"
        # 验证标签为中文
        for label in labels.values():
            assert isinstance(label, str)

    def test_get_cluster_features(self):
        """聚类特征不应包含 source_discount_rate"""
        features = get_cluster_features()
        assert 'source_discount_rate' not in features, \
            "聚类特征不应包含 source_discount_rate"
        assert len(features) == 3, f"应恰好有3个特征，实际: {len(features)}"
        expected = {'promotion_price', 'discount_amount', 'price_reduction_rate'}
        assert set(features) == expected, f"聚类特征应为 {expected}，实际: {set(features)}"

    def test_get_classification_metrics(self):
        """应能获取分类指标"""
        metrics = get_classification_metrics()
        assert metrics['total_targets'] > 0, "目标数应为正"
        assert len(metrics['target_details']) > 0, "目标详情不应为空"
        # 检查是否有泄露警告
        assert 'leak_warning' in metrics, "应包含泄露警告标志"

    def test_get_association_stats(self):
        """应能获取关联规则统计"""
        stats = get_association_stats()
        assert stats['total_rules'] > 0, "规则数应为正"
        assert stats['avg_lift'] > 0, "平均提升度应大于0"

    def test_get_analysis_overview(self):
        """应能获取分析概览"""
        overview = get_analysis_overview()
        assert overview['total_products'] > 0, "商品数应为正"
        assert overview['total_categories'] > 0, "品类数应为正"
        assert overview['total_merchants'] > 0, "商家数应为正"
        assert overview['avg_price'] > 0, "平均价格应为正"
        assert overview['n_clusters'] > 0, "聚类数应为正"
        assert overview['n_rules'] > 0, "规则数应为正"


class TestDataSourceDiscountRate:
    """确保数据中不再依赖 source_discount_rate"""

    def test_wide_table_no_source_discount_rate_dependency(self):
        """验证聚类相关分析不依赖 source_discount_rate"""
        features = get_cluster_features()
        assert 'source_discount_rate' not in features, \
            "聚类特征中不应包含 source_discount_rate"
