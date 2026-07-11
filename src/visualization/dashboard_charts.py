"""
仪表板可视化模块
- 综合仪表板图表生成
- 供Web应用使用
"""

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np


def create_price_distribution_chart(df: pd.DataFrame) -> go.Figure:
    """创建价格分布图"""
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=df['market_price'], name='市场价', opacity=0.7))
    fig.add_trace(go.Histogram(x=df['double11_price'], name='双11价', opacity=0.7))
    fig.update_layout(title='价格分布对比', barmode='overlay', xaxis_title='价格(元)', yaxis_title='频数')
    return fig


def create_discount_scatter(df: pd.DataFrame) -> go.Figure:
    """创建折扣散点图"""
    fig = px.scatter(
        df, x='market_price', y='double11_price', color='discount_rate',
        hover_data=['product_name', 'merchant_name'],
        title='市场价 vs 双11价（颜色表示折扣力度）',
        labels={'market_price': '市场价(元)', 'double11_price': '双11价(元)'}
    )
    return fig


def create_merchant_bar(df: pd.DataFrame, top_n: int = 15) -> go.Figure:
    """创建商家商品数量条形图"""
    merchant_counts = df['merchant_name'].value_counts().head(top_n)
    fig = px.bar(
        x=merchant_counts.values, y=merchant_counts.index,
        orientation='h', title=f'Top{top_n}商家商品数量',
        labels={'x': '商品数量', 'y': '商家'}
    )
    return fig


def create_potential_scatter(df: pd.DataFrame) -> go.Figure:
    """创建销售潜力散点图"""
    fig = px.scatter(
        df, x='discount_rate', y='stock', size='sales_potential_score',
        color='potential_level', hover_data=['product_name'],
        title='销售潜力分析（折扣率 vs 库存）',
        labels={'discount_rate': '折扣率', 'stock': '库存'}
    )
    return fig


def create_cluster_plot(X: np.ndarray, labels: np.ndarray) -> go.Figure:
    """创建聚类结果Plotly图"""
    fig = px.scatter(
        x=X[:, 0], y=X[:, 1], color=labels.astype(str),
        title='商品聚类分析',
        labels={'x': '主成分1', 'y': '主成分2', 'color': '聚类'}
    )
    return fig
