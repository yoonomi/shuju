"""
模型解读模块（第四阶段）
- 聚类结果中文解读
- 分类模型结果解读
- 关联规则中文解读
- 生成汇总 Markdown 报告
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional, Dict, Any, List

from src.utils.logger import get_logger
from src.utils.path_utils import get_reports_dir, ensure_dir

logger = get_logger()


def interpret_clusters(
    cluster_summary_df: pd.DataFrame
) -> List[str]:
    """生成每个簇的中文特征描述

    根据聚类摘要表中的数值特征均值，为每个簇生成
    可读的中文特征描述。

    Args:
        cluster_summary_df: interpret_clusters 返回的聚类摘要 DataFrame

    Returns:
        每个簇的中文描述字符串列表
    """
    if cluster_summary_df.empty:
        return ['无聚类结果']

    descriptions = []

    for _, row in cluster_summary_df.iterrows():
        cluster_id = row['簇编号']
        size = row['样本数']
        pct = row['占比']

        # 提取特征均值
        mean_cols = [c for c in row.index if c.endswith('_均值')]
        feature_means = {c.replace('_均值', ''): row[c] for c in mean_cols if pd.notna(row[c])}

        # 构建描述
        desc_parts = [f"簇 {cluster_id}（{size} 个样本，占 {pct}）"]

        # 排序特征描述
        if feature_means:
            sorted_features = sorted(feature_means.items(), key=lambda x: x[1], reverse=True)

            high_features = sorted_features[:3]
            low_features = sorted_features[-3:]

            high_desc = '、'.join([f"{name}={val:.2f}" for name, val in high_features])
            low_desc = '、'.join([f"{name}={val:.2f}" for name, val in low_features])

            desc_parts.append(f"  特征突出: {high_desc}")
            desc_parts.append(f"  特征偏低: {low_desc}")

        descriptions.append('\n'.join(desc_parts))

    logger.info(f"已生成 {len(descriptions)} 个簇的中文描述")
    return descriptions


def interpret_classification(
    metrics: Dict[str, float],
    feature_importance: Optional[Dict[str, float]] = None,
    top_n: int = 10
) -> str:
    """生成分类模型结果的中文描述

    Args:
        metrics: 模型评估指标字典（accuracy, precision, recall, f1, roc_auc）
        feature_importance: 特征重要性字典（特征名 -> 重要性值）
        top_n: 显示前 N 个重要特征

    Returns:
        分类结果的中文描述字符串
    """
    parts = ["## 分类模型评估结果\n"]

    # 基本指标
    acc = metrics.get('accuracy', 0)
    prec = metrics.get('precision', 0)
    rec = metrics.get('recall', 0)
    f1 = metrics.get('f1', 0)
    auc = metrics.get('roc_auc', 0)

    parts.append(f"- **准确率 (Accuracy)**: {acc:.2%}")
    parts.append(f"- **精确率 (Precision)**: {prec:.2%}")
    parts.append(f"- **召回率 (Recall)**: {rec:.2%}")
    parts.append(f"- **F1 分数**: {f1:.2%}")
    parts.append(f"- **ROC AUC**: {auc:.4f}")

    # 综合评估
    if f1 >= 0.8:
        level = "优秀"
    elif f1 >= 0.6:
        level = "良好"
    elif f1 >= 0.4:
        level = "一般"
    else:
        level = "较差"

    parts.append(f"\n**总体评价**: {level} (F1={f1:.2%})")

    # 特征重要性
    if feature_importance:
        parts.append(f"\n### 前 {top_n} 个重要特征\n")
        sorted_features = sorted(
            feature_importance.items(), key=lambda x: x[1], reverse=True
        )[:top_n]

        for i, (name, imp) in enumerate(sorted_features, 1):
            parts.append(f"{i}. **{name}**: {imp:.4f}")

    return '\n'.join(parts)


def interpret_rules(
    rules_df: pd.DataFrame,
    top_n: int = 20
) -> str:
    """生成关联规则的中文解读字符串

    Args:
        rules_df: interpret_rules 返回的带解读的规则 DataFrame
        top_n: 显示前 N 条规则

    Returns:
        规则解读的 Markdown 字符串
    """
    if rules_df.empty:
        return "无关联规则"

    parts = ["## 关联规则解读\n"]

    df = rules_df.head(top_n)
    for i, (_, row) in enumerate(df.iterrows(), 1):
        ant = ' 且 '.join(sorted([str(x) for x in row['antecedents']]))
        con = ' 且 '.join(sorted([str(x) for x in row['consequents']]))
        sup = row['support']
        conf = row['confidence']
        lift = row['lift']

        is_trivial = row.get('is_trivial', False)
        trivial_tag = ' ⚠️平凡规则' if is_trivial else ''

        parts.append(
            f"{i}. **{ant}** → **{con}**{trivial_tag}  \n"
            f"   - 支持度={sup:.1%}，置信度={conf:.1%}，提升度={lift:.2f}"
        )

    return '\n'.join(parts)


def generate_mining_summary(
    cluster_results: Optional[Dict[str, Any]] = None,
    class_results: Optional[Dict[str, Any]] = None,
    rule_results: Optional[Dict[str, Any]] = None,
    output_path: Optional[str] = None
) -> None:
    """生成数据挖掘汇总报告（Markdown 格式）

    整合聚类、分类、关联规则的分析结果，生成一份
    完整的 Markdown 报告文件。

    Args:
        cluster_results: run_clustering 返回的结果
        class_results: run_classification 返回的结果
        rule_results: run_association_rules 返回的结果
        output_path: 输出 Markdown 文件路径
    """
    if output_path is None:
        output_dir = ensure_dir(get_reports_dir())
        output_path = str(output_dir / 'mining_summary_report.md')

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    parts = [
        "# 数据挖掘分析报告\n",
        f"生成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n",
        "---\n",
    ]

    # ---- 聚类部分 ----
    parts.append("## 一、聚类分析\n")
    if cluster_results and cluster_results.get('success'):
        n_clusters = cluster_results.get('n_clusters', 'N/A')
        parts.append(f"- 聚类数: {n_clusters}")
        parts.append(f"- 使用特征: {cluster_results.get('feature_cols', [])}")

        eval_results = cluster_results.get('evaluation', {})
        if eval_results:
            parts.append("\n### 各 K 值评估\n")
            for k, scores in sorted(eval_results.items()):
                parts.append(
                    f"- K={k}: inertia={scores['inertia']:.2f}, "
                    f"silhouette={scores['silhouette']:.4f}, "
                    f"CH={scores['calinski_harabasz']:.2f}"
                )

        summary = cluster_results.get('summary')
        if summary is not None and not summary.empty:
            parts.append("\n### 聚类摘要\n")
            parts.append(summary.to_markdown(index=False, floatfmt='.4f'))
    else:
        parts.append("聚类分析未执行或失败\n")
        if cluster_results:
            parts.append(f"错误: {cluster_results.get('errors', [])}\n")

    parts.append("\n---\n")

    # ---- 分类部分 ----
    parts.append("## 二、分类分析\n")
    if class_results and class_results.get('success'):
        feasibility = class_results.get('feasibility')
        if feasibility is not None:
            parts.append("### 可行性评估\n")
            parts.append(feasibility.to_markdown(index=False))
            parts.append("")

        training = class_results.get('training')
        if training:
            parts.append("\n### 模型对比\n")
            metrics_df = pd.DataFrame(training.get('all_metrics', {})).T
            parts.append(metrics_df.to_markdown(floatfmt='.4f'))

            parts.append(f"\n### 最佳模型\n")
            parts.append(f"- 模型: {training.get('best_model_name', 'N/A')}")
            best_metrics = training.get('best_metrics', {})
            parts.append(f"- Accuracy: {best_metrics.get('accuracy', 0):.4f}")
            parts.append(f"- F1: {best_metrics.get('f1', 0):.4f}")
            parts.append(f"- ROC AUC: {best_metrics.get('roc_auc', 0):.4f}")
    else:
        parts.append("分类分析未执行或跳过\n")
        if class_results:
            msg = class_results.get('message', '')
            if msg:
                parts.append(f"原因: {msg}\n")

    parts.append("\n---\n")

    # ---- 关联规则部分 ----
    parts.append("## 三、关联规则分析\n")
    if rule_results and rule_results.get('success'):
        n_rules = rule_results.get('n_filtered_rules', 0)
        parts.append(f"- 频繁项集数: {rule_results.get('n_frequent_itemsets', 0)}")
        parts.append(f"- 规则数（筛选后）: {n_rules}")
        parts.append(f"- 参数: {rule_results.get('params', {})}")

        interp = rule_results.get('interpreted_rules')
        if interp is not None and not interp.empty:
            parts.append("\n### 规则解读（Top 10）\n")
            for i, (_, row) in enumerate(interp.head(10).iterrows(), 1):
                parts.append(
                    f"{i}. {row.get('chinese_interpretation', row.get('rule', ''))}"
                )
    else:
        parts.append("关联规则分析未执行或失败\n")
        if rule_results:
            parts.append(f"错误: {rule_results.get('errors', [])}\n")

    parts.append("\n---\n")
    parts.append("*报告由系统自动生成*\n")

    content = '\n'.join(parts)

    with open(str(output_path), 'w', encoding='utf-8') as f:
        f.write(content)

    logger.info(f"挖掘汇总报告已保存: {output_path}")
