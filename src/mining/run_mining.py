"""
数据挖掘主流程编排模块（第四阶段）
=====================================
串联数据准备、聚类分析、分类预测、关联规则挖掘、
泄露检查、模型保存、报告生成等完整数据挖掘流程。
"""

import sys
import time
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Any

from src.utils.logger import get_logger, setup_logger
from src.utils.path_utils import (
    get_project_root, get_figures_dir, get_reports_dir, ensure_dir,
)

# 挖掘模块
from src.mining.data_preparation import (
    load_wide_table, check_modeling_data, prepare_features, generate_modeling_report,
)
from src.mining.clustering import run_clustering
from src.mining.classification import run_classification
from src.mining.association_rules import run_association_rules
from src.mining.leakage_checker import run_leakage_check, generate_leakage_report
from src.mining.model_interpretation import generate_mining_summary
from src.mining.model_evaluation import save_model_metadata

logger = get_logger()


# ============================================================
# 路径配置
# ============================================================

def _get_stage4_paths() -> Dict[str, Path]:
    """获取第四阶段各输出路径

    Returns:
        包含各输出目录和文件路径的字典
    """
    root = get_project_root()
    warehouse_dir = root / 'data' / 'warehouse'
    figures_dir = get_figures_dir()
    reports_dir = get_reports_dir()
    mining_fig_dir = ensure_dir(figures_dir / 'mining')
    # 统一模型存储路径到 data/mining/models/
    mining_model_dir = ensure_dir(root / 'data' / 'mining' / 'models')
    mining_cluster_dir = ensure_dir(root / 'data' / 'mining' / 'clustering')
    mining_assoc_dir = ensure_dir(root / 'data' / 'mining' / 'association')
    mining_class_dir = ensure_dir(root / 'data' / 'mining' / 'classification')
    mining_report_dir = ensure_dir(reports_dir / 'mining')

    return {
        'wide_table': warehouse_dir / 'marts' / 'product_analysis_wide_table.csv',
        'mining_figures': mining_fig_dir,
        'mining_models': mining_model_dir,
        'mining_clustering': mining_cluster_dir,
        'mining_association': mining_assoc_dir,
        'mining_classification': mining_class_dir,
        'mining_reports': mining_report_dir,
        'modeling_report': reports_dir / 'data_quality' / 'modeling_data_report.xlsx',
        'mining_summary': mining_report_dir / '数据挖掘结果总结.md',
        'cluster_model': mining_model_dir / 'kmeans_model.joblib',
        'cluster_scaler': mining_model_dir / 'clustering_scaler.joblib',
        'cluster_pca': mining_model_dir / 'pca_model.joblib',
        'classifier_model': mining_model_dir / 'best_classifier.joblib',
        'model_metadata': mining_model_dir / 'model_metadata.json',
        'leakage_report': reports_dir / 'data_quality' / 'leakage_check_report.xlsx',
        'cluster_summary': mining_cluster_dir / 'product_clusters.csv',
        'freq_itemsets': mining_assoc_dir / 'frequent_itemsets.csv',
        'assoc_rules': mining_assoc_dir / 'association_rules.csv',
        'class_predictions': mining_class_dir / 'classification_predictions.csv',
    }


# ============================================================
# 核心编排函数
# ============================================================

