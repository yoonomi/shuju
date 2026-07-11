"""
数据明细页面
提供完整的数据浏览、搜索、筛选和下载功能。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.data_loader import load_wide_table
from src.app.components.filters import render_sidebar_filters, apply_filters
from src.app.components.data_tables import render_data_table
from src.app.components.download_buttons import render_download_buttons
from src.app.components.quality_badges import (
    translate_parse_status, translate_consistency_flag, translate_quality_flag,
)


def render():
    st.title("📋 数据明细")
    st.markdown("---")

    wide = load_wide_table()
    if wide is None or wide.empty:
        st.error("无法加载宽表数据")
        return

    # 侧边栏筛选
    filters = render_sidebar_filters(wide)
    filtered = apply_filters(wide, filters)

    st.info(f"当前筛选后 **{len(filtered)}** 条记录（共 {len(wide)} 条）")

    # ── 显示列选择 ──
    st.subheader("📐 显示列选择")
    all_columns = wide.columns.tolist()

    default_cols = ['product_name', 'category_name', 'merchant_name',
                    'promotion_price', 'market_price', 'price_reduction_rate',
                    'discount_amount', 'stock_status', 'discount_type',
                    'price_level_name', 'data_quality_flag']

    default_cols = [c for c in default_cols if c in all_columns]

    selected_cols = st.multiselect(
        "选择要显示的列",
        options=all_columns,
        default=default_cols,
    )

    if not selected_cols:
        selected_cols = default_cols

    # ── 数据表格 ──
    display_df = filtered[selected_cols].copy()

    # 质量标记转中文
    if 'data_quality_flag' in display_df.columns:
        display_df['data_quality_flag'] = display_df['data_quality_flag'].apply(
            lambda x: translate_quality_flag(x)
        )
    if 'market_price_parse_status' in display_df.columns:
        display_df['market_price_parse_status'] = display_df['market_price_parse_status'].apply(
            lambda x: translate_parse_status(x)
        )
    if 'promotion_price_parse_status' in display_df.columns:
        display_df['promotion_price_parse_status'] = display_df['promotion_price_parse_status'].apply(
            lambda x: translate_parse_status(x)
        )
    if 'discount_consistency_flag' in display_df.columns:
        display_df['discount_consistency_flag'] = display_df['discount_consistency_flag'].apply(
            lambda x: translate_consistency_flag(x)
        )

    # 数值格式化
    for col in ['promotion_price', 'market_price', 'discount_amount']:
        if col in display_df.columns:
            display_df[col] = display_df[col].round(1)

    if 'price_reduction_rate' in display_df.columns:
        display_df['price_reduction_rate'] = display_df['price_reduction_rate'].round(4)

    # 分页展示
    page_size = st.selectbox("每页行数", [10, 20, 50, 100], index=1)
    render_data_table(display_df, page_size=page_size)

    # ── 下载按钮 ──
    st.markdown("---")
    st.subheader("⬇️ 数据导出")
    render_download_buttons(display_df, filename_prefix='product_data_detail')

    # 全量下载
    with st.expander("导出全部数据（筛选后）"):
        st.warning(f"即将导出 {len(filtered)} 条记录的全部列")
        if st.button("准备全量导出"):
            render_download_buttons(filtered, filename_prefix='product_data_full')

    # ── 基本统计 ──
    st.markdown("---")
    st.subheader("📊 基本统计")

    if 'promotion_price' in filtered.columns:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("促销价最小值", f"¥{filtered['promotion_price'].min():.1f}")
        col2.metric("促销价中位数", f"¥{filtered['promotion_price'].median():.1f}")
        col3.metric("促销价均值", f"¥{filtered['promotion_price'].mean():.1f}")
        col4.metric("促销价最大值", f"¥{filtered['promotion_price'].max():.1f}")
