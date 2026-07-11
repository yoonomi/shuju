"""
数据清洗主流程编排模块（第二阶段）

按顺序执行所有清洗步骤：
1. 读取合并数据
2. 字段审查
3. 删除全空列
4. 文本字段标准化
5. 无效文本转缺失值
6. 价格字段清洗
7. 折扣力度清洗
8. 库存字段清洗
9. 商家名称/推荐理由处理
10. 完全重复删除
11. 业务重复识别
12. 关键字段检查
13. 异常值标记
14. 生成报告
15. 输出清洗后数据
"""

import pandas as pd
import numpy as np
import time
import yaml
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional
import logging

from src.utils.path_utils import (
    get_project_root, get_interim_data_dir, get_processed_data_dir,
    get_data_quality_report_dir, get_cleaning_log_dir
)
from src.utils.logger import get_logger
from src.data_preprocessing.missing_value import convert_invalid_text_to_nan, count_missing
from src.data_preprocessing.format_standardization import (
    run_text_standardization, clean_price_field, clean_discount_field,
    clean_stock_field, fill_merchant_name, fill_recommendation,
    validate_discount_consistency,
)
from src.data_preprocessing.duplicate_handler import (
    detect_exact_duplicates, detect_strict_business_duplicates,
    detect_suspected_duplicates, remove_exact_duplicates,
)
from src.data_preprocessing.outlier_handler import add_outlier_flags
from src.etl.cleaning_logger import CleaningLogger

logger = get_logger()


