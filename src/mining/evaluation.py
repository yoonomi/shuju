"""
挖掘模型评估模块
- 聚类效果评估（轮廓系数、肘部法则）
- 分类模型评估（准确率、精确率、召回率、F1）
- 销售潜力评分
"""

import pandas as pd
import numpy as np
from sklearn.metrics import silhouette_score, silhouette_samples


def calc_silhouette_score(X, labels) -> float:
    """计算轮廓系数评估聚类效果"""
    if len(set(labels)) < 2:
        return -1
    return silhouette_score(X, labels)


def calc_sales_potential_score(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算销售潜力评分
    综合考虑：折扣力度、库存、价格优势等因素
    """
    df = df.copy()

    # 归一化各指标
    scores = []

    # 折扣力度评分（越大越好，但有上限）
    if 'discount_rate' in df.columns:
        dr = df['discount_rate'].fillna(0)
        dr_score = (dr - dr.min()) / (dr.max() - dr.min() + 1e-6)
        scores.append(dr_score * 0.35)

    # 库存评分（库存大说明备货信心足）
    if 'stock' in df.columns:
        st = df['stock'].fillna(0).astype(float)
        st_score = (st - st.min()) / (st.max() - st.min() + 1e-6)
        scores.append(st_score * 0.25)

    # 价格优势评分（双11价相对市场价越低越好）
    if 'market_price' in df.columns and 'double11_price' in df.columns:
        mp = df['market_price'].fillna(0)
        dp = df['double11_price'].fillna(0)
        price_advantage = (mp - dp) / (mp + 1e-6)
        pa_score = (price_advantage - price_advantage.min()) / (price_advantage.max() - price_advantage.min() + 1e-6)
        scores.append(pa_score * 0.40)

    if scores:
        df['sales_potential_score'] = sum(scores) * 100
        df['potential_level'] = pd.cut(
            df['sales_potential_score'],
            bins=[0, 30, 60, 80, 100],
            labels=['低潜力', '中潜力', '高潜力', '爆款潜力']
        )

    return df
