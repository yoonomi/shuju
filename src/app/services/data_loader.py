"""
数据加载服务
负责加载宽表、聚类结果、分类结果、关联规则、质量报告等数据。
所有数据加载函数使用 @st.cache_data 进行缓存。
"""

import json
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Any, List

import streamlit as st

from src.app.config import (
    WIDE_TABLE_PATH, CLUSTER_SUMMARY_PATH, CLUSTER_SUMMARY_FIG_PATH,
    CLASSIFICATION_FEASIBILITY_PATH, CLASSIFICATION_FEASIBILITY_FIG_PATH,
    ASSOCIATION_RULES_PATH, INTERPRETED_RULES_PATH, FREQUENT_ITEMSETS_PATH,
    MODEL_METADATA_PATH, MODEL_METADATA_FIG_PATH,
    CLEANING_LOG_PATH, FIELD_MAPPING_PATH,
)


# ──────────────────────────────────────────
# 辅助函数
# ──────────────────────────────────────────

def _read_csv_safe(path: Path, **kwargs) -> Optional[pd.DataFrame]:
    """安全读取 CSV 文件，文件不存在时返回 None"""
    if not path.exists():
        return None
    try:
        kwargs.setdefault('encoding', 'utf-8-sig')
        kwargs.setdefault('low_memory', False)
        return pd.read_csv(path, **kwargs)
    except Exception as e:
        st.error(f"读取文件失败: {path.name} - {e}")
        return None


def _read_json_safe(path: Path) -> Optional[Dict[str, Any]]:
    """安全读取 JSON 文件"""
    if not path.exists():
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        st.error(f"读取JSON失败: {path.name} - {e}")
        return None


# ──────────────────────────────────────────
# 数据加载函数（@st.cache_data 装饰）
# ──────────────────────────────────────────

@st.cache_data(show_spinner="加载宽表数据...")
def load_wide_table() -> Optional[pd.DataFrame]:
    """加载分析宽表"""
    return _read_csv_safe(WIDE_TABLE_PATH)


@st.cache_data(show_spinner="加载聚类结果...")
def load_cluster_summary() -> Optional[pd.DataFrame]:
    """加载簇摘要统计"""
    # 优先从 data/mining/clustering 加载
    df = _read_csv_safe(CLUSTER_SUMMARY_PATH)
    if df is not None:
        return df
    # 回退到 reports/figures/mining
    return _read_csv_safe(CLUSTER_SUMMARY_FIG_PATH)


@st.cache_data(show_spinner="加载分类可行性评估...")
def load_classification_feasibility() -> Optional[pd.DataFrame]:
    """加载分类可行性评估结果"""
    df = _read_csv_safe(CLASSIFICATION_FEASIBILITY_PATH)
    if df is not None:
        return df
    return _read_csv_safe(CLASSIFICATION_FEASIBILITY_FIG_PATH)


@st.cache_data(show_spinner="加载关联规则...")
def load_association_rules() -> Optional[pd.DataFrame]:
    """加载关联规则（原始格式）"""
    return _read_csv_safe(ASSOCIATION_RULES_PATH)


@st.cache_data(show_spinner="加载解读后的关联规则...")
def load_interpreted_rules() -> Optional[pd.DataFrame]:
    """加载带中文解读的关联规则"""
    return _read_csv_safe(INTERPRETED_RULES_PATH)


@st.cache_data(show_spinner="加载频繁项集...")
def load_frequent_itemsets() -> Optional[pd.DataFrame]:
    """加载频繁项集"""
    return _read_csv_safe(FREQUENT_ITEMSETS_PATH)


@st.cache_data(show_spinner="加载模型元数据...")
def load_model_metadata() -> Optional[Dict[str, Any]]:
    """加载模型元数据 JSON"""
    data = _read_json_safe(MODEL_METADATA_PATH)
    if data is not None:
        return data
    return _read_json_safe(MODEL_METADATA_FIG_PATH)


@st.cache_data(show_spinner="加载清洗日志...")
def load_cleaning_log() -> Optional[pd.DataFrame]:
    """加载数据清洗日志"""
    return _read_csv_safe(CLEANING_LOG_PATH)


@st.cache_data(show_spinner="加载字段映射...")
def load_field_mapping() -> Optional[pd.DataFrame]:
    """加载字段名称映射"""
    return _read_csv_safe(FIELD_MAPPING_PATH)
