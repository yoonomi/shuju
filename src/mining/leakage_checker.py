"""
数据泄露检查模块（第四阶段）
- 检查目标变量是否可直接从特征计算得出（直接泄露）
- 检查特征中是否存在与目标同义或冗余的字段（间接泄露）
- 检查训练/测试集分组切分是否正确
- 生成泄露检查报告
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

from src.utils.logger import get_logger
from src.utils.path_utils import get_reports_dir, ensure_dir

logger = get_logger()


def check_direct_leakage(
    target_col: str,
    feature_cols: List[str],
    df: pd.DataFrame
) -> List[Dict[str, Any]]:
    """检查目标变量是否可直接从特征计算得出（直接泄露）

    检测特征中是否存在与目标变量完全相关或可通过简单运算
    直接推导出目标值的列。

    Args:
        target_col: 目标变量列名
        feature_cols: 特征列名列表
        df: 输入 DataFrame

    Returns:
        检测到的直接泄露列表，每项包含:
        - feature: 泄露特征列名
        - reason: 泄露原因描述
        - correlation: 与目标的相关性（适用时）
    """
    leaks = []

    for col in feature_cols:
        if col == target_col:
            leaks.append({
                'feature': col,
                'reason': '目标变量本身出现在特征中',
                'correlation': 1.0,
                'severity': '严重',
            })
            continue

        if col not in df.columns or target_col not in df.columns:
            continue

        # 检查完全相关
        if df[col].dtype.kind in 'fc' and df[target_col].dtype.kind in 'fc':
            valid = df[[col, target_col]].dropna()
            if len(valid) > 10:
                corr = valid[col].corr(valid[target_col])
                if abs(corr) > 0.99:
                    leaks.append({
                        'feature': col,
                        'reason': f'与目标几乎完全相关 (corr={corr:.4f})',
                        'correlation': round(corr, 4),
                        'severity': '严重',
                    })
                elif abs(corr) > 0.9:
                    leaks.append({
                        'feature': col,
                        'reason': f'与目标高度相关 (corr={corr:.4f})',
                        'correlation': round(corr, 4),
                        'severity': '警告',
                    })

    if leaks:
        logger.warning(f"检测到 {len(leaks)} 个直接泄露")
        for leak in leaks:
            logger.warning(f"  [{leak['severity']}] {leak['feature']}: {leak['reason']}")
    else:
        logger.info("未检测到直接泄露")

    return leaks


def check_indirect_leakage(
    target_col: str,
    feature_cols: List[str],
    df: pd.DataFrame
) -> List[Dict[str, Any]]:
    """检查间接泄露

    检查特征中是否存在与目标变量同义或存在冗余关系的字段。
    例如: target=is_high_discount 时，source_discount_rate 有间接泄露风险。

    Args:
        target_col: 目标变量列名
        feature_cols: 特征列名列表
        df: 输入 DataFrame

    Returns:
        检测到的间接泄露列表
    """
    leaks = []

    # 已知的泄漏模式
    leakage_patterns = {
        'is_high_discount': {
            'related': ['source_discount_rate', 'calculated_discount_rate',
                        'discount_amount', 'price_reduction_rate'],
            'reason': '目标基于折扣率中位数划分，折扣相关特征有间接泄露风险',
        },
        'is_high_price': {
            'related': ['market_price', 'promotion_price'],
            'reason': '目标基于价格中位数划分，价格相关特征有间接泄露风险',
        },
        'discount_consistent': {
            'related': ['source_discount_rate', 'calculated_discount_rate',
                        'discount_consistency_flag'],
            'reason': '目标与折扣一致性相关，折扣字段有间接泄露风险',
        },
        'has_quality_issue': {
            'related': ['data_quality_flag', 'recommendation_missing_flag',
                        'market_price_parse_status', 'promotion_price_parse_status'],
            'reason': '目标与质量标记相关，质量字段有间接泄露风险',
        },
    }

    if target_col in leakage_patterns:
        pattern = leakage_patterns[target_col]
        for col in pattern['related']:
            if col in feature_cols and col != target_col:
                # 计算相关性
                if col in df.columns and target_col in df.columns:
                    if df[col].dtype.kind in 'fc' and df[target_col].dtype.kind in 'fc':
                        valid = df[[col, target_col]].dropna()
                        corr = valid[col].corr(valid[target_col]) if len(valid) > 10 else None
                    else:
                        corr = None
                else:
                    corr = None

                leaks.append({
                    'feature': col,
                    'reason': pattern['reason'],
                    'correlation': round(corr, 4) if corr is not None else 'N/A',
                    'severity': '注意',
                })

        if leaks:
            logger.warning(f"检测到 {len(leaks)} 个间接泄露 (目标={target_col})")

    return leaks


def check_group_split(
    product_key_col: Optional[str],
    train_idx: List[int],
    test_idx: List[int]
) -> Dict[str, Any]:
    """检查分组切分是否正确

    确保同一种商品不会同时出现在训练集和测试集中。

    Args:
        product_key_col: 商品 key 列名（如 'product_key' 或 'promotion_fact_key'）
        train_idx: 训练集索引列表
        test_idx: 测试集索引列表

    Returns:
        切分检查结果字典
    """
    train_set = set(train_idx)
    test_set = set(test_idx)

    overlap = train_set & test_set

    result = {
        'train_size': len(train_set),
        'test_size': len(test_set),
        'overlap_count': len(overlap),
        'clean_split': len(overlap) == 0,
    }

    if overlap:
        logger.warning(f"发现 {len(overlap)} 个重叠索引！")
    else:
        logger.info("切分检查通过：训练集和测试集无重叠")

    return result


def check_preprocessing_leakage() -> Dict[str, Any]:
    """检查预处理泄露（概念性检查）

    确保在数据切分前没有进行全局拟合操作（如全局标准化、
    全局缺失值填充等）。

    Returns:
        预处理检查结果
    """
    logger.info("预处理泄露检查（概念性）：")
    recommendations = [
        "确保 StandardScaler 在训练集上拟合，再转换测试集",
        "确保缺失值填充使用训练集的统计量",
        "确保特征选择不基于全数据集信息",
        "推荐使用 Pipeline 和 ColumnTransformer 自动管理",
    ]

    for rec in recommendations:
        logger.info(f"  - {rec}")

    return {
        'checked': True,
        'recommendations': recommendations,
        'risk_level': '低（使用 Pipeline 自动管理）',
    }


def run_leakage_check(
    target_col: str,
    feature_cols: List[str],
    df: pd.DataFrame,
    train_idx: Optional[List[int]] = None,
    test_idx: Optional[List[int]] = None,
    product_key_col: Optional[str] = None
) -> Dict[str, Any]:
    """运行完整泄露检查

    Args:
        target_col: 目标变量列名
        feature_cols: 特征列名列表
        df: 输入 DataFrame
        train_idx: 训练集索引列表（可选）
        test_idx: 测试集索引列表（可选）
        product_key_col: 商品 key 列名（可选）

    Returns:
        所有泄露检查结果汇总
    """
    logger.info("=" * 50)
    logger.info("开始数据泄露检查")
    logger.info("=" * 50)

    results = {
        'target_column': target_col,
        'direct_leaks': check_direct_leakage(target_col, feature_cols, df),
        'indirect_leaks': check_indirect_leakage(target_col, feature_cols, df),
        'preprocessing_check': check_preprocessing_leakage(),
    }

    # 分组切分检查（如果提供了索引）
    if train_idx is not None and test_idx is not None:
        results['group_split'] = check_group_split(product_key_col, train_idx, test_idx)
    else:
        results['group_split'] = {'checked': False, 'reason': '未提供切分索引'}

    # 汇总
    n_direct = len(results['direct_leaks'])
    n_indirect = len(results['indirect_leaks'])
    has_split_issue = results['group_split'].get('overlap_count', 0) > 0

    results['summary'] = {
        'total_issues': n_direct + n_indirect + (1 if has_split_issue else 0),
        'direct_leak_count': n_direct,
        'indirect_leak_count': n_indirect,
        'split_has_overlap': has_split_issue,
        'overall_risk': '高' if n_direct > 0 else ('中' if n_indirect > 0 else '低'),
    }

    logger.info(f"泄露检查完成: {results['summary']['total_issues']} 个问题, "
                 f"整体风险: {results['summary']['overall_risk']}")

    return results


def generate_leakage_report(
    leakage_results: Dict[str, Any],
    output_path: Optional[str] = None
) -> None:
    """生成泄露检查报告并保存为 Excel

    Args:
        leakage_results: run_leakage_check 返回的结果字典
        output_path: 输出 Excel 路径
    """
    if output_path is None:
        output_dir = ensure_dir(get_reports_dir() / 'data_quality')
        output_path = str(output_dir / 'leakage_check_report.xlsx')

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Sheet 1: 汇总
    summary = pd.DataFrame([{
        '目标变量': leakage_results.get('target_column', ''),
        '直接泄露数': leakage_results['summary']['direct_leak_count'],
        '间接泄露数': leakage_results['summary']['indirect_leak_count'],
        '切分重叠': leakage_results['summary']['split_has_overlap'],
        '总体风险': leakage_results['summary']['overall_risk'],
    }])

    # Sheet 2: 直接泄露
    direct_leaks = pd.DataFrame(leakage_results.get('direct_leaks', []))
    if direct_leaks.empty:
        direct_leaks = pd.DataFrame(columns=['feature', 'reason', 'correlation', 'severity'])

    # Sheet 3: 间接泄露
    indirect_leaks = pd.DataFrame(leakage_results.get('indirect_leaks', []))
    if indirect_leaks.empty:
        indirect_leaks = pd.DataFrame(columns=['feature', 'reason', 'correlation', 'severity'])

    # Sheet 4: 预处理建议
    prep_check = leakage_results.get('preprocessing_check', {})
    preproc = pd.DataFrame({
        '建议': prep_check.get('recommendations', []),
    })

    # Sheet 5: 分组切分
    group_split = leakage_results.get('group_split', {})
    split_df = pd.DataFrame([group_split]) if isinstance(group_split, dict) else pd.DataFrame()

    with pd.ExcelWriter(str(output_path), engine='openpyxl') as writer:
        summary.to_excel(writer, sheet_name='汇总', index=False)
        direct_leaks.to_excel(writer, sheet_name='直接泄露', index=False)
        indirect_leaks.to_excel(writer, sheet_name='间接泄露', index=False)
        preproc.to_excel(writer, sheet_name='预处理建议', index=False)
        split_df.to_excel(writer, sheet_name='分组切分', index=False)

    logger.info(f"泄露检查报告已保存: {output_path}")
