"""
数据质量可视化模块
- 缺失值分布图
- 异常值箱线图
- 数据清洗前后对比图
"""

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
from pathlib import Path


def plot_missing_values(missing_df: pd.DataFrame, output_path: str = None):
    """绘制缺失值分布图"""
    fig, ax = plt.subplots(figsize=(10, 6))
    missing_df = missing_df.sort_values('missing_rate', ascending=True)
    bars = ax.barh(missing_df['column'], missing_df['missing_rate'], color='coral')
    ax.set_xlabel('缺失率(%)')
    ax.set_title('各字段缺失值分布')
    ax.bar_label(bars, fmt='%.1f%%')

    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.show()


def plot_outlier_boxplot(df: pd.DataFrame, columns: list, output_path: str = None):
    """绘制异常值箱线图"""
    fig, axes = plt.subplots(1, len(columns), figsize=(5 * len(columns), 5))
    if len(columns) == 1:
        axes = [axes]

    for ax, col in zip(axes, columns):
        sns.boxplot(y=df[col], ax=ax, color='lightblue')
        ax.set_title(f'{col} 箱线图')

    plt.tight_layout()
    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.show()


def plot_quality_comparison(before: dict, after: dict, output_path: str = None):
    """绘制清洗前后数据质量对比图"""
    categories = list(before.keys())
    x = np.arange(len(categories))
    width = 0.35

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(x - width/2, list(before.values()), width, label='清洗前', color='lightcoral')
    ax.bar(x + width/2, list(after.values()), width, label='清洗后', color='lightgreen')

    ax.set_xlabel('指标')
    ax.set_ylabel('数值')
    ax.set_title('清洗前后数据质量对比')
    ax.set_xticks(x)
    ax.set_xticklabels(categories)
    ax.legend()

    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.show()
