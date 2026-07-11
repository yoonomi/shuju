"""
筛选器组件
提供多条件筛选交互控件：品类、商家、来源、价格区间、折扣类型、库存状态、
聚类簇、质量标记、价格范围、关键词搜索。
"""

from typing import Dict, Any, Optional, Tuple, List

import pandas as pd
import streamlit as st


def render_sidebar_filters(
    df: Optional[pd.DataFrame],
) -> Dict[str, Any]:
    """在侧边栏渲染所有筛选控件，返回筛选条件字典"""
    filters: Dict[str, Any] = {
        'category': None,
        'merchant': None,
        'source_sheet': None,
        'price_level': None,
        'discount_type': None,
        'stock_status': None,
        'cluster': None,
        'quality_flag': None,
        'price_range': None,
        'keyword': '',
        'discount_range': None,
    }

    if df is None or df.empty:
        return filters

    st.sidebar.markdown("## 🔍 数据筛选")
    st.sidebar.markdown("---")

    # 品类筛选
    if 'category_name' in df.columns:
        cats = ['全部'] + sorted(df['category_name'].dropna().unique().tolist())
        selected_cat = st.sidebar.selectbox('商品品类', cats, key='filter_category')
        if selected_cat != '全部':
            filters['category'] = selected_cat

    # 商家筛选（搜索式）
    if 'merchant_name' in df.columns:
        merchants = ['全部'] + sorted(df['merchant_name'].dropna().unique().tolist())
        selected_merchant = st.sidebar.selectbox(
            '商家', merchants, key='filter_merchant'
        )
        if selected_merchant != '全部':
            filters['merchant'] = selected_merchant

    # 来源会场筛选
    if 'source_sheet' in df.columns:
        sheets = ['全部'] + sorted(df['source_sheet'].dropna().unique().tolist())
        selected_sheet = st.sidebar.selectbox('来源会场', sheets, key='filter_sheet')
        if selected_sheet != '全部':
            filters['source_sheet'] = selected_sheet

    # 价格区间筛选
    if 'price_level_name' in df.columns:
        levels = ['全部'] + sorted(
            [x for x in df['price_level_name'].dropna().unique() if x != '未知价格']
        )
        selected_level = st.sidebar.selectbox('价格区间', levels, key='filter_price_level')
        if selected_level != '全部':
            filters['price_level'] = selected_level

    # 折扣类型筛选
    if 'discount_type' in df.columns:
        dtypes = ['全部'] + sorted(
            [x for x in df['discount_type'].dropna().unique() if x != '未知']
        )
        selected_dtype = st.sidebar.selectbox('折扣类型', dtypes, key='filter_dtype')
        if selected_dtype != '全部':
            filters['discount_type'] = selected_dtype

    # 库存状态筛选
    if 'stock_status' in df.columns:
        stocks = ['全部'] + sorted(df['stock_status'].dropna().unique().tolist())
        selected_stock = st.sidebar.selectbox('库存状态', stocks, key='filter_stock')
        if selected_stock != '全部':
            filters['stock_status'] = selected_stock

    # 质量标记筛选
    if 'data_quality_flag' in df.columns:
        qflags = ['全部', '有质量问题的记录', '无质量问题的记录']
        selected_flag = st.sidebar.selectbox('数据质量', qflags, key='filter_quality')
        if selected_flag == '有质量问题的记录':
            filters['quality_flag'] = 'has_issues'
        elif selected_flag == '无质量问题的记录':
            filters['quality_flag'] = 'clean'

    # 价格范围滑块
    if 'promotion_price' in df.columns:
        min_p = float(df['promotion_price'].min())
        max_p = float(df['promotion_price'].max())
        price_range = st.sidebar.slider(
            '促销价格范围 (元)',
            min_value=min_p,
            max_value=max_p,
            value=(min_p, max_p),
            key='filter_price_range',
        )
        filters['price_range'] = price_range

    # 折扣率范围滑块
    if 'price_reduction_rate' in df.columns:
        min_d = float(df['price_reduction_rate'].min())
        max_d = float(df['price_reduction_rate'].max())
        discount_range = st.sidebar.slider(
            '折扣率范围',
            min_value=min_d,
            max_value=max_d,
            value=(min_d, max_d),
            key='filter_discount_range',
        )
        filters['discount_range'] = discount_range

    # 关键词搜索
    keyword = st.sidebar.text_input('🔎 商品名称搜索', placeholder='输入关键词...')
    filters['keyword'] = keyword.strip()

    st.sidebar.markdown("---")
    st.sidebar.caption(f"总记录数: {len(df)}")

    return filters


def apply_filters(df: pd.DataFrame, filters: Dict[str, Any]) -> pd.DataFrame:
    """应用筛选条件到 DataFrame"""
    if df is None or df.empty:
        return df

    filtered = df.copy()

    if filters.get('category'):
        filtered = filtered[filtered['category_name'] == filters['category']]

    if filters.get('merchant'):
        filtered = filtered[filtered['merchant_name'] == filters['merchant']]

    if filters.get('source_sheet'):
        filtered = filtered[filtered['source_sheet'] == filters['source_sheet']]

    if filters.get('price_level'):
        filtered = filtered[filtered['price_level_name'] == filters['price_level']]

    if filters.get('discount_type'):
        filtered = filtered[filtered['discount_type'] == filters['discount_type']]

    if filters.get('stock_status'):
        filtered = filtered[filtered['stock_status'] == filters['stock_status']]

    if filters.get('quality_flag') == 'has_issues':
        filtered = filtered[
            filtered['data_quality_flag'].notna() & (filtered['data_quality_flag'] != '')
        ]
    elif filters.get('quality_flag') == 'clean':
        filtered = filtered[
            filtered['data_quality_flag'].isna() | (filtered['data_quality_flag'] == '')
        ]

    if filters.get('price_range'):
        lo, hi = filters['price_range']
        filtered = filtered[
            (filtered['promotion_price'] >= lo) & (filtered['promotion_price'] <= hi)
        ]

    if filters.get('discount_range'):
        lo, hi = filters['discount_range']
        filtered = filtered[
            (filtered['price_reduction_rate'] >= lo) & (filtered['price_reduction_rate'] <= hi)
        ]

    if filters.get('keyword'):
        kw = filters['keyword'].lower()
        if 'product_name' in filtered.columns:
            filtered = filtered[
                filtered['product_name'].str.lower().str.contains(kw, na=False)
            ]

    return filtered