def run_stage4(
    input_path: Optional[str] = None,
    validate: bool = False
) -> Dict[str, Any]:
    """运行第四阶段：数据挖掘分析

    执行完整的数据挖掘流程:
    1. 加载宽表数据
    2. 检查建模数据质量
    3. 特征工程（Option A: 不含 stock_quantity）
    4. 聚类分析（自动选择 K 值）
    5. 分类可行性评估与建模
    6. 关联规则挖掘
    7. 数据泄露检查
    8. 模型保存与报告生成

    Args:
        input_path: 宽表 CSV 路径，为 None 时使用默认路径
        validate: 是否执行全面验证

    Returns:
        挖掘分析结果摘要字典:
        - success: 是否成功
        - data_profile: 数据概况
        - clustering: 聚类结果
        - classification: 分类结果
        - association_rules: 关联规则结果
        - leakage_check: 泄露检查结果
        - elapsed_seconds: 耗时
        - errors: 错误信息列表
    """
    start_time = time.time()
    paths = _get_stage4_paths()
    errors = []

    result = {
        'success': False,
        'errors': errors,
    }

    logger.info("=" * 60)
    logger.info("  第四阶段：数据挖掘分析")
    logger.info("=" * 60)

    # ============================================================
    # Step 1: 加载宽表数据
    # ============================================================
    logger.info("\n[Step 1/8] 加载宽表数据...")
    try:
        df = load_wide_table(input_path)
    except Exception as e:
        errors.append(f"加载宽表失败: {e}")
        logger.error(f"加载宽表失败: {e}")
        result['errors'] = errors
        return result

    # ============================================================
    # Step 2: 检查建模数据
    # ============================================================
    logger.info("\n[Step 2/8] 检查建模数据质量...")
    try:
        data_profile = check_modeling_data(df)
        result['data_profile'] = data_profile
    except Exception as e:
        errors.append(f"数据检查失败: {e}")
        logger.error(f"数据检查失败: {e}")

    # ============================================================
    # Step 3: 特征工程
    # ============================================================
    logger.info("\n[Step 3/8] 特征工程...")
    try:
        # Option A: 不含 stock_quantity
        config_a = {'option': 'A', 'scale': False, 'handle_missing': 'median'}
        X_a, _, X_info_a = prepare_features(df, config_a)

        # Option B: 含 stock_quantity + stock_missing_flag
        config_b = {'option': 'B', 'scale': False, 'handle_missing': 'median'}
        X_b, _, X_info_b = prepare_features(df, config_b)

        result['feature_info_A'] = X_info_a
        result['feature_info_B'] = X_info_b
        feature_cols_a = X_info_a['numeric_features']
        feature_cols_b = X_info_b['numeric_features']

        # 生成建模报告
        generate_modeling_report(df, X_info_a, str(paths['modeling_report']))

        logger.info(f"特征工程完成 (Option A): {len(feature_cols_a)} 个特征")
        logger.info(f"特征工程完成 (Option B): {len(feature_cols_b)} 个特征")
    except Exception as e:
        errors.append(f"特征工程失败: {e}")
        logger.error(f"特征工程失败: {e}", exc_info=True)
        result['errors'] = errors
        return result

    # ============================================================
    # Step 4: 聚类分析
    # ============================================================
    logger.info("\n[Step 4/8] 聚类分析...")
    cluster_result = {'success': False}
    try:
        # 使用非冗余特征集：去除高度相关特征对
        # source_discount_rate 与 calculated_discount_rate 相关系数 0.997
        # market_price 与 promotion_price 相关系数 0.944
        # 仅保留：promotion_price, source_discount_rate, discount_amount, price_reduction_rate
        #（不含 quality_issue_count，因其可能与分类目标泄露）
        # 聚类特征（去冗余：source_discount_rate 与 price_reduction_rate 相关系数-0.997）
        # 保留 price_reduction_rate，删除 source_discount_rate
        # discount_amount 与 promotion_price 相关系数 0.874，保留两者差异信息
        cluster_feature_cols = [
            'promotion_price',
            'discount_amount',
            'price_reduction_rate',
        ]
        available_cluster = [c for c in cluster_feature_cols if c in df.columns]

        # Run clustering with log transform
        logger.info(f"聚类特征: {available_cluster}")
        cluster_result = run_clustering(
            df, available_cluster, n_clusters=None,
            use_log_transform=True, min_cluster_size=50,
            output_dir=str(paths['mining_figures'])
        )
        result['clustering'] = cluster_result

        # Log comparison info
        if cluster_result.get('success'):
            logger.info(f"聚类分析完成: K={cluster_result.get('n_clusters')}, "
                        f"silhouette={cluster_result.get('best_silhouette', 'N/A')}, "
                        f"簇规模={cluster_result.get('cluster_sizes', {})}")
            # Check min cluster violation
            if cluster_result.get('min_cluster_violated'):
                logger.warning("存在极小簇，已合并到最近的大簇")
        else:
            errors.extend(cluster_result.get('errors', []))
    except Exception as e:
        errors.append(f"聚类分析失败: {e}")
        logger.error(f"聚类分析失败: {e}", exc_info=True)

    # ============================================================
    # Step 5: 分类分析
    # ============================================================
    logger.info("\n[Step 5/8] 分类分析...")
    class_result = {'success': False}
    try:
        class_result = run_classification(
            df, output_dir=str(paths['mining_figures']), force_run=False
        )
        result['classification'] = class_result
        if class_result.get('success'):
            training = class_result.get('training', {})
            if training:
                logger.info(f"分类分析完成: 最佳模型={training.get('best_model_name')}")
            else:
                logger.info("分类分析: 无可行的分类目标")
        else:
            errors.extend(class_result.get('errors', []))
    except Exception as e:
        errors.append(f"分类分析失败: {e}")
        logger.error(f"分类分析失败: {e}", exc_info=True)

    # ============================================================
    # Step 6: 关联规则分析
    # ============================================================
    logger.info("\n[Step 6/8] 关联规则分析...")
    rule_result = {'success': False}
    try:
        rule_result = run_association_rules(
            df, cat_cols=None,
            min_support=0.02, min_confidence=0.5, min_lift=1.0,
            output_dir=str(paths['mining_figures'])
        )
        result['association_rules'] = rule_result
        if rule_result.get('success'):
            logger.info(f"关联规则分析完成: {rule_result.get('n_filtered_rules', 0)} 条规则")
        else:
            errors.extend(rule_result.get('errors', []))
    except Exception as e:
        errors.append(f"关联规则分析失败: {e}")
        logger.error(f"关联规则分析失败: {e}", exc_info=True)

    # ============================================================
    # Step 7: 泄露检查
    # ============================================================
    logger.info("\n[Step 7/8] 数据泄露检查...")
    try:
        if class_result.get('success') and class_result.get('training'):
            training = class_result['training']
            target_col = class_result.get('target_column', '__target__')
            data_dict = class_result.get('data', {})
            feature_cols = data_dict.get('feature_cols', feature_cols_a)
            train_idx = data_dict.get('train_idx')
            test_idx = data_dict.get('test_idx')

            leakage_result = run_leakage_check(
                target_col=target_col,
                feature_cols=feature_cols,
                df=df,
                train_idx=train_idx,
                test_idx=test_idx,
                product_key_col='promotion_fact_key',
            )
        else:
            # 无分类结果时的基本检查
            leakage_result = run_leakage_check(
                target_col='unknown',
                feature_cols=feature_cols_a,
                df=df,
            )
        result['leakage_check'] = leakage_result
        generate_leakage_report(leakage_result, str(paths['leakage_report']))
    except Exception as e:
        errors.append(f"泄露检查失败: {e}")
        logger.error(f"泄露检查失败: {e}", exc_info=True)

    # ============================================================
    # Step 8: 保存模型与生成报告
    # ============================================================
    logger.info("\n[Step 8/8] 保存模型与生成报告...")
    try:
        # 保存模型元数据
        model_metadata = {
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'data_shape': list(df.shape),
            'feature_info_A': X_info_a,
            'feature_info_B': X_info_b,
            'clustering': {
                'success': cluster_result.get('success', False),
                'n_clusters': cluster_result.get('n_clusters'),
                'n_features': len(feature_cols_a),
            },
            'classification': {
                'success': class_result.get('success', False),
                'best_model': class_result.get('training', {}).get('best_model_name'),
                'best_f1': class_result.get('training', {}).get('best_metrics', {}).get('f1'),
            },
            'association_rules': {
                'success': rule_result.get('success', False),
                'n_rules': rule_result.get('n_filtered_rules', 0),
            },
        }
        save_model_metadata(model_metadata, str(paths['model_metadata']))

        # 生成汇总报告
        generate_mining_summary(
            cluster_results=cluster_result,
            class_results=class_result,
            rule_results=rule_result,
            output_path=str(paths['mining_summary'])
        )

    except Exception as e:
        errors.append(f"模型保存/报告生成失败: {e}")
        logger.error(f"模型保存/报告生成失败: {e}", exc_info=True)

    # ============================================================
    # 汇总
    # ============================================================
    elapsed = time.time() - start_time
    success = len(errors) == 0

    summary = {
        'success': success,
        'data_rows': len(df),
        'data_cols': len(df.columns),
        'clustering_success': cluster_result.get('success', False),
        'classification_success': class_result.get('success', False),
        'association_rules_success': rule_result.get('success', False),
        'n_clusters': cluster_result.get('n_clusters'),
        'best_classifier': class_result.get('training', {}).get('best_model_name'),
        'n_association_rules': rule_result.get('n_filtered_rules', 0),
        'elapsed_seconds': round(elapsed, 2),
        'errors': errors,
    }

    logger.info("\n" + "=" * 60)
    logger.info("  第四阶段挖掘分析完成！")
    logger.info(f"  耗时: {elapsed:.2f} 秒")
    logger.info(f"  数据: {len(df)} 行 x {len(df.columns)} 列")
    logger.info(f"  聚类: {'✓' if cluster_result.get('success') else '✗'} "
                 f"(K={cluster_result.get('n_clusters', 'N/A')})")
    logger.info(f"  分类: {'✓' if class_result.get('success') else '✗'}")
    logger.info(f"  关联规则: {'✓' if rule_result.get('success') else '✗'} "
                 f"({rule_result.get('n_filtered_rules', 0)} 条)")
    if errors:
        logger.warning(f"  错误: {len(errors)} 个")
        for e in errors:
            logger.warning(f"    - {e}")
    logger.info("=" * 60)

    return summary


