"""
数据挖掘结果可视化模块
- 聚类结果散点图
- 销售潜力分布图
- 关联规则网络图
"""

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np


def plot_clusters(X, labels, centers=None, output_path: str = None):
    """绘制聚类结果散点图"""
    fig, ax = plt.subplots(figsize=(10, 8))
    scatter = ax.scatter(X[:, 0], X[:, 1], c=labels, cmap='viridis', alpha=0.6, s=50)
    if centers is not None:
        ax.scatter(centers[:, 0], centers[:, 1], c='red', marker='X', s=200, label='聚类中心')
    ax.set_xlabel('特征1')
    ax.set_ylabel('特征2')
    ax.set_title('K-means聚类结果')
    plt.colorbar(scatter, ax=ax)
    ax.legend()

    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.show()


def plot_potential_distribution(df: pd.DataFrame, score_col: str = 'sales_potential_score',
                                level_col: str = 'potential_level', output_path: str = None):
    """绘制销售潜力分布图"""
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 直方图
    axes[0].hist(df[score_col].dropna(), bins=30, color='steelblue', edgecolor='white')
    axes[0].set_xlabel('销售潜力评分')
    axes[0].set_ylabel('频数')
    axes[0].set_title('销售潜力评分分布')

    # 饼图
    level_counts = df[level_col].value_counts()
    colors = ['#ff6b6b', '#ffa94d', '#69db7c', '#4dabf7']
    axes[1].pie(level_counts.values, labels=level_counts.index, autopct='%1.1f%%',
                colors=colors[:len(level_counts)], startangle=90)
    axes[1].set_title('销售潜力等级分布')

    plt.tight_layout()
    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.show()


def plot_rules_network(rules_df: pd.DataFrame, output_path: str = None):
    """绘制关联规则网络图（简单示意）"""
    fig, ax = plt.subplots(figsize=(12, 8))
    for _, rule in rules_df.head(20).iterrows():
        ax.scatter(rule.get('support', 0), rule.get('confidence', 0),
                   s=rule.get('lift', 1) * 50, alpha=0.6)

    ax.set_xlabel('支持度')
    ax.set_ylabel('置信度')
    ax.set_title('关联规则分布（点大小表示提升度）')

    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.show()
