"""
指标卡片组件
在行内使用 st.columns 展示关键指标。
"""

from typing import Dict, Any, List, Optional, Tuple

import streamlit as st


def render_metric_row(
    metrics: List[Tuple[str, str, Optional[str]]],
    columns_count: int = 4,
) -> None:
    """
    渲染一行指标卡片。

    Args:
        metrics: 列表，每个元素为 (label, value, help_text) 三元组
        columns_count: 列数
    """
    cols = st.columns(columns_count)
    for i, (label, value, help_text) in enumerate(metrics):
        with cols[i % columns_count]:
            if help_text:
                st.metric(label=label, value=value, help=help_text)
            else:
                st.metric(label=label, value=value)


def render_kpi_grid(
    metrics: Dict[str, Any],
    keys: List[str],
    labels: List[str],
    formats: Optional[List[str]] = None,
    columns_count: int = 4,
) -> None:
    """
    从指标字典中渲染 KPI 网格。

    Args:
        metrics: 指标字典
        keys: 要显示的键列表
        labels: 对应的中文标签
        formats: 格式化字符串，None 表示自动
        columns_count: 列数
    """
    if formats is None:
        formats = ['{}'] * len(keys)

    items = []
    for key, label, fmt in zip(keys, labels, formats):
        value = metrics.get(key)
        if value is None:
            display = 'N/A'
        else:
            try:
                display = fmt.format(value)
            except (ValueError, TypeError):
                display = str(value)
        items.append((label, display, None))

    render_metric_row(items, columns_count)
