"""
聚类分析模块 - K-means 商品分组
- 评估最优 K 值（肘部法 + 轮廓系数 + CH 指数）
- 训练 KMeans 模型
- 可视化聚类结果（PCA、轮廓图、簇大小、特征分布）
- 聚类结果解读
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score, silhouette_samples, calinski_harabasz_score
import joblib

from src.utils.logger import get_logger
from src.utils.path_utils import get_figures_dir, ensure_dir

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

logger = get_logger()


def evaluate_k_values(
    X_scaled: np.ndarray,
    k_range: range = range(2, 11)
) -> Dict[int, Dict[str, float]]:
    """评估不同 K 值下的聚类效果

    对每个 K 值计算 inertia、轮廓系数和 CH 指数。

    Args:
        X_scaled: 标准化后的特征矩阵
        k_range: K 值范围

    Returns:
        字典，键为 K 值，值为 {'inertia': float, 'silhouette': float, 'calinski_harabasz': float}
    """
    results = {}
    for k in k_range:
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X_scaled)

        sil_score = silhouette_score(X_scaled, labels) if len(set(labels)) > 1 else -1
        ch_score = calinski_harabasz_score(X_scaled, labels) if len(set(labels)) > 1 else -1

        results[int(k)] = {
            'inertia': float(kmeans.inertia_),
            'silhouette': float(sil_score),
            'calinski_harabasz': float(ch_score),
        }
        logger.info(f"  K={k}: inertia={kmeans.inertia_:.2f}, "
                     f"silhouette={sil_score:.4f}, CH={ch_score:.2f}")

    return results


def evaluate_k_values_with_constraint(
    X_scaled: np.ndarray,
    k_range: range = range(2, 11),
    min_cluster_size: int = 50
) -> Dict[int, Dict[str, Any]]:
    """评估不同 K 值下的聚类效果，并检查最小簇大小约束

    对每个 K 值计算 inertia、轮廓系数、CH 指数以及是否违反最小簇大小约束。

    Args:
        X_scaled: 标准化后的特征矩阵
        k_range: K 值范围
        min_cluster_size: 最小簇样本数阈值

    Returns:
        字典，键为 K 值，值为 {'inertia': float, 'silhouette': float,
        'calinski_harabasz': float, 'min_cluster_size_violated': bool}
    """
    results = {}
    for k in k_range:
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X_scaled)

        sil_score = silhouette_score(X_scaled, labels) if len(set(labels)) > 1 else -1
        ch_score = calinski_harabasz_score(X_scaled, labels) if len(set(labels)) > 1 else -1

        # Check min cluster size constraint
        cluster_counts = np.bincount(labels)
        min_cluster_violated = bool(np.any(cluster_counts < min_cluster_size))

        results[int(k)] = {
            'inertia': float(kmeans.inertia_),
            'silhouette': float(sil_score),
            'calinski_harabasz': float(ch_score),
            'min_cluster_size_violated': min_cluster_violated,
        }
        logger.info(f"  K={k}: inertia={kmeans.inertia_:.2f}, "
                     f"silhouette={sil_score:.4f}, CH={ch_score:.2f}, "
                     f"min_cluster_violated={min_cluster_violated}")

    return results


def apply_log_transform(
    X: np.ndarray,
    feature_cols: List[str],
    skew_cols: List[str] = ['promotion_price', 'discount_amount']
) -> Tuple[np.ndarray, List[str]]:
    """对指定偏态列应用对数变换

    使用 np.log1p 对右偏分布的特征进行变换，缓解偏态影响。

    Args:
        X: 原始特征矩阵
        feature_cols: 特征列名列表
        skew_cols: 需要对数变换的列名列表

    Returns:
        (transformed_X, transformed_notes):
        - 变换后的特征矩阵
        - 被变换的列名列表
    """
    X_transformed = X.copy()
    transformed_cols = []
    for i, col in enumerate(feature_cols):
        if col in skew_cols and i < X_transformed.shape[1]:
            # 确保非负（log1p 要求 x > -1）
            col_min = np.min(X_transformed[:, i])
            if col_min < 0:
                X_transformed[:, i] = X_transformed[:, i] - col_min + 1  # 平移确保正数
                X_transformed[:, i] = np.log1p(X_transformed[:, i])
                logger.info(f"  列 {col} 含负值(最小值={col_min:.2f})，已平移后 log1p")
            else:
                X_transformed[:, i] = np.log1p(X_transformed[:, i])
            transformed_cols.append(col)

    if transformed_cols:
        logger.info(f"对以下列应用 log1p 变换: {transformed_cols}")
    else:
        logger.info("未应用对数变换（指定列不在特征中）")

    return X_transformed, transformed_cols


def run_clustering_comparison(
    df: pd.DataFrame,
    feature_cols: List[str],
    output_dir: str
) -> Dict[str, Any]:
    """运行聚类对比实验：原始特征 vs 对数变换 vs 对数变换+去极值

    通过三种实验对比，选择最佳聚类方案。

    Args:
        df: 包含特征列的 DataFrame
        feature_cols: 用于聚类的特征列名列表
        output_dir: 输出目录

    Returns:
        包含对比结果的字典:
        - best_approach: 最佳方案名称
        - best_silhouette: 最佳轮廓系数
        - comparison: 各方案评估结果
        - recommended_k: 推荐 K 值
    """
    from sklearn.impute import SimpleImputer

    available_cols = [c for c in feature_cols if c in df.columns]
    if not available_cols:
        return {'best_approach': 'none', 'error': '没有可用的特征列'}

    X_raw = df[available_cols].values

    # Handle NaN
    nan_count = np.isnan(X_raw).sum()
    if nan_count > 0:
        imputer = SimpleImputer(strategy='median')
        X_raw = imputer.fit_transform(X_raw)
        logger.warning(f"特征矩阵包含 {nan_count} 个 NaN 值，使用中位数填充")

    experiments = {
        'raw_scaled_only': X_raw.copy(),
        'log_transformed': None,
        'log_no_outlier': None,
    }

    # Experiment 2: Log transform
    X_log, _ = apply_log_transform(X_raw.copy(), available_cols)
    experiments['log_transformed'] = X_log

    # Experiment 3: Log transform + remove top 1% extreme values (by L2 norm)
    X_log_no_outlier = X_log.copy()
    norms = np.linalg.norm(X_log_no_outlier, axis=1)
    threshold = np.percentile(norms, 99)
    outlier_mask = norms > threshold
    X_log_no_outlier_clean = X_log_no_outlier[~outlier_mask]
    logger.info(f"去除极值: 移除 {outlier_mask.sum()} 个样本 (top 1%)，剩余 {X_log_no_outlier_clean.shape[0]} 个")
    experiments['log_no_outlier'] = X_log_no_outlier_clean

    # Evaluate each experiment
    k_range = range(2, 9)
    comparison = {}

    for exp_name, X_data in experiments.items():
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_data)

        eval_results = evaluate_k_values_with_constraint(X_scaled, k_range, min_cluster_size=50)

        # Find best K: prefer highest silhouette among non-violating K values
        valid_ks = {k: v for k, v in eval_results.items() if not v.get('min_cluster_size_violated', False)}
        if valid_ks:
            best_k = max(valid_ks, key=lambda k: valid_ks[k]['silhouette'])
        else:
            best_k = max(eval_results, key=lambda k: eval_results[k]['silhouette'])

        comparison[exp_name] = {
            'evaluation': eval_results,
            'best_k': best_k,
            'best_silhouette': eval_results[best_k]['silhouette'],
            'min_cluster_violated': eval_results[best_k].get('min_cluster_size_violated', False),
        }
        logger.info(f"  实验 {exp_name}: 最佳K={best_k}, silhouette={eval_results[best_k]['silhouette']:.4f}, "
                     f"violated={comparison[exp_name]['min_cluster_violated']}")

    # Select best approach
    best_approach = max(comparison, key=lambda k: comparison[k]['best_silhouette'])
    logger.info(f"最佳聚类方案: {best_approach} (silhouette={comparison[best_approach]['best_silhouette']:.4f})")

    return {
        'best_approach': best_approach,
        'best_silhouette': comparison[best_approach]['best_silhouette'],
        'recommended_k': comparison[best_approach]['best_k'],
        'comparison': comparison,
        'available_cols': available_cols,
    }


def plot_elbow(
    inertias: List[float],
    k_range: range,
    output_path: str
) -> None:
    """绘制肘部法则图

    通过 inertia 随 K 值变化的曲线辅助选择最优 K。

    Args:
        inertias: 各 K 值对应的 inertia 列表
        k_range: K 值范围
        output_path: 图片保存路径
    """
    plt.figure(figsize=(8, 5))
    plt.plot(list(k_range), inertias, 'bo-', linewidth=2, markersize=8)
    plt.xlabel('K 值 (聚类数)', fontsize=12)
    plt.ylabel('簇内误差平方和 (Inertia)', fontsize=12)
    plt.title('肘部法则确定最优 K 值', fontsize=14)
    plt.grid(True, alpha=0.3)
    plt.xticks(list(k_range))

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"肘部法则图已保存: {output_path}")


def plot_silhouette(
    X_scaled: np.ndarray,
    labels: np.ndarray,
    k: int,
    output_path: str
) -> None:
    """绘制轮廓分析图

    展示每个样本的轮廓系数，辅助评估聚类效果。

    Args:
        X_scaled: 标准化后的特征矩阵
        labels: 聚类标签
        k: 聚类数
        output_path: 图片保存路径
    """
    n_clusters = len(set(labels))
    sil_values = silhouette_samples(X_scaled, labels)
    sil_avg = silhouette_score(X_scaled, labels)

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
    ax.set_title(f'K={k} 轮廓分析图 (平均轮廓系数={sil_avg:.3f})', fontsize=14)
    ax.legend()
    ax.grid(True, alpha=0.3)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"轮廓分析图已保存: {output_path}")


def plot_pca(
    X_scaled: np.ndarray,
    labels: np.ndarray,
    output_path: str
) -> None:
    """绘制 PCA 二维可视化

    将高维特征降维到 2D 空间，展示聚类分布。

    Args:
        X_scaled: 标准化后的特征矩阵
        labels: 聚类标签
        output_path: 图片保存路径
    """
    pca = PCA(n_components=2, random_state=42)
    X_pca = pca.fit_transform(X_scaled)

    plt.figure(figsize=(10, 8))
    n_clusters = len(set(labels))
    colors = plt.cm.nipy_spectral(np.linspace(0, 1, n_clusters))

    for i in range(n_clusters):
        plt.scatter(
            X_pca[labels == i, 0], X_pca[labels == i, 1],
            s=30, c=[colors[i]], label=f'簇 {i}', alpha=0.6
        )

    plt.xlabel(f'主成分 1 ({pca.explained_variance_ratio_[0]:.1%})', fontsize=12)
    plt.ylabel(f'主成分 2 ({pca.explained_variance_ratio_[1]:.1%})', fontsize=12)
    plt.title('PCA 聚类可视化', fontsize=14)
    plt.legend()
    plt.grid(True, alpha=0.3)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"PCA 可视化已保存: {output_path}")

    return X_pca


def plot_cluster_size(labels: np.ndarray, output_path: str) -> None:
    """绘制簇大小分布条形图

    Args:
        labels: 聚类标签
        output_path: 图片保存路径
    """
    unique, counts = np.unique(labels, return_counts=True)

    plt.figure(figsize=(8, 5))
    bars = plt.bar(unique, counts, color=plt.cm.nipy_spectral(np.linspace(0, 1, len(unique))),
                    edgecolor='black', linewidth=0.5)
    plt.xlabel('簇编号', fontsize=12)
    plt.ylabel('样本数', fontsize=12)
    plt.title('各簇样本数量分布', fontsize=14)
    plt.xticks(unique)

    for bar, count in zip(bars, counts):
        plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(counts) * 0.01,
                 str(count), ha='center', va='bottom')

    plt.grid(True, alpha=0.3, axis='y')

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"簇大小分布图已保存: {output_path}")


def plot_cluster_profile(
    df: pd.DataFrame,
    labels: np.ndarray,
    numeric_cols: List[str],
    output_path: str
) -> None:
    """绘制聚类特征分布剖面图（分组柱状图）

    对每个数值特征，按簇分组显示均值，对比各簇特征差异。

    Args:
        df: 包含原始特征数据的 DataFrame
        labels: 聚类标签
        numeric_cols: 数值特征列名列表
        output_path: 图片保存路径
    """
    df_plot = df[numeric_cols].copy()
    df_plot['cluster'] = labels
    cluster_means = df_plot.groupby('cluster')[numeric_cols].mean()

    # 标准化到 [0, 1] 方便比较
    cluster_means_norm = (cluster_means - cluster_means.min()) / (cluster_means.max() - cluster_means.min() + 1e-8)

    n_clusters = len(cluster_means)
    x = np.arange(len(numeric_cols))
    width = 0.8 / n_clusters

    fig, ax = plt.subplots(figsize=(12, 6))
    colors = plt.cm.nipy_spectral(np.linspace(0, 1, n_clusters))

    for i in range(n_clusters):
        ax.bar(x + i * width, cluster_means_norm.iloc[i],
               width, label=f'簇 {i}', color=colors[i], alpha=0.8)

    ax.set_xlabel('特征', fontsize=12)
    ax.set_ylabel('归一化均值', fontsize=12)
    ax.set_title('各簇特征分布剖面', fontsize=14)
    ax.set_xticks(x + width * (n_clusters - 1) / 2)
    ax.set_xticklabels(numeric_cols, rotation=30, ha='right')
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"簇特征剖面图已保存: {output_path}")


def train_kmeans(
    X_scaled: np.ndarray,
    n_clusters: int,
    random_state: int = 42
) -> Tuple[KMeans, np.ndarray]:
    """训练 KMeans 聚类模型

    Args:
        X_scaled: 标准化后的特征矩阵
        n_clusters: 聚类数
        random_state: 随机种子

    Returns:
        (model, labels) 元组: 训练好的模型和聚类标签
    """
    model = KMeans(n_clusters=n_clusters, random_state=random_state, n_init=10)
    labels = model.fit_predict(X_scaled)

    cluster_counts = np.bincount(labels)
    logger.info(f"KMeans 训练完成: K={n_clusters}")
    for i, count in enumerate(cluster_counts):
        logger.info(f"  簇 {i}: {count} 个样本 ({count / len(labels):.1%})")

    return model, labels


def interpret_clusters(
    df_original: pd.DataFrame,
    labels: np.ndarray,
    cluster_centers: np.ndarray,
    numeric_cols: List[str],
    cat_cols: Optional[List[str]] = None
) -> pd.DataFrame:
    """生成聚类结果解读

    对每个簇计算数值特征均值和类别特征分布，生成可供分析的汇总表。

    Args:
        df_original: 原始特征 DataFrame
        labels: 聚类标签
        cluster_centers: 聚类中心（标准化后的坐标）
        numeric_cols: 数值特征列名列表
        cat_cols: 类别特征列名列表（可选）

    Returns:
        每个簇一行，包含样本数、特征均值、类别分布等信息的 DataFrame
    """
    df = df_original.copy()
    df['cluster'] = labels

    rows = []
    for i in sorted(set(labels)):
        cluster_df = df[df['cluster'] == i]
        row = {
            '簇编号': i,
            '样本数': len(cluster_df),
            '占比': f"{len(cluster_df) / len(df) * 100:.1f}%",
        }

        # 数值特征均值
        for col in numeric_cols:
            if col in cluster_df.columns:
                row[f'{col}_均值'] = round(cluster_df[col].mean(), 4)

        # 聚类中心值
        if i < len(cluster_centers):
            for j, col in enumerate(numeric_cols):
                if j < cluster_centers.shape[1]:
                    row[f'{col}_中心'] = round(cluster_centers[i, j], 4)

        # 类别特征众数
        if cat_cols:
            for col in cat_cols:
                if col in cluster_df.columns:
                    mode_val = cluster_df[col].mode()
                    row[f'{col}_众数'] = mode_val.iloc[0] if not mode_val.empty else 'N/A'

        rows.append(row)

    summary_df = pd.DataFrame(rows)
    logger.info(f"聚类解读表已生成: {len(summary_df)} 个簇")
    return summary_df


def run_clustering(
    df: pd.DataFrame,
    feature_cols: List[str],
    n_clusters: Optional[int] = None,
    output_dir: Optional[str] = None,
    use_log_transform: bool = True,
    min_cluster_size: int = 50
) -> Dict[str, Any]:
    """运行完整聚类分析流程

    执行标准化、K 值评估（自动选择最优 K）、模型训练、
    可视化保存、结果解读等完整流程。
    支持对数变换和最小簇大小约束。

    Args:
        df: 包含特征列的 DataFrame
        feature_cols: 用于聚类的特征列名列表
        n_clusters: 聚类数，为 None 时自动选择最优 K
        output_dir: 输出目录，为 None 时使用默认路径
        use_log_transform: 是否对偏态列应用 log1p 变换
        min_cluster_size: 最小簇样本数阈值

    Returns:
        包含聚类结果的字典:
        - success: 是否成功
        - model: 训练好的 KMeans 模型
        - labels: 聚类标签
        - cluster_centers: 聚类中心
        - scaler: 使用的 StandardScaler
        - pca: PCA 模型
        - n_clusters: 最终聚类数
        - evaluation: 各 K 值的评估结果
        - summary: 聚类解读表
        - feature_cols: 使用的特征列
        - cluster_sizes: 各簇样本数字典
        - min_cluster_violated: 是否存在小于 min_cluster_size 的簇
        - log_transform_applied: 是否应用了对数变换
        - errors: 错误信息列表
    """
    if output_dir is None:
        output_dir = str(ensure_dir(get_figures_dir() / 'mining'))

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    errors = []
    result = {'success': False, 'errors': errors}

    try:
        # 检查特征列
        available_cols = [c for c in feature_cols if c in df.columns]
        if not available_cols:
            errors.append("没有可用的特征列")
            return result

        logger.info(f"开始聚类分析，特征列: {available_cols}")
        X = df[available_cols].values

        # 处理 NaN（中位数填充）
        nan_count = np.isnan(X).sum()
        if nan_count > 0:
            logger.warning(f"特征矩阵包含 {nan_count} 个 NaN 值，使用中位数填充")
            from sklearn.impute import SimpleImputer
            imputer = SimpleImputer(strategy='median')
            X = imputer.fit_transform(X)
            logger.info(f"NaN 值填充完成")

        # 对数变换（可选）
        log_transform_applied = False
        if use_log_transform:
            skew_cols = ['promotion_price', 'discount_amount']
            X, transformed_cols = apply_log_transform(X, available_cols, skew_cols)
            if transformed_cols:
                log_transform_applied = True
                logger.info(f"已应用 log1p 变换到: {transformed_cols}")

        # 标准化
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        logger.info(f"特征矩阵标准化完成: {X_scaled.shape}")

        # 评估 K 值
        k_range = range(2, 11)
        eval_results = evaluate_k_values_with_constraint(X_scaled, k_range, min_cluster_size)

        # 自动选择最优 K
        if n_clusters is None:
            # 优先选择不违反最小簇大小约束且轮廓系数最高的 K
            valid_ks = {k: v for k, v in eval_results.items() if not v.get('min_cluster_size_violated', False)}
            if valid_ks:
                best_sil_k = max(valid_ks, key=lambda k: valid_ks[k]['silhouette'])
            else:
                # 所有 K 都违反约束，退而求其次选择轮廓系数最高的
                best_sil_k = max(eval_results, key=lambda k: eval_results[k]['silhouette'])

            # 如果轮廓系数最高对应的 K 太小或太大，考虑次优
            if best_sil_k <= 2:
                sorted_by_sil = sorted(eval_results.items(), key=lambda x: x[1]['silhouette'], reverse=True)
                if len(sorted_by_sil) > 1:
                    n_clusters = sorted_by_sil[1][0]
                else:
                    n_clusters = best_sil_k
            else:
                n_clusters = best_sil_k

            logger.info(f"自动选择最优 K={n_clusters} (silhouette={eval_results[n_clusters]['silhouette']:.4f})")

        # 绘图：肘部法
        k_vals = sorted(eval_results.keys())
        inertias_list = [eval_results[k]['inertia'] for k in k_vals]
        plot_elbow(inertias_list, range(k_vals[0], k_vals[-1] + 1),
                    str(output_path / 'cluster_elbow.png'))

        # 训练 KMeans
        model, labels = train_kmeans(X_scaled, n_clusters)

        # 检查最小簇大小约束，合并小簇
        cluster_counts = np.bincount(labels)
        min_cluster_violated = bool(np.any(cluster_counts < min_cluster_size))
        if min_cluster_violated:
            logger.warning(f"存在小于 {min_cluster_size} 的极小簇，执行合并操作")
            labels = _merge_small_clusters(X_scaled, labels, min_cluster_size)

            # 重新统计合并后的簇
            cluster_counts_after = np.bincount(labels)
            logger.info(f"合并后簇大小分布: {dict(enumerate(cluster_counts_after))}")
            n_clusters = len(cluster_counts_after)

            # 用合并后的标签重新计算轮廓系数（如果簇数 > 1）
            if n_clusters > 1:
                new_sil = silhouette_score(X_scaled, labels)
                logger.info(f"合并后轮廓系数: {new_sil:.4f}")

        # 计算最终簇大小
        final_cluster_counts = np.bincount(labels)
        cluster_sizes = {f'cluster_{i}': int(count) for i, count in enumerate(final_cluster_counts)}

        # 绘图：轮廓分析
        if len(set(labels)) > 1:
            plot_silhouette(X_scaled, labels, n_clusters,
                            str(output_path / 'cluster_silhouette.png'))

        # 绘图：PCA 可视化
        pca = PCA(n_components=2, random_state=42)
        X_pca = pca.fit_transform(X_scaled)
        plot_pca(X_scaled, labels, str(output_path / 'cluster_pca.png'))

        # 绘图：簇大小
        plot_cluster_size(labels, str(output_path / 'cluster_size.png'))

        # 绘图：特征剖面
        plot_cluster_profile(df, labels, available_cols,
                             str(output_path / 'cluster_profile.png'))

        # 簇解读
        summary_df = interpret_clusters(
            df, labels, model.cluster_centers_, available_cols
        )
        summary_path = output_path / 'cluster_summary.csv'
        summary_df.to_csv(summary_path, index=False, encoding='utf-8-sig')
        logger.info(f"聚类摘要已保存: {summary_path}")

        # 保存模型
        model_path = output_path / 'kmeans_model.joblib'
        joblib.dump(model, str(model_path))
        scaler_path = output_path / 'kmeans_scaler.joblib'
        joblib.dump(scaler, str(scaler_path))
        pca_path = output_path / 'kmeans_pca.joblib'
        joblib.dump(pca, str(pca_path))
        logger.info(f"模型已保存: {model_path}, {scaler_path}, {pca_path}")

        result.update({
            'success': True,
            'model': model,
            'labels': labels.tolist(),
            'cluster_centers': model.cluster_centers_.tolist(),
            'scaler': scaler,
            'pca': pca,
            'X_scaled': X_scaled,
            'X_pca': X_pca,
            'n_clusters': n_clusters,
            'evaluation': eval_results,
            'summary': summary_df,
            'feature_cols': available_cols,
            'output_dir': str(output_path),
            'best_silhouette': eval_results[n_clusters]['silhouette'] if n_clusters in eval_results else None,
            'cluster_sizes': cluster_sizes,
            'min_cluster_violated': min_cluster_violated,
            'log_transform_applied': log_transform_applied,
        })

    except Exception as e:
        errors.append(str(e))
        logger.error(f"聚类分析失败: {e}", exc_info=True)

    return result


def _merge_small_clusters(
    X_scaled: np.ndarray,
    labels: np.ndarray,
    min_cluster_size: int = 50
) -> np.ndarray:
    """将小于 min_cluster_size 的极小簇合并到最近的大簇

    Args:
        X_scaled: 标准化后的特征矩阵
        labels: 聚类标签
        min_cluster_size: 最小簇样本数阈值

    Returns:
        合并后的标签数组
    """
    new_labels = labels.copy()
    cluster_counts = np.bincount(labels)
    n_clusters = len(cluster_counts)

    # 计算各簇中心
    centroids = np.array([X_scaled[labels == i].mean(axis=0) for i in range(n_clusters)])

    # 找出小簇和大簇
    small_clusters = [i for i, c in enumerate(cluster_counts) if c < min_cluster_size]
    large_clusters = [i for i, c in enumerate(cluster_counts) if c >= min_cluster_size]

    if not large_clusters:
        # 所有簇都小，不做合并
        logger.warning("所有簇都小于最小阈值，跳过合并")
        return new_labels

    # 对每个小簇，找到最近的邻居（优先大簇）
    next_label = n_clusters  # 不会用到
    for small_c in sorted(small_clusters, reverse=True):
        small_mask = labels == small_c
        small_centroid = centroids[small_c]

        # 计算到所有其他簇的距离
        distances = []
        for other_c in range(n_clusters):
            if other_c == small_c:
                continue
            dist = np.linalg.norm(small_centroid - centroids[other_c])
            # 优先合并到大簇
            priority = 0 if other_c in large_clusters else 1
            distances.append((dist, priority, other_c))

        # 选择最近的簇（优先大簇）
        distances.sort(key=lambda x: (x[1], x[0]))
        target_c = distances[0][2]

        new_labels[small_mask] = target_c
        logger.info(f"  簇 {small_c} ({cluster_counts[small_c]} 样本) -> 合并到簇 {target_c}")

    # 重新编号标签（保持连续）
    unique_new = sorted(set(new_labels))
    mapping = {old: new for new, old in enumerate(unique_new)}
    new_labels = np.array([mapping[l] for l in new_labels])

    return new_labels
