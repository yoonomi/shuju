"""
商家与品类分析页面
展示商家维度、品类维度的分析结果。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.data_loader import load_wide_table
from src.app.components.charts import (
    render_bar_chart, render_horizontal_bar, render_pie_chart,
    render_box_chart, render_scatter_chart,
)
from src.app.components.data_tables import render_data_table
from src.app.components.download_buttons import render_download_buttons


def render():
    st.title("🏪 商家与品类分析")
    st.markdown("---")

    wide = load_wide_table()
    if wide is None or wide.empty:
        st.error("无法加载商品数据")
        return

    # ── 品类分析 ──
    st.header("🏷️ 品类分析")

    col1, col2 = st.columns(2)

    with col1:
        # 各品类商品数量 TOP 15
        st.subheader("商品数量 TOP 15")
        cat_counts = wide['category_name'].value_counts().head(15).reset_index()
        cat_counts.columns = ['category_name', 'count']
        render_horizontal_bar(
            cat_counts, y='category_name', x='count',
            title='各品类商品数量',
        )

    with col2:
        # 各品类平均折扣率
        st.subheader("各品类平均折扣率 TOP 15")
        avg_discount = (
            wide.groupby('category_name')['price_reduction_rate']
            .mean().sort_values(ascending=False).head(15)
            .reset_index()
        )
        avg_discount.columns = ['category_name', 'avg_discount_rate']
        render_bar_chart(
            avg_discount, x='category_name', y='avg_discount_rate',
            title='各品类平均折扣率',
        )

    # 各品类平均价格
    st.subheader("各品类平均促销价格")
    avg_price = (
        wide.groupby('category_name')['promotion_price']
        .mean().sort_values(ascending=False).head(15)
        .reset_index()
    )
    avg_price.columns = ['category_name', 'avg_price']
    render_bar_chart(
        avg_price, x='category_name', y='avg_price',
        title='各品类平均促销价格',
    )

    # 品类价格箱线图
    st.subheader("品类促销价格分布")
    top_cats = wide['category_name'].value_counts().head(10).index
    plot_df = wide[wide['category_name'].isin(top_cats)]
    render_box_chart(
        plot_df, x='category_name', y='promotion_price',
        title='TOP 10 品类促销价格分布',
    )

    st.markdown("---")

    # ── 商家分析 ──
    st.header("🏪 商家分析")

    col1, col2 = st.columns(2)

    with col1:
        # 商品数量最多的商家 TOP 15
        st.subheader("商品数量 TOP 15 商家")
        merch_counts = wide['merchant_name'].value_counts().head(15).reset_index()
        merch_counts.columns = ['merchant_name', 'count']
        render_bar_chart(
            merch_counts, x='merchant_name', y='count',
            title='商品数量最多的商家',
        )

    with col2:
        # 商家平均折扣率
        st.subheader("平均折扣率 TOP 15 商家")
        avg_merch_discount = (
            wide.groupby('merchant_name')['price_reduction_rate']
            .mean().sort_values(ascending=False).head(15)
            .reset_index()
        )
        avg_merch_discount.columns = ['merchant_name', 'avg_discount_rate']
        render_bar_chart(
            avg_merch_discount, x='merchant_name', y='avg_discount_rate',
            title='平均折扣率最高的商家',
        )

    # 商家商品数与折扣率关系
    st.subheader("商家商品数量 vs 平均折扣率")
    merchant_stats = wide.groupby('merchant_name').agg(
        product_count=('promotion_fact_key', 'count'),
        avg_discount=('price_reduction_rate', 'mean'),
        avg_price=('promotion_price', 'mean'),
    ).reset_index()
    # 过滤大商家和小商家
    merchant_stats_plot = merchant_stats[
        (merchant_stats['product_count'] >= 3) &
        (merchant_stats['product_count'] <= 200)
    ]
    render_scatter_chart(
        merchant_stats_plot, x='product_count', y='avg_discount',
        title='商家商品数与平均折扣率关系',
        hover_data=['merchant_name'],
        color='avg_price',
    )

    # ── 来源会场分析 ──
    st.markdown("---")
    st.header("📄 来源会场分析")

    if 'source_sheet' in wide.columns:
        col1, col2 = st.columns(2)
        with col1:
            sheet_counts = wide['source_sheet'].value_counts().reset_index()
            sheet_counts.columns = ['source_sheet', 'count']
            render_bar_chart(
                sheet_counts, x='source_sheet', y='count',
                title='各来源会场商品数量',
            )
        with col2:
            # 会场平均折扣率
            sheet_discount = (
                wide.groupby('source_sheet')['price_reduction_rate']
                .mean().sort_values(ascending=False)
                .reset_index()
            )
            sheet_discount.columns = ['source_sheet', 'avg_discount_rate']
            render_bar_chart(
                sheet_discount, x='source_sheet', y='avg_discount_rate',
                title='各会场平均折扣率',
            )

    # ── 数据表 ──
    st.markdown("---")
    st.subheader("📋 商家与品类统计表")
    stats_df = wide.groupby(['category_name', 'merchant_name']).agg(
        商品数量=('promotion_fact_key', 'count'),
        平均促销价=('promotion_price', 'mean'),
        平均折扣率=('price_reduction_rate', 'mean'),
        平均折扣金额=('discount_amount', 'mean'),
    ).reset_index()
    stats_df['平均促销价'] = stats_df['平均促销价'].round(1)
    stats_df['平均折扣率'] = stats_df['平均折扣率'].round(4)
    stats_df['平均折扣金额'] = stats_df['平均折扣金额'].round(1)
    render_data_table(stats_df, page_size=15)
    render_download_buttons(stats_df, filename_prefix='category_merchant_stats')
