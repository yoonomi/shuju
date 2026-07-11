"""
商品分析页面
展示商品价格、折扣、库存等多维分析图表。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.data_loader import load_wide_table
from src.app.components.filters import render_sidebar_filters, apply_filters
from src.app.components.charts import (
    render_bar_chart, render_histogram, render_box_chart,
    render_scatter_chart, render_pie_chart,
)
from src.app.components.data_tables import render_data_table
from src.app.components.download_buttons import render_download_buttons


def render():
    st.title("🏷️ 商品分析")
    st.markdown("---")

    wide = load_wide_table()
    if wide is None or wide.empty:
        st.error("无法加载商品数据")
        return

    # 侧边栏筛选
    filters = render_sidebar_filters(wide)
    filtered = apply_filters(wide, filters)

    st.info(f"当前筛选后 **{len(filtered)}** 条记录（共 {len(wide)} 条）")

    # ── 价格分析 ──
    st.subheader("💰 价格分析")

    col1, col2 = st.columns(2)
    with col1:
        # 促销价格分布
        render_histogram(
            filtered, x='promotion_price', nbins=40,
            title='促销价格分布',
        )
    with col2:
        # 市场价分布
        if 'market_price' in filtered.columns:
            render_histogram(
                filtered, x='market_price', nbins=40,
                title='市场价分布',
            )

    # 品类价格箱线图
    st.subheader("📊 各品类促销价格分布")
    cat_price = filtered[filtered['category_name'].notna()]
    if not cat_price.empty:
        # 限制品类数量以便显示
        top_cats = cat_price['category_name'].value_counts().head(15).index
        cat_price = cat_price[cat_price['category_name'].isin(top_cats)]
        render_box_chart(
            cat_price, x='category_name', y='promotion_price',
            title='各品类促销价格箱线图（TOP 15品类）',
        )

    # ── 折扣分析 ──
    st.subheader("🏷️ 折扣分析")

    col1, col2 = st.columns(2)
    with col1:
        render_histogram(
            filtered, x='price_reduction_rate', nbins=40,
            title='降价幅度分布',
        )
    with col2:
        render_histogram(
            filtered, x='discount_amount', nbins=40,
            title='折扣金额分布',
        )

    # 折扣类型分布
    if 'discount_type' in filtered.columns:
        st.subheader("📋 折扣类型分布")
        dt_counts = filtered['discount_type'].value_counts().reset_index()
        dt_counts.columns = ['discount_type', 'count']
        render_pie_chart(dt_counts, values='count', names='discount_type', title='折扣类型占比')

    # ── 库存分析 ──
    st.subheader("📦 库存分析")
    if 'stock_status' in filtered.columns:
        col1, col2 = st.columns(2)
        with col1:
            ss_counts = filtered['stock_status'].value_counts().reset_index()
            ss_counts.columns = ['stock_status', 'count']
            render_pie_chart(ss_counts, values='count', names='stock_status', title='库存状态占比')
        with col2:
            if 'stock_quantity' in filtered.columns:
                stock_num = filtered[filtered['stock_quantity'].notna()]
                if not stock_num.empty:
                    render_histogram(
                        stock_num, x='stock_quantity', nbins=30,
                        title='库存数量分布（仅数值库存）',
                    )

    # ── 数据表格 ──
    st.markdown("---")
    st.subheader("📋 商品数据明细")

    display_cols = ['product_name', 'category_name', 'merchant_name',
                    'promotion_price', 'market_price', 'price_reduction_rate',
                    'discount_amount', 'stock_status', 'discount_type',
                    'data_quality_flag']
    display_cols = [c for c in display_cols if c in filtered.columns]

    render_data_table(filtered[display_cols], page_size=20)
    render_download_buttons(filtered[display_cols], filename_prefix='product_analysis')
