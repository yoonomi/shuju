"""
模型评估模块（第四阶段）
- 通用评估指标计算
- 肘部法则可视化
- 轮廓分析可视化
- 聚类可视化
- 特征重要性可视化
- 模型元数据保存
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, silhouette_score, silhouette_samples,
    calinski_harabasz_score, davies_bouldin_score,
    confusion_matrix,
)
from sklearn.decomposition import PCA
import json

from src.utils.logger import get_logger

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

logger = get_logger()


def calculate_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_pred_proba: Optional[np.ndarray] = None
) -> Dict[str, float]:
    """计算分类评估指标

    计算准确率、精确率、召回率、F1 分数和可选 AUC。

    Args:
        y_true: 真实标签
        y_pred: 预测标签
        y_pred_proba: 预测概率（可选，用于计算 AUC）

    Returns:
        指标字典，包含 accuracy, precision, recall, f1, 以及 roc_auc（如有）
    """
    metrics = {
        'accuracy': accuracy_score(y_true, y_pred),
        'precision': precision_score(y_true, y_pred, zero_division=0),
        'recall': recall_score(y_true, y_pred, zero_division=0),
        'f1': f1_score(y_true, y_pred, zero_division=0),
    }

    if y_pred_proba is not None:
        try:
            metrics['roc_auc'] = roc_auc_score(y_true, y_pred_proba)
        except (ValueError, IndexError) as e:
            logger.warning(f"AUC 计算失败: {e}")
            metrics['roc_auc'] = 0.0

    logger.info(f"评估指标: accuracy={metrics['accuracy']:.4f}, "
                 f"precision={metrics['precision']:.4f}, "
                 f"recall={metrics['recall']:.4f}, "
                 f"f1={metrics['f1']:.4f}")
    if 'roc_auc' in metrics:
        logger.info(f"  roc_auc={metrics['roc_auc']:.4f}")

    return metrics


def plot_elbow_method(
    inertias: List[float],
    k_values: List[int],
    output_path: str
) -> None:
    """绘制肘部法则图

    Args:
        inertias: 各 K 值对应的 inertia 列表
        k_values: K 值列表
        output_path: 图片保存路径
    """
    plt.figure(figsize=(8, 5))
    plt.plot(k_values, inertias, 'bo-', linewidth=2, markersize=8)
    plt.xlabel('K 值 (聚类数)', fontsize=12)
    plt.ylabel('簇内误差平方和 (Inertia)', fontsize=12)
    plt.title('肘部法则确定最优 K 值', fontsize=14)
    plt.grid(True, alpha=0.3)
    plt.xticks(k_values)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"肘部法则图已保存: {output_path}")


def plot_silhouette_analysis(
    X: np.ndarray,
    labels: np.ndarray,
    output_path: str
) -> None:
    """绘制轮廓分析图

    Args:
        X: 特征矩阵
        labels: 聚类标签
        output_path: 图片保存路径
    """
    n_clusters = len(set(labels))
    sil_values = silhouette_samples(X, labels)
    sil_avg = silhouette_score(X, labels)

    fig, ax = plt.subplots(figsize=(10, 7))
    y_lower = 10

    for i in range(n_clusters):
        cluster_sil = sil_values[labels == i]
        cluster_sil.sort()
        size = len(cluster_sil)
        y_upper = y_lower + size

        color = plt.cm.nipy_spectral(float(i) / n_clusters)
        ax.fill_betweenx(np.arange(y_lower, y_upper), 0, cluster_sil,
                          facecolor=color, alpha=0.7)
        ax.text(-0.05, y_lower + 0.5 * size, str(i))
        y_lower = y_upper + 10

    ax.axvline(x=sil_avg, color='red', linestyle='--', label=f'平均值={sil_avg:.3f}')
    ax.set_xlabel('轮廓系数', fontsize=12)
    ax.set_ylabel('簇', fontsize=12)
    ax.set_title(f'轮廓分析图 (K={n_clusters}, 平均={sil_avg:.3f})', fontsize=14)
    ax.legend()
    ax.grid(True, alpha=0.3)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"轮廓分析图已保存: {output_path}")


def plot_cluster_visualization(
    X_pca: np.ndarray,
    labels: np.ndarray,
    output_path: str
) -> None:
    """绘制聚类 PCA 可视化

    Args:
        X_pca: PCA 降维后的 2D 坐标
        labels: 聚类标签
        output_path: 图片保存路径
    """
    n_clusters = len(set(labels))
    plt.figure(figsize=(10, 8))
    colors = plt.cm.nipy_spectral(np.linspace(0, 1, n_clusters))

    for i in range(n_clusters):
        plt.scatter(
            X_pca[labels == i, 0], X_pca[labels == i, 1],
            s=30, c=[colors[i]], label=f'簇 {i}', alpha=0.6
        )

    plt.xlabel('主成分 1', fontsize=12)
    plt.ylabel('主成分 2', fontsize=12)
    plt.title('PCA 聚类可视化', fontsize=14)
    plt.legend()
    plt.grid(True, alpha=0.3)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"聚类可视化已保存: {output_path}")


def plot_feature_importance(
    feature_names: List[str],
    importances: np.ndarray,
    output_path: str
) -> None:
    """绘制特征重要性水平条形图

    Args:
        feature_names: 特征名列表
        importances: 重要性值数组
        output_path: 图片保存路径
    """
    indices = np.argsort(importances)[::-1]
    top_n = min(20, len(importances))

    plt.figure(figsize=(10, max(6, top_n * 0.4)))
    y_pos = range(top_n)
    plt.barh(y_pos, importances[indices[:top_n]][::-1], align='center')
    plt.yticks(y_pos, [feature_names[i] for i in indices[:top_n]][::-1])
    plt.xlabel('重要性', fontsize=12)
    plt.title('特征重要性', fontsize=14)
    plt.gca().invert_yaxis()
    plt.grid(True, alpha=0.3, axis='x')

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"特征重要性图已保存: {output_path}")


def save_model_metadata(
    model_info: Dict[str, Any],
    output_path: str
) -> None:
    """保存模型元数据为 JSON 文件

    记录模型类型、参数、特征信息、评估指标等。

    Args:
        model_info: 模型信息字典（必须可 JSON 序列化）
        output_path: JSON 文件保存路径
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 确保可序列化
    def _make_serializable(obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        elif isinstance(obj, (np.floating,)):
            return float(obj)
        elif isinstance(obj, (np.bool_,)):
            return bool(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, pd.DataFrame):
            return obj.to_dict('records')
        elif isinstance(obj, pd.Series):
            return obj.to_dict()
        elif isinstance(obj, dict):
            return {k: _make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [_make_serializable(v) for v in obj]
        return obj

    serializable_info = _make_serializable(model_info)

    with open(str(output_path), 'w', encoding='utf-8') as f:
        json.dump(serializable_info, f, ensure_ascii=False, indent=2)

    logger.info(f"模型元数据已保存: {output_path}")
