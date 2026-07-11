"""
数据挖掘服务
提供聚类、分类、关联规则等挖掘结果的查询与分析功能。
"""

import json
from typing import Dict, Any, Optional, List, Tuple

import pandas as pd
import streamlit as st

from src.app.services.data_loader import (
    load_cluster_summary, load_classification_feasibility,
    load_association_rules, load_interpreted_rules,
    load_frequent_itemsets, load_model_metadata, load_wide_table,
)


# ──────────────────────────────────────────
# 聚类分析
# ──────────────────────────────────────────

@st.cache_data(show_spinner="计算聚类指标...")
def get_cluster_metrics() -> Dict[str, Any]:
    """获取聚类分析核心指标"""
    meta = load_model_metadata()
    summary = load_cluster_summary()

    metrics = {
        'n_clusters': 0,
        'n_features': 0,
        'total_clustered': 0,
        'cluster_details': [],
    }

    if meta and 'clustering' in meta:
        metrics['n_clusters'] = meta['clustering'].get('n_clusters', 0)
        metrics['n_features'] = meta['clustering'].get('n_features', 0)

    if summary is not None and not summary.empty:
        metrics['total_clustered'] = int(summary['样本数'].sum())
        for _, row in summary.iterrows():
            metrics['cluster_details'].append({
                'cluster_id': int(row.get('簇编号', 0)),
                'size': int(row.get('样本数', 0)),
                'pct': float(row.get('占比', '0%').rstrip('%')),
                'promotion_price_mean': float(row.get('promotion_price_均值', 0)),
                'discount_amount_mean': float(row.get('discount_amount_均值', 0)),
                'price_reduction_rate_mean': float(row.get('price_reduction_rate_均值', 0)),
            })

    return metrics


def get_cluster_labels() -> Dict[int, str]:
    """获取簇编号到中文标签的映射"""
    return {
        0: '中价高折扣型',
        1: '低价高折扣型',
        2: '高价中折扣型',
        3: '超高价大折扣型',
        4: '中高价高折扣型',
        5: '高价低折扣型',
    }


def get_cluster_features() -> List[str]:
    """获取聚类使用的特征列表"""
    # 已移除 source_discount_rate，仅保留3个特征
    return ['promotion_price', 'discount_amount', 'price_reduction_rate']


# ──────────────────────────────────────────
# 分类分析
# ──────────────────────────────────────────

@st.cache_data(show_spinner="计算分类指标...")
def get_classification_metrics() -> Dict[str, Any]:
    """获取分类分析指标"""
    feasibility = load_classification_feasibility()
    meta = load_model_metadata()

    metrics = {
        'total_targets': 0,
        'feasible_targets': 0,
        'best_model': '',
        'best_f1': None,
        'target_details': [],
        'leak_warning': False,
        'leak_features': [],
    }

    if feasibility is not None and not feasibility.empty:
        metrics['total_targets'] = len(feasibility)
        feasible = feasibility[feasibility['可行性'] == '可行']
        metrics['feasible_targets'] = len(feasible)

        for _, row in feasibility.iterrows():
            target_info = {
                'name': row.get('目标变量', ''),
                'description': row.get('描述', ''),
                'feasible': row.get('可行性', ''),
                'reason': str(row.get('原因', '')),
                'positive': int(row.get('正例数', 0)),
                'negative': int(row.get('负例数', 0)),
                'pos_ratio': float(row.get('正例占比', 0)),
                'imbalance': float(row.get('不平衡度', 0)),
            }
            # 检查泄露特征
            leak_str = row.get('泄露特征', '')
            if pd.notna(leak_str) and str(leak_str).strip():
                target_info['leak_features'] = [x.strip() for x in str(leak_str).split(',')]
                metrics['leak_warning'] = True
                metrics['leak_features'].extend(target_info['leak_features'])
            else:
                target_info['leak_features'] = []
            metrics['target_details'].append(target_info)

    if meta and 'classification' in meta:
        metrics['best_model'] = meta['classification'].get('best_model', '')
        best_f1 = meta['classification'].get('best_f1')
        if best_f1 is not None:
            metrics['best_f1'] = float(best_f1)

    return metrics


# ──────────────────────────────────────────
# 关联规则
# ──────────────────────────────────────────

@st.cache_data(show_spinner="获取关联规则...")
def get_filtered_rules(
    min_lift: float = 1.0,
    min_confidence: float = 0.0,
    min_support: float = 0.0,
    max_rules: int = 50,
    sort_by: str = 'lift',
) -> Optional[pd.DataFrame]:
    """获取过滤后的关联规则"""
    # 优先使用带中文解读的规则
    rules = load_interpreted_rules()
    if rules is None:
        rules = load_association_rules()

    if rules is None or rules.empty:
        return None

    # 过滤
    if 'lift' in rules.columns:
        rules = rules[rules['lift'] >= min_lift]
    if 'confidence' in rules.columns:
        rules = rules[rules['confidence'] >= min_confidence]
    if 'support' in rules.columns:
        rules = rules[rules['support'] >= min_support]

    # 排序
    if sort_by in rules.columns:
        rules = rules.sort_values(sort_by, ascending=False)

    return rules.head(max_rules)


@st.cache_data(show_spinner="获取关联规则统计...")
def get_association_stats() -> Dict[str, Any]:
    """获取关联规则统计"""
    rules = load_association_rules()
    interpreted = load_interpreted_rules()

    stats = {
        'total_rules': 0,
        'interpreted_rules': 0,
        'avg_lift': 0,
        'avg_confidence': 0,
        'avg_support': 0,
    }

    if interpreted is not None:
        stats['interpreted_rules'] = len(interpreted)

    if rules is not None and not rules.empty:
        stats['total_rules'] = len(rules)
        for col in ['lift', 'confidence', 'support']:
            if col in rules.columns:
                stats[f'avg_{col}'] = float(rules[col].mean())

    return stats


@st.cache_data(show_spinner="获取频繁项集统计...")
def get_frequent_itemsets_stats() -> Optional[pd.DataFrame]:
    """获取频繁项集"""
    return load_frequent_itemsets()


# ──────────────────────────────────────────
# 通用
# ──────────────────────────────────────────

@st.cache_data(show_spinner="计算分析概览...")
def get_analysis_overview() -> Dict[str, Any]:
    """获取分析概览的核心指标"""
    wide = load_wide_table()
    cluster_summary = load_cluster_summary()
    meta = load_model_metadata()
    rules = load_association_rules()

    overview = {
        'total_products': 0,
        'total_categories': 0,
        'total_merchants': 0,
        'avg_price': 0,
        'avg_discount': 0,
        'n_clusters': 0,
        'n_rules': 0,
        'classification_targets': 0,
    }

    if wide is not None:
        overview['total_products'] = len(wide)
        if 'category_name' in wide.columns:
            overview['total_categories'] = wide['category_name'].nunique()
        if 'merchant_name' in wide.columns:
            overview['total_merchants'] = wide['merchant_name'].nunique()
        if 'promotion_price' in wide.columns:
            overview['avg_price'] = float(wide['promotion_price'].mean())
        if 'price_reduction_rate' in wide.columns:
            overview['avg_discount'] = float(wide['price_reduction_rate'].mean())

    if cluster_summary is not None:
        overview['n_clusters'] = len(cluster_summary)

    if meta and 'association_rules' in meta:
        overview['n_rules'] = meta['association_rules'].get('n_rules', 0)
    elif rules is not None:
        overview['n_rules'] = len(rules)

    if meta and 'classification' in meta:
        overview['classification_targets'] = 4  # 固定的4个目标

    return overview
