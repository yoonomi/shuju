"""
图表组件
Plotly 图表封装函数，统一图表宽度和样式。
"""

from typing import Optional, List, Dict, Any, Tuple

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# 全局图表宽度
CHART_WIDTH = None  # 自适应
CHART_HEIGHT = 400

# 配色方案
COLORS = px.colors.qualitative.Set2


def _update_layout(fig: go.Figure, title: str = '') -> go.Figure:
    """统一更新图表布局"""
    fig.update_layout(
        title=title,
        height=CHART_HEIGHT,
        margin=dict(l=40, r=20, t=40, b=40),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    )
    return fig


def render_bar_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str = '',
    color: Optional[str] = None,
    orientation: str = 'v',
    **kwargs,
) -> None:
    """渲染柱状图"""
    fig = px.bar(
        df, x=x, y=y, color=color,
        orientation=orientation,
        color_discrete_sequence=COLORS,
        **kwargs,
    )
    fig = _update_layout(fig, title)
    st.plotly_chart(fig, use_container_width=True)


def render_horizontal_bar(
    df: pd.DataFrame,
    y: str,
    x: str,
    title: str = '',
    color: Optional[str] = None,
    **kwargs,
) -> None:
    """渲染水平柱状图"""
    fig = px.bar(
        df, y=y, x=x, color=color,
        orientation='h',
        color_discrete_sequence=COLORS,
        **kwargs,
    )
    fig = _update_layout(fig, title)
    st.plotly_chart(fig, use_container_width=True)


def render_pie_chart(
    df: pd.DataFrame,
    values: str,
    names: str,
    title: str = '',
    **kwargs,
) -> None:
    """渲染饼图"""
    fig = px.pie(
        df, values=values, names=names,
        color_discrete_sequence=COLORS,
        **kwargs,
    )
    fig = _update_layout(fig, title)
    st.plotly_chart(fig, use_container_width=True)


def render_scatter_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str = '',
    color: Optional[str] = None,
    size: Optional[str] = None,
    hover_data: Optional[List[str]] = None,
    **kwargs,
) -> None:
    """渲染散点图"""
    fig = px.scatter(
        df, x=x, y=y, color=color, size=size,
        hover_data=hover_data,
        color_discrete_sequence=COLORS,
        **kwargs,
    )
    fig = _update_layout(fig, title)
    st.plotly_chart(fig, use_container_width=True)


def render_histogram(
    df: pd.DataFrame,
    x: str,
    title: str = '',
    color: Optional[str] = None,
    nbins: int = 30,
    **kwargs,
) -> None:
    """渲染直方图"""
    fig = px.histogram(
        df, x=x, color=color, nbins=nbins,
        color_discrete_sequence=COLORS,
        **kwargs,
    )
    fig = _update_layout(fig, title)
    st.plotly_chart(fig, use_container_width=True)


def render_box_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str = '',
    color: Optional[str] = None,
    **kwargs,
) -> None:
    """渲染箱线图"""
    fig = px.box(
        df, x=x, y=y, color=color,
        color_discrete_sequence=COLORS,
        **kwargs,
    )
    fig = _update_layout(fig, title)
    st.plotly_chart(fig, use_container_width=True)


def render_line_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str = '',
    color: Optional[str] = None,
    **kwargs,
) -> None:
    """渲染折线图"""
    fig = px.line(
        df, x=x, y=y, color=color,
        color_discrete_sequence=COLORS,
        **kwargs,
    )
    fig = _update_layout(fig, title)
    st.plotly_chart(fig, use_container_width=True)


def render_heatmap(
    corr_matrix: pd.DataFrame,
    title: str = '相关性热图',
    **kwargs,
) -> None:
    """渲染相关性热图"""
    fig = px.imshow(
        corr_matrix,
        text_auto='.2f',
        color_continuous_scale='RdBu_r',
        aspect='auto',
        **kwargs,
    )
    fig = _update_layout(fig, title)
    fig.update_layout(height=CHART_HEIGHT + 100)
    st.plotly_chart(fig, use_container_width=True)
