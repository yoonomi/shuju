"""
数据质量服务
解析数据清洗日志、质量报告，计算质量指标。
"""

import pandas as pd
from typing import Dict, Any, Optional, Tuple, List

import streamlit as st

from src.app.services.data_loader import load_cleaning_log, load_wide_table


@st.cache_data(show_spinner="计算质量指标...")
def compute_quality_metrics() -> Dict[str, Any]:
    """计算数据质量核心指标"""
    wide = load_wide_table()
    log = load_cleaning_log()

    metrics = {
        'total_records': 0,
        'clean_records': 0,
        'records_with_issues': 0,
        'duplicate_count': 0,
        'missing_count': 0,
        'parse_status_counts': {},
        'quality_flag_counts': {},
        'consistency_counts': {},
        'recommendation_missing': 0,
    }

    if wide is not None:
        metrics['total_records'] = len(wide)

        # 数据质量标记分布
        if 'data_quality_flag' in wide.columns:
            qf_counts = wide['data_quality_flag'].value_counts(dropna=False).to_dict()
            metrics['quality_flag_counts'] = {
                str(k): int(v) for k, v in qf_counts.items()
            }
            # 有问题的记录（标记非空）
            flagged = wide['data_quality_flag'].notna() & (wide['data_quality_flag'] != '')
            metrics['records_with_issues'] = int(flagged.sum())
            metrics['clean_records'] = metrics['total_records'] - metrics['records_with_issues']

        # 解析状态分布
        for col in ['market_price_parse_status', 'promotion_price_parse_status']:
            if col in wide.columns:
                counts = wide[col].value_counts(dropna=False).to_dict()
                metrics['parse_status_counts'][col] = {
                    str(k): int(v) for k, v in counts.items()
                }

        # 折扣一致性
        if 'discount_consistency_flag' in wide.columns:
            dcf = wide['discount_consistency_flag'].value_counts(dropna=False).to_dict()
            metrics['consistency_counts'] = {str(k): int(v) for k, v in dcf.items()}

        # 推荐理由缺失
        if 'recommendation_missing_flag' in wide.columns:
            metrics['recommendation_missing'] = int(
                wide['recommendation_missing_flag'].sum()
            )

    if log is not None:
        # 从日志中统计去重数量
        dup_steps = log[log['step_name'].str.contains('重复', na=False)]
        if not dup_steps.empty:
            metrics['duplicate_count'] = int(
                dup_steps['affected_count'].sum()
            )

        # 缺失值处理记录
        missing_steps = log[log['step_name'].str.contains('缺失|缺失值', na=False)]
        if not missing_steps.empty:
            metrics['missing_count'] = int(
                missing_steps['affected_count'].sum()
            )

    return metrics


@st.cache_data(show_spinner="解析清洗阶段摘要...")
def parse_stage_summaries() -> List[Dict[str, Any]]:
    """解析清洗日志，提取各阶段摘要"""
    log = load_cleaning_log()
    if log is None or log.empty:
        return []

    summaries = []
    for _, row in log.iterrows():
        summaries.append({
            'step_id': row.get('step_id', ''),
            'step_name': row.get('step_name', ''),
            'field_name': row.get('field_name', ''),
            'operation': row.get('operation', ''),
            'before_count': row.get('before_count', 0),
            'after_count': row.get('after_count', 0),
            'affected_count': row.get('affected_count', 0),
            'rule_description': str(row.get('rule_description', '')),
        })
    return summaries


@st.cache_data(show_spinner="解析重复数据摘要...")
def parse_duplicate_summary() -> Dict[str, Any]:
    """从清洗日志中提取重复数据处理摘要"""
    log = load_cleaning_log()
    if log is None:
        return {'exact_duplicates': 0, 'business_duplicates': 0}

    result = {'exact_duplicates': 0, 'business_duplicates': 0}

    if log is not None:
        exact = log[log['step_name'].str.contains('完全重复', na=False)]
        if not exact.empty:
            result['exact_duplicates'] = int(exact['affected_count'].sum())

        business = log[log['step_name'].str.contains('业务重复', na=False)]
        if not business.empty:
            result['business_duplicates'] = int(business['affected_count'].sum())

    return result