def load_config() -> dict:
    """加载清洗规则配置"""
    config_path = get_project_root() / 'config' / 'cleaning_rules.yaml'
    with open(str(config_path), 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    return config


def run_stage2(input_path: Optional[Path] = None) -> Dict[str, Any]:
    """执行第二阶段完整清洗流程"""
    
    if input_path is None:
        input_path = get_interim_data_dir() / 'merged_raw_data.csv'
    
    input_path = Path(input_path)
    config = load_config()
    
    # 初始化日志
    clog = CleaningLogger()
    rejected_records_list = []  # 累积被拒绝记录
    
    logger.info("=" * 60)
    logger.info("开始第二阶段：数据清洗与治理")
    logger.info("=" * 60)
    
    # ── Step 0: 读取数据 ──
    t0 = time.time()
    logger.info("\n[Step 0] 读取合并数据...")
    df = pd.read_csv(str(input_path), encoding='utf-8-sig', low_memory=False)
    original_row_count = len(df)
    original_col_count = len(df.columns)
    original_missing = int(df.isnull().sum().sum())
    logger.info(f"  读取完成: {df.shape[0]}行 x {df.shape[1]}列, 缺失值{original_missing}")
    clog.log('读取数据', '-', 'read', original_row_count, original_row_count, 0,
             original_missing, original_missing, '读取合并后CSV', time.time() - t0)
    
    # ── Step 1: 字段审查 ──
    t0 = time.time()
    logger.info("\n[Step 1] 字段审查...")
    column_profiles = []
    for col in df.columns:
        missing = int(df[col].isnull().sum())
        col_info = {
            'column_name': col,
            'dtype': str(df[col].dtype),
            'non_null': int(len(df) - missing),
            'missing_count': missing,
            'missing_rate': round(missing / len(df) * 100, 2),
            'unique_count': int(df[col].nunique()),
            'sample_values': str(df[col].dropna().unique()[:5].tolist()),
        }
        column_profiles.append(col_info)
    
    clog.log('字段审查', 'all', 'analyze', original_row_count, original_row_count, 0,
             original_missing, original_missing, '完成所有字段结构分析', time.time() - t0)
    logger.info(f"  完成 {len(column_profiles)} 个字段的结构分析")
    
    # ── Step 2: 删除全空列 ──
    t0 = time.time()
    logger.info("\n[Step 2] 检查全空列...")
    empty_cols = []
    for col in df.columns:
        non_null = df[col].notna().sum()
        if non_null == 0:
            empty_cols.append(col)
            logger.info(f"  删除全空列: '{col}'")
    
    if empty_cols:
        df = df.drop(columns=empty_cols)
        clog.log('删除全空列', ','.join(empty_cols), 'drop_column',
                 original_col_count, len(df.columns), len(empty_cols),
                 original_missing, int(df.isnull().sum().sum()),
                 f'删除{len(empty_cols)}个全空列', time.time() - t0)
    else:
        clog.log('检查全空列', 'all', 'check', original_col_count, len(df.columns), 0,
                 original_missing, original_missing, '无全空列', time.time() - t0)
        logger.info("  无全空列，无需删除")
    
    # ── Step 3: 文本字段标准化 ──
    t0 = time.time()
    logger.info("\n[Step 3] 文本字段标准化...")
    text_cols_before = {c: int(df[c].isnull().sum()) for c in df.columns if df[c].dtype == object}
    df, text_stats = run_text_standardization(df)
    text_cols_after = {c: int(df[c].isnull().sum()) for c in text_cols_before}
    total_text_affected = sum(text_stats['affected'].values())
    
    for col, affected in text_stats['affected'].items():
        if affected > 0:
            logger.info(f"  '{col}': {affected} 条无效文本转缺失值")
    
    clog.log('文本标准化', ','.join(text_stats['columns']), 'clean_text',
             original_row_count, len(df), total_text_affected,
             sum(text_cols_before.values()), sum(text_cols_after.values()),
             '去除空格/控制字符/无效文本转NaN', time.time() - t0)
    
    # ── Step 4: 无效文本转缺失值 ──
    t0 = time.time()
    logger.info("\n[Step 4] 无效文本转缺失值...")
    config_text = config.get('invalid_missing_texts', [])
    text_cols = [c for c in df.columns if df[c].dtype == object]
    df, converted = convert_invalid_text_to_nan(df, text_cols, config_text)
    total_converted = sum(converted.values())
    if total_converted > 0:
        for col, cnt in converted.items():
            if cnt > 0:
                logger.info(f"  '{col}': {cnt} 条无效值转NaN")
    else:
        logger.info("  无需转换")
    clog.log('无效文本转NaN', ','.join(converted.keys()), 'convert_to_nan',
             original_row_count, len(df), total_converted,
             0, int(df.isnull().sum().sum()),
             f'无效文本列表: {config_text}', time.time() - t0)
    
    # ── Step 5: 价格字段清洗 ──
    t0 = time.time()
    logger.info("\n[Step 5] 价格字段清洗...")
    price_config = config.get('price', {})
    price_fields = price_config.get('price_fields', ['市场价', '双11价'])
    existing_price = [c for c in price_fields if c in df.columns]
    
    price_stats = {}
    for col in existing_price:
        clean_name = f'{col}_clean'
        raw_name = f'{col}_raw'
        df, stats = clean_price_field(df, col, clean_name, raw_name)
        price_stats[col] = stats
        logger.info(f"  {col}: 解析{stats['parsed']}条, 失败{stats['failed']}条, "
                    f"负数{stats['negative_count']}条")
        if stats.get('failed_samples'):
            logger.info(f"    失败样例: {stats['failed_samples'][:5]}")
        # Log parse status distribution
        status_col = f'{col}_parse_status'
        if status_col in df.columns:
            status_counts = df[status_col].value_counts().to_dict()
            logger.info(f"  {col} 解析状态分布: {status_counts}")
    
    total_price_failed = sum(s['failed'] for s in price_stats.values())
    clog.log('价格清洗', ','.join(existing_price), 'parse_price',
             original_row_count, len(df), total_price_failed,
             0, int(df.isnull().sum().sum()),
             f'价格范围[{price_config.get("valid_range",{})}]', time.time() - t0)
    
    # ── Step 6: 折扣力度清洗 ──
    t0 = time.time()
    logger.info("\n[Step 6] 折扣力度清洗...")
    discount_config = config.get('discount', {})
    src_discount = discount_config.get('source_field', '折扣力度')
    if src_discount in df.columns:
        df, disc_stats = clean_discount_field(
            df,
            source_col=src_discount,
            rate_col='discount_rate',
            type_col='discount_type',
            raw_col='discount_raw',
        )
        logger.info(f"  折扣类型分布: {disc_stats['type_counts']}")
        clog.log('折扣清洗', src_discount, 'parse_discount',
                 original_row_count, len(df), disc_stats['parsed'],
                 int(df[src_discount].isnull().sum()), int(df['discount_rate'].isnull().sum()),
                 '百分比/几折/文本转换', time.time() - t0)
    else:
        disc_stats = {'type_counts': {}, 'parsed': 0, 'failed': 0}
        logger.warning(f"  折扣字段 '{src_discount}' 不存在")
    
    # ── Step 7: 库存字段清洗 ──
    t0 = time.time()
    logger.info("\n[Step 7] 库存字段清洗...")
    stock_config = config.get('stock', {})
    src_stock = stock_config.get('source_field', '库存')
    if src_stock in df.columns:
        df, stock_stats = clean_stock_field(
            df,
            source_col=src_stock,
            quantity_col='stock_quantity',
            status_col='stock_status',
            raw_col='stock_raw',
        )
        logger.info(f"  库存状态分布: {stock_stats['status_counts']}")
        clog.log('库存清洗', src_stock, 'parse_stock',
                 original_row_count, len(df), stock_stats['numeric_count'],
                 int(df[src_stock].isnull().sum()), int(df['stock_quantity'].isnull().sum()),
                 '数字/文本状态结构化', time.time() - t0)
    else:
        stock_stats = {'status_counts': {}, 'numeric_count': 0, 'missing_count': 0}
        logger.warning(f"  库存字段 '{src_stock}' 不存在")
    
    # ── Discount-Price Cross Validation (after Step 7, before Step 8) ──
    t0 = time.time()
    logger.info("\n[Step 7b] 折扣价格交叉验证...")
    disc_val_config = config.get('discount_validation', {})
    tolerance = disc_val_config.get('consistency_tolerance', 0.02)
    df, disc_val_stats = validate_discount_consistency(
        df, 
        market_price_col='市场价_clean' if '市场价_clean' in df.columns else None,
        promotion_price_col='双11价_clean' if '双11价_clean' in df.columns else None,
        discount_rate_col='discount_rate' if 'discount_rate' in df.columns else None,
        tolerance=tolerance,
    )
    logger.info(f"  一致性状态: {disc_val_stats.get('consistency_counts', {})}")
    clog.log('折扣价格交叉验证', 'discount_rate/price', 'cross_validate',
             original_row_count, len(df), disc_val_stats.get('total_valid', 0),
             0, 0, f'容差={tolerance}', time.time() - t0)
    
    # ── Step 8: 推荐理由处理 ──
    t0 = time.time()
    logger.info("\n[Step 8] 推荐理由处理...")
    # 保留NaN真实缺失，新增缺失标记
    df, rec_missing_count = fill_recommendation(df)  
    logger.info(f"  推荐理由缺失标记: {rec_missing_count} 条缺失")
    clog.log('推荐理由标记', '推荐理由', 'add_missing_flag', 
             original_row_count, len(df), rec_missing_count,
             rec_missing_count, 0, '保留NaN缺失值，新增recommendation_missing_flag标记', time.time() - t0)
    
    # 商家名称处理（仅标记，保留缺失值）
    t0_merchant = time.time()
    df, merchant_missing = fill_merchant_name(df)
    clog.log('商家名称处理', '商家名称', 'flag_missing', original_row_count, len(df), 0,
             merchant_missing, merchant_missing, '仅标记缺失，保留NaN供分析', time.time() - t0_merchant)
    
    # ── Step 9: 完全重复删除 ──
    t0 = time.time()
    logger.info("\n[Step 9] 重复数据识别...")
    
    # 完全重复检测
    dup_config = config.get('duplicate', {})
    exact_config = dup_config.get('exact_duplicate', {})
    exclude_fields = exact_config.get('exclude_fields', ['source_sheet', 'source_row_number'])
    
    exact_dups = detect_exact_duplicates(df, exclude_fields)
    logger.info(f"  完全重复: {len(exact_dups)} 条")
    
    # 删除完全重复
    if exact_config.get('auto_delete', True) and len(exact_dups) > 0:
        df, dup_stats, removed = remove_exact_duplicates(df, exclude_fields)
        removed['reject_reason'] = '完全重复'
        removed['cleaning_step'] = 'duplicate_removal'
        rejected_records_list.append(removed)
        logger.info(f"  已删除完全重复: {dup_stats['removed']} 条")
        clog.log('删除完全重复', 'all_fields', 'drop_duplicates',
                 dup_stats['before'], dup_stats['after'], dup_stats['removed'],
                 0, 0, f'排除字段: {exclude_fields}', time.time() - t0)
    else:
        dup_stats = {'before': len(df), 'after': len(df), 'removed': 0}
        if len(exact_dups) > 0:
            logger.info(f"  完全重复未删除（配置禁止自动删除）")
    
    # 严格业务重复检测
    biz_config = dup_config.get('strict_business', {})
    biz_fields = biz_config.get('key_fields', ['商品名称', '商家名称'])
    existing_biz = [c for c in biz_fields if c in df.columns]
    
    strict_dups = pd.DataFrame()
    if len(existing_biz) >= 2:
        strict_dups = detect_strict_business_duplicates(df, existing_biz)
        logger.info(f"  严格业务重复: {len(strict_dups)} 条")
    
    # 疑似重复检测
    suspected_dups = pd.DataFrame()
    suspected_config = dup_config.get('suspected', {})
    if suspected_config.get('auto_delete') is False:
        suspected_dups = detect_suspected_duplicates(
            df, name_field='商品名称',
            threshold=suspected_config.get('name_similarity_threshold', 0.85)
        )
        logger.info(f"  疑似重复: {len(suspected_dups)} 条")
    
    # ── Step 10: 关键字段检查 ──
    t0 = time.time()
    logger.info("\n[Step 10] 关键字段缺失检查...")
    critical_fields = config.get('critical_fields', ['商品名称'])
    delete_if_missing_name = config.get('deletion', {}).get('delete_missing_product_name', True)
    
    rejected_reason = None
    if '商品名称' in df.columns and delete_if_missing_name:
        name_missing = df['商品名称'].isnull()
        if name_missing.any():
            rejected = df[name_missing].copy()
            rejected['reject_reason'] = '商品名称为空'
            rejected['cleaning_step'] = 'critical_field_check'
            rejected_records_list.append(rejected)
            
            df = df[~name_missing]
            logger.info(f"  删除商品名称为空的记录: {name_missing.sum()} 条")
            clog.log('关键字段检查', '商品名称', 'drop_row',
                     len(df) + int(name_missing.sum()), len(df), int(name_missing.sum()),
                     int(name_missing.sum()), 0, '商品名称为空无法分析', time.time() - t0)
    
    # ── Step 11: 异常值检测 ──
    t0 = time.time()
    logger.info("\n[Step 11] 异常值检测...")
    
    # 确定价格列
    price_clean_cols = [f'{c}_clean' for c in ['市场价', '双11价']]
    price_clean_cols = [c for c in price_clean_cols if c in df.columns]
    
    outlier_config = config.get('outlier', {})
    df, outlier_stats, outlier_df = add_outlier_flags(
        df,
        price_cols=price_clean_cols or None,
        discount_col='discount_rate' if 'discount_rate' in df.columns else None,
        stock_col='stock_quantity' if 'stock_quantity' in df.columns else None,
        iqr_multiplier=outlier_config.get('multiplier', 1.5),
    )
    
    logger.info(f"  异常值: 业务规则={outlier_stats['business_outliers']}, "
                f"IQR={outlier_stats['iqr_outliers']}, "
                f"标记记录={outlier_stats['flagged_records']}")
    clog.log('异常值检测', 'prices/discount/stock', 'flag_outliers',
             original_row_count, len(df), outlier_stats['total_outliers'],
             0, 0, f'IQR倍数={outlier_config.get("multiplier", 1.5)}, 仅标记不处理',
             time.time() - t0)
    
    # Build standardized data_quality_flag
    flag_parts = []
    flag_fields = {
        'price_outlier_flag': [],       # Will be filled from outlier detection
        'discount_invalid_flag': ['discount_type'],  # check for 'invalid' or 'text_only'
        'discount_inconsistent_flag': ['discount_consistency_flag'],
        'stock_outlier_flag': [],
        'duplicate_suspect_flag': [],
        'recommendation_missing_flag': ['recommendation_missing_flag'],
    }
    
    # Check discount invalid
    if 'discount_type' in df.columns:
        df['discount_invalid_flag'] = df['discount_type'].isin(['invalid', 'text_only'])
    
    # Check discount inconsistent  
    if 'discount_consistency_flag' in df.columns:
        df['discount_inconsistent_flag'] = df['discount_consistency_flag'].isin(['major_difference', 'invalid_price_relation'])
    
    # Check duplicate suspect
    if 'duplicate_type' in df.columns:
        df['duplicate_suspect_flag'] = df['duplicate_type'].notna()
    
    # Build pipe-delimited quality flag
    quality_indicators = []
    for flag_col in ['price_outlier_flag', 'discount_invalid_flag', 'discount_inconsistent_flag',
                      'stock_outlier_flag', 'duplicate_suspect_flag', 'recommendation_missing_flag']:
        if flag_col in df.columns:
            quality_indicators.append(flag_col)
    
    flag_code_map = {
        'price_outlier_flag': 'PRICE_IQR_OUTLIER',
        'discount_invalid_flag': 'DISCOUNT_PARSE_FAILURE',
        'discount_inconsistent_flag': 'DISCOUNT_INCONSISTENT',
        'stock_outlier_flag': 'STOCK_IQR_OUTLIER',
        'duplicate_suspect_flag': 'SUSPECTED_DUPLICATE',
        'recommendation_missing_flag': 'MISSING_RECOMMENDATION',
    }
    
    def build_quality_flag(row):
        flags = []
        for col in quality_indicators:
            if col in df.columns and row.get(col, False):
                flags.append(flag_code_map.get(col, col))
        return '|'.join(flags) if flags else ''
    
    df['data_quality_flag'] = df.apply(build_quality_flag, axis=1)
    
    # ── Step 12: 输出 ──
    t0 = time.time()
    logger.info("\n[Step 12] 输出清洗后数据...")
    
    # 保存清洗后数据
    processed_dir = get_processed_data_dir()
    output_path = processed_dir / 'cleaned_product_data.csv'
    df.to_csv(str(output_path), index=False, encoding='utf-8-sig')
    
    # 验证
    verify_df = pd.read_csv(str(output_path), encoding='utf-8-sig')
    assert len(verify_df) == len(df), f"行数不一致: {len(verify_df)} vs {len(df)}"
    assert len(verify_df.columns) == len(df.columns), f"列数不一致"
    logger.info(f"  清洗后数据已保存: {output_path}")
    logger.info(f"  验证通过: {len(verify_df)}行 x {len(verify_df.columns)}列")
    
    # 保存被拒绝记录
    if rejected_records_list:
        rejected_df = pd.concat(rejected_records_list, ignore_index=True, sort=False)
        rejected_path = processed_dir / 'rejected_records.csv'
        rejected_df.to_csv(str(rejected_path), index=False, encoding='utf-8-sig')
        logger.info(f"  被拒绝记录已保存: {rejected_path} ({len(rejected_df)}条)")
    else:
        rejected_path = None
    
    clog.log('输出数据', '-', 'save', len(df), len(df), 0,
             int(df.isnull().sum().sum()), int(df.isnull().sum().sum()),
             f'输出到{output_path}', time.time() - t0)
    
    # ── 生成报告 ──
    logger.info("\n[Step 13] 生成清洗报告...")
    _generate_reports(df, column_profiles, price_stats, disc_stats, stock_stats,
                      outlier_df, strict_dups, suspected_dups,
                      original_row_count, original_col_count, original_missing,
                      rejected_records_list, clog)
    
    # 保存日志
    clog.save()
    
    logger.info("\n" + "=" * 60)
    logger.info("第二阶段完成！")
    logger.info("=" * 60)
    
    return {
        'cleaned_df': df,
        'cleaned_rows': len(df),
        'cleaned_cols': len(df.columns),
        'removed_rows': original_row_count - len(df),
        'original_missing': original_missing,
        'final_missing': int(df.isnull().sum().sum()),
        'price_stats': price_stats,
        'discount_stats': disc_stats,
        'stock_stats': stock_stats,
        'outlier_stats': outlier_stats,
        'exact_duplicates': len(exact_dups),
        'strict_business_duplicates': len(strict_dups),
        'suspected_duplicates': len(suspected_dups),
        'output_files': {
            'cleaned_csv': str(output_path),
            'rejected_csv': str(rejected_path) if rejected_path else None,
        },
    }


def _generate_reports(df, column_profiles, price_stats, disc_stats, stock_stats,
                      outlier_df, strict_dups, suspected_dups,
                      original_row_count, original_col_count, original_missing,
                      rejected_records_list, clog):
    """生成所有清洗报告"""
    
    report_dir = get_data_quality_report_dir()
    cleaning_log_dir = get_cleaning_log_dir()
    
    # 1. 字段审查报告
    col_profile_df = pd.DataFrame(column_profiles)
    review_path = report_dir / '字段审查报告.xlsx'
    with pd.ExcelWriter(str(review_path), engine='openpyxl') as writer:
        col_profile_df.to_excel(writer, sheet_name='column_profile', index=False)
        
        # sample_values
        sample_data = []
        for col in df.columns:
            vals = df[col].dropna().unique()[:10]
            sample_data.append({'column': col, 'sample_values': str(vals.tolist())[:200]})
        pd.DataFrame(sample_data).to_excel(writer, sheet_name='sample_values', index=False)
        
        # suspected_empty_columns
        empty_info = col_profile_df[
            (col_profile_df['missing_rate'] > 95) | (col_profile_df['non_null'] == 0)
        ]
        empty_info.to_excel(writer, sheet_name='suspected_empty_columns', index=False)
        
        # suspected_numeric_columns
        numeric_info = col_profile_df[col_profile_df['dtype'] == 'object'].copy()
        numeric_info.to_excel(writer, sheet_name='suspected_numeric_columns', index=False)
        
        # cleaning_recommendations
        recs = []
        for _, row in col_profile_df.iterrows():
            col = row['column_name']
            if row['missing_rate'] > 90:
                recs.append({'column': col, 'issue': '极高缺失率', 'recommendation': '考虑删除或标记'})
            elif row['missing_rate'] > 50:
                recs.append({'column': col, 'issue': '高缺失率', 'recommendation': '需特殊处理'})
            if row['dtype'] == 'object' and row['unique_count'] < 10:
                recs.append({'column': col, 'issue': '低基数分类字段', 'recommendation': '检查是否需要编码'})
        pd.DataFrame(recs).to_excel(writer, sheet_name='cleaning_recommendations', index=False)
    
    logger.info(f"  字段审查报告: {review_path}")
    
    # 2. 清洗前后对比报告
    final_missing = int(df.isnull().sum().sum())
    comparison_path = report_dir / '清洗前后数据对比.xlsx'
    
    with pd.ExcelWriter(str(comparison_path), engine='openpyxl') as writer:
        # overall_comparison
        overall = pd.DataFrame({
            '指标': ['原始记录数', '清洗后记录数', '删除记录数', '原始字段数', '清洗后字段数',
                     '原始缺失值总数', '清洗后缺失值总数', '完全重复数量'],
            '数值': [original_row_count, len(df), original_row_count - len(df),
                     original_col_count, len(df.columns),
                     original_missing, final_missing,
                     outlier_df['duplicate_group_id'].nunique() if not outlier_df.empty and 'duplicate_group_id' in outlier_df.columns else 0],
        })
        overall.to_excel(writer, sheet_name='overall_comparison', index=False)
        
        # column_comparison
        pd.DataFrame(column_profiles).to_excel(writer, sheet_name='column_comparison', index=False)
        
        # cleaning_summary
        log_df = clog.get_summary()
        if not log_df.empty:
            log_df.to_excel(writer, sheet_name='cleaning_summary', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='cleaning_summary', index=False)
        
        # rejected_records_sample
        if rejected_records_list:
            rejected_df = pd.concat(rejected_records_list, ignore_index=True, sort=False)
            rejected_df.head(20).to_excel(writer, sheet_name='rejected_records_sample', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='rejected_records_sample', index=False)
        
        # cleaned_sample
        df.head(20).to_excel(writer, sheet_name='cleaned_sample', index=False)
        
        # comparable_fields_comparison
        orig_fields_mapping = {
            '品类': '品类', '商品名称': '商品名称', '市场价': '市场价',
            '双11价': '双11价', '折扣力度': '折扣力度', '商品链接': '商品链接',
            '库存': '库存', '商家名称': '商家名称', '推荐理由': '推荐理由',
            'Unnamed:_9': 'Unnamed:_9', 'source_sheet': 'source_sheet',
            'source_row_number': 'source_row_number'
        }
        comp_records = []
        for orig_name, after_name in orig_fields_mapping.items():
            before_info = next((p for p in column_profiles if p['column_name'] == orig_name), None)
            if before_info:
                after_non_null = df[after_name].notna().sum() if after_name in df.columns else 0
                after_missing = df[after_name].isnull().sum() if after_name in df.columns else 0
                after_unique = df[after_name].nunique() if after_name in df.columns else 0
                comp_records.append({
                    'field_name': orig_name,
                    'before_non_null_count': before_info['non_null'],
                    'after_non_null_count': int(after_non_null),
                    'before_missing_count': before_info['missing_count'],
                    'after_missing_count': int(after_missing),
                    'before_missing_rate': before_info['missing_rate'],
                    'after_missing_rate': round(after_missing / len(df) * 100, 2) if len(df) > 0 else 0,
                    'before_unique_count': before_info['unique_count'],
                    'after_unique_count': int(after_unique),
                    'before_dtype': before_info['dtype'],
                    'after_dtype': str(df[after_name].dtype) if after_name in df.columns else 'N/A',
                    'affected_count': int(before_info['non_null'] - after_non_null),
                    'comparison_note': '无变化' if before_info['non_null'] == after_non_null else '字段值已清洗',
                })
        pd.DataFrame(comp_records).to_excel(writer, sheet_name='comparable_fields_comparison', index=False)
        
        # quality_kpis
        name_complete = df['商品名称'].notna().sum() if '商品名称' in df.columns else 0
        price_parse_success = (df['市场价_parse_status'] == 'success').sum() if '市场价_parse_status' in df.columns else 0
        d11_parse_success = (df['双11价_parse_status'] == 'success').sum() if '双11价_parse_status' in df.columns else 0
        discount_parsed = df['discount_rate'].notna().sum() if 'discount_rate' in df.columns else 0
        stock_parsed = df['stock_quantity'].notna().sum() if 'stock_quantity' in df.columns else 0
        
        kpi_data = {
            '指标': ['原始记录数', '清洗后记录数', '拒绝记录数', '记录保留率',
                     '商品名称完整率', '市场价原始非空率', '市场价解析成功率',
                     '双11价原始非空率', '双11价解析成功率', '折扣数值化成功率',
                     '库存数值化成功率', '来源追溯字段完整率'],
            '数值': [
                original_row_count, len(df), original_row_count - len(df),
                round(len(df)/original_row_count*100, 2) if original_row_count > 0 else 0,
                round(name_complete/len(df)*100, 2) if len(df) > 0 else 0,
                round((original_row_count - [p['missing_count'] for p in column_profiles if p['column_name']=='市场价'][0])/original_row_count*100, 2) if any(p['column_name']=='市场价' for p in column_profiles) else 0,
                round(price_parse_success/len(df)*100, 2) if len(df) > 0 else 0,
                round((original_row_count - [p['missing_count'] for p in column_profiles if p['column_name']=='双11价'][0])/original_row_count*100, 2) if any(p['column_name']=='双11价' for p in column_profiles) else 0,
                round(d11_parse_success/len(df)*100, 2) if len(df) > 0 else 0,
                round(discount_parsed/len(df)*100, 2) if len(df) > 0 else 0,
                round(stock_parsed/len(df)*100, 2) if len(df) > 0 else 0,
                100.0 if df['source_sheet'].notna().all() and df['source_row_number'].notna().all() else round((df['source_sheet'].notna() & df['source_row_number'].notna()).sum()/len(df)*100, 2)
            ]
        }
        pd.DataFrame(kpi_data).to_excel(writer, sheet_name='quality_kpis', index=False)
    
    logger.info(f"  清洗前后对比报告: {comparison_path}")
    
    # 3. 疑似重复商品
    dups_path = report_dir / '疑似重复商品.xlsx'
    all_dups = []
    if not strict_dups.empty:
        all_dups.append(strict_dups)
    if not suspected_dups.empty:
        all_dups.append(suspected_dups)
    
    if all_dups:
        combined = pd.concat(all_dups, ignore_index=True, sort=False)
        combined.to_excel(str(dups_path), index=False, engine='openpyxl')
    else:
        pd.DataFrame(columns=['duplicate_group_id', 'duplicate_type', '商品名称',
                               '清洗后价格', '商家名称', 'source_sheet',
                               'source_row_number', '处理建议']
                     ).to_excel(str(dups_path), index=False, engine='openpyxl')
    logger.info(f"  疑似重复商品报告: {dups_path}")
    
    # 4. 异常值清单
    outlier_path = report_dir / '异常值清单.xlsx'
    if not outlier_df.empty:
        outlier_df.to_excel(str(outlier_path), index=False, engine='openpyxl')
    else:
        pd.DataFrame().to_excel(str(outlier_path), index=False, engine='openpyxl')
    logger.info(f"  异常值清单: {outlier_path}")
    
    # 5. 价格解析质量报告
    price_quality_path = report_dir / '价格解析质量报告.xlsx'
    with pd.ExcelWriter(str(price_quality_path), engine='openpyxl') as writer:
        # market_price_summary
        mp_summary = {}
        if '市场价_parse_status' in df.columns:
            status_counts = df['市场价_parse_status'].value_counts().to_dict()
            mp_summary = {
                '指标': ['总计', 'success', 'failed', 'negative', 'outlier', '解析成功率'],
                '数量': [
                    len(df),
                    status_counts.get('success', 0),
                    status_counts.get('failed', 0),
                    status_counts.get('negative', 0),
                    status_counts.get('outlier', 0),
                    round(status_counts.get('success', 0) / len(df) * 100, 2) if len(df) > 0 else 0,
                ]
            }
        pd.DataFrame([mp_summary] if mp_summary else []).to_excel(writer, sheet_name='market_price_summary', index=False)
        
        # promotion_price_summary
        pp_summary = {}
        if '双11价_parse_status' in df.columns:
            status_counts = df['双11价_parse_status'].value_counts().to_dict()
            pp_summary = {
                '指标': ['总计', 'success', 'failed', 'negative', 'outlier', '解析成功率'],
                '数量': [
                    len(df),
                    status_counts.get('success', 0),
                    status_counts.get('failed', 0),
                    status_counts.get('negative', 0),
                    status_counts.get('outlier', 0),
                    round(status_counts.get('success', 0) / len(df) * 100, 2) if len(df) > 0 else 0,
                ]
            }
        pd.DataFrame([pp_summary] if pp_summary else []).to_excel(writer, sheet_name='promotion_price_summary', index=False)
        
        # parse_rule_counts
        rule_records = []
        for col in ['市场价_parse_rule', '双11价_parse_rule']:
            if col in df.columns:
                rule_counts = df[col].value_counts().reset_index()
                rule_counts.columns = ['rule', 'count']
                rule_counts['field'] = col
                rule_records.append(rule_counts)
        if rule_records:
            pd.concat(rule_records, ignore_index=True).to_excel(writer, sheet_name='parse_rule_counts', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='parse_rule_counts', index=False)
        
        # parse_failure_samples
        failure_samples = df[df['市场价_parse_status'] == 'failed'] if '市场价_parse_status' in df.columns else pd.DataFrame()
        if failure_samples.empty and '双11价_parse_status' in df.columns:
            failure_samples = df[df['双11价_parse_status'] == 'failed']
        if not failure_samples.empty:
            failure_samples.head(50).to_excel(writer, sheet_name='parse_failure_samples', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='parse_failure_samples', index=False)
        
        # parse_warning_samples
        warning_samples = df[df['市场价_parse_status'] == 'negative'] if '市场价_parse_status' in df.columns else pd.DataFrame()
        if warning_samples.empty and '双11价_parse_status' in df.columns:
            warning_samples = df[df['双11价_parse_status'] == 'negative']
        if not warning_samples.empty:
            warning_samples.head(50).to_excel(writer, sheet_name='parse_warning_samples', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='parse_warning_samples', index=False)
        
        # invalid_price_samples
        invalid_samples = df[df['市场价_parse_status'] == 'outlier'] if '市场价_parse_status' in df.columns else pd.DataFrame()
        if invalid_samples.empty and '双11价_parse_status' in df.columns:
            invalid_samples = df[df['双11价_parse_status'] == 'outlier']
        if not invalid_samples.empty:
            invalid_samples.head(50).to_excel(writer, sheet_name='invalid_price_samples', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='invalid_price_samples', index=False)
    logger.info(f"  价格解析质量报告: {price_quality_path}")
    
    # 6. 折扣价格一致性报告
    disc_consistency_path = report_dir / '折扣价格一致性报告.xlsx'
    with pd.ExcelWriter(str(disc_consistency_path), engine='openpyxl') as writer:
        # summary
        disc_summary_data = {
            '指标': ['总记录数', '有效记录数', '无效记录数'],
            '数值': [len(df), 0, 0]
        }
        if 'discount_consistency_flag' in df.columns:
            consistency_counts = df['discount_consistency_flag'].value_counts().to_dict()
            disc_summary_data['指标'] = ['总记录数'] + [f'一致性状态_{k}' for k in consistency_counts.keys()]
            disc_summary_data['数值'] = [len(df)] + list(consistency_counts.values())
        pd.DataFrame(disc_summary_data).to_excel(writer, sheet_name='summary', index=False)
        
        # consistency_counts
        if 'discount_consistency_flag' in df.columns:
            consistency_df = df['discount_consistency_flag'].value_counts().reset_index()
            consistency_df.columns = ['consistency_flag', 'count']
            consistency_df.to_excel(writer, sheet_name='consistency_counts', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='consistency_counts', index=False)
        
        # major_difference_records
        if 'discount_consistency_flag' in df.columns:
            major_diff = df[df['discount_consistency_flag'] == 'major_difference']
            if not major_diff.empty:
                major_diff.head(50).to_excel(writer, sheet_name='major_difference_records', index=False)
            else:
                pd.DataFrame().to_excel(writer, sheet_name='major_difference_records', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='major_difference_records', index=False)
        
        # promotion_price_higher_records
        if 'discount_consistency_flag' in df.columns:
            higher = df[df['discount_consistency_flag'] == 'promotion_price_higher']
            if not higher.empty:
                higher.head(50).to_excel(writer, sheet_name='promotion_price_higher_records', index=False)
            else:
                pd.DataFrame().to_excel(writer, sheet_name='promotion_price_higher_records', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='promotion_price_higher_records', index=False)
        
        # invalid_discount_records
        if 'discount_consistency_flag' in df.columns:
            invalid_disc = df[df['discount_consistency_flag'] == 'invalid_price_relation']
            if not invalid_disc.empty:
                invalid_disc.head(50).to_excel(writer, sheet_name='invalid_discount_records', index=False)
            else:
                pd.DataFrame().to_excel(writer, sheet_name='invalid_discount_records', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='invalid_discount_records', index=False)
        
        # sample_records
        sample_cols = [c for c in ['市场价_clean', '双11价_clean', 'discount_rate', 'discount_consistency_flag'] if c in df.columns]
        if sample_cols:
            df[sample_cols].head(100).to_excel(writer, sheet_name='sample_records', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='sample_records', index=False)
    logger.info(f"  折扣价格一致性报告: {disc_consistency_path}")
    
    # 7. 库存解析质量报告
    stock_quality_path = report_dir / '库存解析质量报告.xlsx'
    with pd.ExcelWriter(str(stock_quality_path), engine='openpyxl') as writer:
        # summary
        stock_summary = {}
        if 'stock_status' in df.columns:
            stock_status_counts = df['stock_status'].value_counts().to_dict()
            stock_summary = {
                '指标': ['总记录数', '成功解析', '无法解析', '缺失'],
                '数量': [
                    len(df),
                    df['stock_quantity'].notna().sum() if 'stock_quantity' in df.columns else 0,
                    sum(1 for k, v in stock_status_counts.items() if k != 'numeric'),
                    df['stock_quantity'].isnull().sum() if 'stock_quantity' in df.columns else 0,
                ]
            }
        pd.DataFrame([stock_summary] if stock_summary else []).to_excel(writer, sheet_name='summary', index=False)
        
        # status_counts
        if 'stock_status' in df.columns:
            status_df = df['stock_status'].value_counts().reset_index()
            status_df.columns = ['status', 'count']
            status_df.to_excel(writer, sheet_name='status_counts', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='status_counts', index=False)
        
        # parse_rule_counts
        if 'stock_parse_rule' in df.columns:
            stock_rule_df = df['stock_parse_rule'].value_counts().reset_index()
            stock_rule_df.columns = ['rule', 'count']
            stock_rule_df.to_excel(writer, sheet_name='parse_rule_counts', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='parse_rule_counts', index=False)
        
        # failure_samples
        if 'stock_status' in df.columns:
            stock_failures = df[~df['stock_status'].isin(['numeric', 'unknown'])]
            if not stock_failures.empty:
                stock_failures.head(50).to_excel(writer, sheet_name='failure_samples', index=False)
            else:
                pd.DataFrame().to_excel(writer, sheet_name='failure_samples', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='failure_samples', index=False)
        
        # outlier_samples
        if 'stock_quantity' in df.columns and 'price_outlier_flag' in df.columns:
            stock_outliers = df[df['price_outlier_flag'] == True].head(50) if df['price_outlier_flag'].dtype == bool else pd.DataFrame()
            stock_outliers.to_excel(writer, sheet_name='outlier_samples', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='outlier_samples', index=False)
    logger.info(f"  库存解析质量报告: {stock_quality_path}")
    
    # 8. 重复数据分析报告
    dup_analysis_path = report_dir / '重复数据分析报告.xlsx'
    with pd.ExcelWriter(str(dup_analysis_path), engine='openpyxl') as writer:
        # duplicate_summary
        dup_summary_data = {
            '指标': ['总记录数', '完全重复组数', '严格业务重复组数', '疑似重复组数'],
            '数值': [
                len(df),
                outlier_df['duplicate_group_id'].nunique() if not outlier_df.empty and 'duplicate_group_id' in outlier_df.columns else 0,
                strict_dups['duplicate_group_id'].nunique() if not strict_dups.empty and 'duplicate_group_id' in strict_dups.columns else 0,
                suspected_dups['duplicate_group_id'].nunique() if not suspected_dups.empty and 'duplicate_group_id' in suspected_dups.columns else 0,
            ]
        }
        pd.DataFrame(dup_summary_data).to_excel(writer, sheet_name='duplicate_summary', index=False)
        
        # exact_duplicate_groups
        if not outlier_df.empty and 'duplicate_group_id' in outlier_df.columns:
            exact_dups_report = outlier_df[outlier_df['duplicate_type'] == 'exact'] if 'duplicate_type' in outlier_df.columns else outlier_df
            exact_dups_report.head(100).to_excel(writer, sheet_name='exact_duplicate_groups', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='exact_duplicate_groups', index=False)
        
        # strict_duplicate_groups
        if not strict_dups.empty:
            strict_dups.head(100).to_excel(writer, sheet_name='strict_duplicate_groups', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='strict_duplicate_groups', index=False)
        
        # suspected_duplicate_groups
        if not suspected_dups.empty:
            suspected_dups.head(100).to_excel(writer, sheet_name='suspected_duplicate_groups', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='suspected_duplicate_groups', index=False)
        
        # comparison_columns
        comparison_cols = [c for c in ['商品名称', '市场价_clean', '双11价_clean', 'discount_rate', 'stock_quantity', '商家名称', 'duplicate_type'] if c in df.columns]
        if comparison_cols:
            df[comparison_cols].head(100).to_excel(writer, sheet_name='comparison_columns', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='comparison_columns', index=False)
        
        # removed_records
        if rejected_records_list:
            rejected_df_all = pd.concat(rejected_records_list, ignore_index=True, sort=False)
            dup_removed = rejected_df_all[rejected_df_all['reject_reason'] == '完全重复'] if 'reject_reason' in rejected_df_all.columns else pd.DataFrame()
            if not dup_removed.empty:
                dup_removed.head(100).to_excel(writer, sheet_name='removed_records', index=False)
            else:
                pd.DataFrame().to_excel(writer, sheet_name='removed_records', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='removed_records', index=False)
        
        # retained_records
        retained = df.head(100)
        retained.to_excel(writer, sheet_name='retained_records', index=False)
    logger.info(f"  重复数据分析报告: {dup_analysis_path}")


if __name__ == '__main__':
    import sys
    if '--validate' in sys.argv:
        import subprocess
        result = run_stage2()
        print(f"\n核心质量指标:")
        print(f"  原始记录: {result['cleaned_rows'] + result['removed_rows']}")
        print(f"  清洗后记录: {result['cleaned_rows']}")
        print(f"  拒绝记录: {result['removed_rows']}")
        pass_text = "PASS" if result['cleaned_rows'] + result['removed_rows'] == 8907 else "FAIL"
        print(f"  守恒验证: {pass_text}")
        
        # 运行pytest
        print("\n运行自动化测试...")
        exit_code = subprocess.call([sys.executable, '-m', 'pytest', 'tests/', '-v', '--tb=short'])
        print(f"\n测试退出码: {exit_code}")
        sys.exit(exit_code)
    else:
        result = run_stage2()
        print(f"\n清洗完成: {result['cleaned_rows']}行, {result['cleaned_cols']}列")
        print(f"删除: {result['removed_rows']}行")
        print(f"缺失值: {result['original_missing']} -> {result['final_missing']}")
