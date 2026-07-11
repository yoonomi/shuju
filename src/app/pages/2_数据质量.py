"""
数据质量页面
展示数据质量指标、清洗前后对比、解析状态等。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.data_loader import load_wide_table, load_cleaning_log, load_field_mapping
from src.app.services.quality_service import (
    compute_quality_metrics, parse_stage_summaries, parse_duplicate_summary,
)
from src.app.components.metric_cards import render_metric_row
from src.app.components.charts import (
    render_bar_chart, render_pie_chart, render_histogram,
)
from src.app.components.data_tables import render_simple_table, render_data_table
from src.app.components.download_buttons import render_download_buttons
from src.app.components.quality_badges import (
    translate_parse_status, translate_consistency_flag, translate_quality_flag,
)


def render():
    st.title("🔍 数据质量")
    st.markdown("---")

    # 加载数据
    wide = load_wide_table()
    log = load_cleaning_log()
    field_map = load_field_mapping()
    metrics = compute_quality_metrics()

    # ── 核心质量指标 ──
    st.subheader("📊 数据质量核心指标")

    clean_count = metrics.get('clean_records', 0)
    issue_count = metrics.get('records_with_issues', 0)
    total = metrics.get('total_records', 0)

    quality_metrics = [
        ("总记录数", f"{total:,}", "清洗后的总商品记录数"),
        ("无质量问题", f"{clean_count:,}", "数据质量标记为空的记录数"),
        ("有质量问题", f"{issue_count:,}", "携带数据质量标记的记录数"),
        ("问题占比", f"{issue_count/total*100:.1f}%" if total > 0 else "N/A", "有质量问题的记录占比"),
        ("推荐理由缺失", f"{metrics.get('recommendation_missing', 0):,}", "推荐理由字段缺失的记录数"),
        ("完全重复删除", str(metrics.get('duplicate_count', 0)), "清洗过程中删除的完全重复记录数"),
    ]
    render_metric_row(quality_metrics, columns_count=3)

    st.markdown("---")

    # ── 数据质量标记分布 ──
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🏷️ 数据质量标记分布")
        qf_counts = metrics.get('quality_flag_counts', {})
        if qf_counts:
            qf_df = pd.DataFrame([
                (translate_quality_flag(k), v) for k, v in qf_counts.items()
            ], columns=['质量标记', '数量'])
            render_pie_chart(qf_df, values='数量', names='质量标记', title='质量标记占比')

    with col2:
        st.subheader("✅ 折扣一致性分布")
        cc = metrics.get('consistency_counts', {})
        if cc:
            cc_df = pd.DataFrame([
                (translate_consistency_flag(k), v) for k, v in cc.items()
            ], columns=['一致性标记', '数量'])
            render_pie_chart(cc_df, values='数量', names='一致性标记', title='折扣一致性占比')

    # ── 解析状态分布 ──
    st.subheader("📋 价格解析状态分布")
    parse_cols = st.columns(2)
    for idx, (col_name, counts) in enumerate(metrics.get('parse_status_counts', {}).items()):
        with parse_cols[idx]:
            if counts:
                ps_df = pd.DataFrame([
                    (translate_parse_status(k), v) for k, v in counts.items()
                ], columns=['解析状态', '数量'])
                label = "市场价" if "market" in col_name else "促销价"
                render_bar_chart(
                    ps_df, x='解析状态', y='数量',
                    title=f'{label}解析状态分布', color='解析状态',
                )

    st.markdown("---")

    # ── 清洗日志 ──
    st.subheader("📜 数据清洗日志")
    if log is not None and not log.empty:
        display_cols = ['step_id', 'step_name', 'field_name', 'operation',
                        'before_count', 'after_count', 'affected_count',
                        'rule_description']
        display_cols = [c for c in display_cols if c in log.columns]
        render_data_table(log[display_cols], page_size=15)
        render_download_buttons(log, filename_prefix='cleaning_log')
    else:
        st.info("清洗日志文件未找到")

    # ── 字段映射 ──
    st.subheader("🗂️ 字段名称映射")
    if field_map is not None and not field_map.empty:
        render_simple_table(field_map, max_rows=100)
    else:
        st.info("字段映射文件未找到")

    # ── 异常值清单 ──
    st.subheader("⚠️ 异常值标记")
    if wide is not None:
        anomaly_cols = [c for c in wide.columns if 'outlier' in c.lower() or 'anomaly' in c.lower()]
        if anomaly_cols:
            st.dataframe(wide[['product_name', 'category_name', 'promotion_price'] + anomaly_cols].head(20))
        else:
            st.info("宽表中未包含异常值标记字段")
