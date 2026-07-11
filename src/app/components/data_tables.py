"""
数据表格组件
提供带排序、分页功能的数据展示。
"""

from typing import Optional, List, Dict, Any, Callable

import pandas as pd
import streamlit as st


def render_data_table(
    df: pd.DataFrame,
    page_size: int = 20,
    column_config: Optional[Dict[str, Any]] = None,
    use_container_width: bool = True,
    hide_index: bool = True,
) -> None:
    """
    渲染可分页的数据表格。

    Args:
        df: 要展示的 DataFrame
        page_size: 每页行数
        column_config: st.data_editor 的 column_config 参数
        use_container_width: 是否使用容器宽度
        hide_index: 是否隐藏索引列
    """
    if df is None or df.empty:
        st.info("暂无数据")
        return

    n_rows = len(df)
    n_pages = max(1, (n_rows + page_size - 1) // page_size)

    if n_pages > 1:
        page = st.number_input(
            f'页码 (共 {n_pages} 页, {n_rows} 条记录)',
            min_value=1,
            max_value=n_pages,
            value=1,
            key=f'page_{id(df)}',
        )
        start = (page - 1) * page_size
        end = min(start + page_size, n_rows)
        display_df = df.iloc[start:end].copy()
    else:
        display_df = df.copy()

    st.dataframe(
        display_df,
        column_config=column_config,
        use_container_width=use_container_width,
        hide_index=hide_index,
    )

    if n_pages > 1:
        st.caption(f"显示第 {start+1}-{end} 条，共 {n_rows} 条记录")


def render_simple_table(
    df: pd.DataFrame,
    title: Optional[str] = None,
    max_rows: int = 50,
) -> None:
    """渲染简单表格（不带头部筛选）"""
    if title:
        st.subheader(title)

    if df is None or df.empty:
        st.info("暂无数据")
        return

    display = df.head(max_rows) if len(df) > max_rows else df
    st.dataframe(display, use_container_width=True, hide_index=True)

    if len(df) > max_rows:
        st.caption(f"仅显示前 {max_rows} 条，共 {len(df)} 条记录")
