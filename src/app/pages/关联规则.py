"""
关联规则分析页面
展示 Apriori 关联规则挖掘结果，支持过滤和排序。
注意：本项目的关联规则为属性关联（Attribute Association），而非购物篮分析。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.mining_service import (
    get_filtered_rules, get_association_stats, get_frequent_itemsets_stats,
)
from src.app.components.metric_cards import render_metric_row
from src.app.components.charts import render_bar_chart, render_scatter_chart
from src.app.components.data_tables import render_data_table, render_simple_table
from src.app.components.download_buttons import render_download_buttons

from src.app.config import ASSOCIATION_RULES_PNG_PATH


def render():
    st.title("🔗 关联规则分析")
    st.markdown("---")

    # 重要说明
    st.info("""
    ### 📌 关联规则类型说明

    本项目的关联规则挖掘基于 **Apriori 算法**，分析的是**商品属性之间的关联关系**
    （即 Attribute Association / 属性关联），**而非传统的购物篮分析**（Market Basket Analysis）。

    **因此，无法得出"购买A的用户也购买B"之类的结论**，只能得出例如：
    - "当商品满足 `discount_type=missing` 时，有 100% 的概率也满足 `stock_status=missing`"
    - "当商品为 `品类=女装` 且 `折扣类型=percentage` 时，100% 有 `stock_status=plain_numeric`"

    如需进行购物篮分析，请引入包含**多商品订单/交易数据**的数据集。
    """)

    st.markdown("---")

    # 加载统计信息
    stats = get_association_stats()
    rules = get_filtered_rules(min_lift=1.0, max_rules=200)

    # ── 核心指标 ──
    st.subheader("📊 关联规则指标")

    metrics = [
        ("总规则数", str(stats.get('total_rules', 0)), "Apriori 算法挖掘出的所有关联规则"),
        ("已解读规则", str(stats.get('interpreted_rules', 0)), "已完成中文解读的规则数量"),
        ("平均提升度", f"{stats.get('avg_lift', 0):.2f}", "平均提升度（>1 表示正相关）"),
        ("平均置信度", f"{stats.get('avg_confidence', 0)*100:.1f}%", "规则的平均置信度"),
    ]
    render_metric_row(metrics, columns_count=4)

    st.markdown("---")

    # ── 规则筛选 ──
    st.subheader("🔍 规则筛选")

    col1, col2, col3 = st.columns(3)
    with col1:
        min_lift = st.slider("最低提升度 (Lift)", 0.5, 50.0, 1.0, 0.1)
    with col2:
        min_confidence = st.slider("最低置信度", 0.0, 1.0, 0.0, 0.05)
    with col3:
        min_support = st.slider("最低支持度", 0.0, 0.5, 0.0, 0.005)

    max_rules = st.number_input("最大显示规则数", min_value=10, max_value=500, value=50, step=10)
    sort_by = st.selectbox("排序依据", ['lift', 'confidence', 'support', 'zhangs_metric'])

    filtered_rules = get_filtered_rules(
        min_lift=min_lift, min_confidence=min_confidence,
        min_support=min_support, max_rules=max_rules, sort_by=sort_by
    )

    if filtered_rules is not None and not filtered_rules.empty:
        st.success(f"找到 **{len(filtered_rules)}** 条匹配规则")

        # ── 规则展示 ──
        if 'chinese_interpretation' in filtered_rules.columns:
            # 有中文解读
            display_cols = [c for c in ['chinese_interpretation', 'lift', 'confidence', 'support',
                                         'antecedent support', 'consequent support']
                           if c in filtered_rules.columns]
            render_data_table(filtered_rules[display_cols], page_size=15)
        else:
            # 原始格式
            display_cols = ['antecedents', 'consequents', 'lift', 'confidence', 'support']
            display_cols = [c for c in display_cols if c in filtered_rules.columns]
            render_data_table(filtered_rules[display_cols], page_size=15)

        render_download_buttons(filtered_rules, filename_prefix='association_rules')

        # ── 规则散点图 ──
        st.subheader("📈 规则质量散点图")
        if len(filtered_rules) >= 3:
            plot_cols = ['support', 'confidence', 'lift']
            plot_cols = [c for c in plot_cols if c in filtered_rules.columns]
            if len(plot_cols) >= 2:
                render_scatter_chart(
                    filtered_rules, x='support', y='confidence',
                    title='支持度 vs 置信度（气泡大小=提升度）',
                    size='lift' if 'lift' in filtered_rules.columns else None,
                    hover_data=['antecedents'] if 'antecedents' in filtered_rules.columns else None,
                )
    else:
        st.info("未找到匹配的关联规则，请尝试降低筛选阈值")

    st.markdown("---")

    # ── 频繁项集 ──
    st.subheader("📦 频繁项集")
    frequent = get_frequent_itemsets_stats()
    if frequent is not None and not frequent.empty:
        render_simple_table(frequent.head(20), max_rows=20)
        render_download_buttons(frequent, filename_prefix='frequent_itemsets')
    else:
        st.info("频繁项集数据未找到")

    # ── 关联规则可视化图片 ──
    st.markdown("---")
    st.subheader("🖼️ 关联规则可视化")
    if ASSOCIATION_RULES_PNG_PATH.exists():
        st.image(str(ASSOCIATION_RULES_PNG_PATH), caption="关联规则网络图", use_container_width=True)
    else:
        st.caption("📷 关联规则网络图 (图片未生成)")