# ============================================================
# 命令行入口
# ============================================================

def main():
    """命令行入口函数"""
    validate = '--validate' in sys.argv

    # 设置文件日志
    log_dir = get_project_root() / 'reports' / 'cleaning_logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    setup_logger('keshe', log_file=str(log_dir / 'stage4_mining.log'))

    summary = run_stage4(validate=validate)

    # 输出摘要
    print("\n" + "=" * 50)
    print("第四阶段：数据挖掘分析 摘要")
    print("=" * 50)
    print(f"  状态: {'成功' if summary['success'] else '部分失败'}")
    print(f"  数据: {summary['data_rows']} 行 x {summary['data_cols']} 列")
    print(f"  聚类: {'✓' if summary['clustering_success'] else '✗'}"
           f" (K={summary['n_clusters']})")
    print(f"  分类: {'✓' if summary['classification_success'] else '✗'}"
           f" ({summary['best_classifier'] or 'N/A'})")
    print(f"  关联规则: {'✓' if summary['association_rules_success'] else '✗'}"
           f" ({summary['n_association_rules']} 条)")
    print(f"  耗时: {summary['elapsed_seconds']} 秒")

    if summary['errors']:
        print(f"\n  错误 ({len(summary['errors'])}):")
        for e in summary['errors']:
            print(f"    - {e}")

    # 验证失败时返回非零退出码
    if not summary['success']:
        sys.exit(1)


if __name__ == '__main__':
    main()
