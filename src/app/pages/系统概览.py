"""
系统概览页面
展示项目核心指标、数据概览和关键图表。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.data_loader import load_wide_table
from src.app.services.mining_service import get_analysis_overview
from src.app.components.metric_cards import render_metric_row, render_kpi_grid
from src.app.components.charts import (
    render_bar_chart, render_pie_chart, render_histogram, render_scatter_chart,
)
from src.app.components.data_tables import render_simple_table


def render():
    st.title("📊 系统概览")
    st.markdown("---")

    # 加载数据
    wide = load_wide_table()
    overview = get_analysis_overview()

    # ── 核心指标 ──
    st.subheader("📈 核心指标")

    metrics = [
        ("商品记录数", f"{overview.get('total_products', 0):,}", "清洗后的总商品促销记录数"),
        ("商品品类数", str(overview.get('total_categories', 0)), "覆盖的细分会场/品类数量"),
        ("商家数量", f"{overview.get('total_merchants', 0):,}", "参与双11活动的商家总数"),
        ("平均促销价", f"¥{overview.get('avg_price', 0):.1f}", "所有商品的平均促销价格"),
        ("平均折扣率", f"{overview.get('avg_discount', 0)*100:.1f}%", "所有商品的平均降价幅度"),
        ("聚类分组数", str(overview.get('n_clusters', 0)), "KMeans 聚类将商品分为的组数"),
        ("关联规则数", str(overview.get('n_rules', 0)), "挖掘出的商品属性关联规则数量"),
        ("分类目标数", str(overview.get('classification_targets', 0)), "分类预测的候选目标变量数量"),
    ]
    render_metric_row(metrics, columns_count=4)

    st.markdown("---")

    if wide is not None and not wide.empty:
        col1, col2 = st.columns(2)

        with col1:
            # 品类分布
            st.subheader("🏷️ 品类分布 TOP 10")
            cat_counts = wide['category_name'].value_counts().head(10).reset_index()
            cat_counts.columns = ['category_name', 'count']
            render_bar_chart(
                cat_counts, x='category_name', y='count',
                title='各品类商品数量',
                color='count',
            )

        with col2:
            # 价格区间分布
            st.subheader("💰 价格区间分布")
            if 'price_level_name' in wide.columns:
                pl_counts = wide['price_level_name'].value_counts().reset_index()
                pl_counts.columns = ['price_level_name', 'count']
                # 排除未知价格
                pl_counts = pl_counts[pl_counts['price_level_name'] != '未知价格']
                render_pie_chart(
                    pl_counts, values='count', names='price_level_name',
                    title='商品价格区间占比',
                )

        # 促销价格分布
        st.subheader("📊 促销价格分布")
        render_histogram(
            wide, x='promotion_price', nbins=50,
            title='促销价格直方图',
        )

        # 折扣率与价格关系
        st.subheader("💹 折扣率 vs 促销价格")
        plot_df = wide.sample(min(2000, len(wide)), random_state=42)
        render_scatter_chart(
            plot_df, x='promotion_price', y='price_reduction_rate',
            title='折扣率与促销价格关系（抽样2000条）',
            color='category_name',
            hover_data=['product_name'],
        )

        # 库存状态分布
        st.subheader("📦 库存状态分布")
        if 'stock_status' in wide.columns:
            stock_counts = wide['stock_status'].value_counts().reset_index()
            stock_counts.columns = ['stock_status', 'count']
            render_pie_chart(
                stock_counts, values='count', names='stock_status',
                title='库存状态占比',
            )
    else:
        st.warning("⚠️ 宽表数据未加载，请确认数据文件是否存在。")

    st.markdown("---")
    st.caption("天猫双11商品数据仓库、数据治理与数据挖掘分析系统 | 课程设计项目")
    st.caption("数据来源：2014年天猫双11共17个商品会场数据")
