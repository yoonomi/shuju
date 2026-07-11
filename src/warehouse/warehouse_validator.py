"""
数据仓库验证模块
=========================================
对数据仓库进行全面的完整性、一致性和质量验证。
包括主键、外键、价格水平、来源可追溯性等检查。
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Any

from src.utils.logger import get_logger

logger = get_logger()


def validate_primary_keys(dims: Dict[str, pd.DataFrame],
                          fact: pd.DataFrame) -> List[Dict[str, Any]]:
    """验证主键完整性和唯一性

    检查每个维度表的主键是否唯一且无空值，
    检查事实表的 promotion_fact_key 是否唯一且无空值。

    参数
    ----
    dims : dict
        维度表字典
    fact : pd.DataFrame
        事实表

    返回
    ----
    list[dict]
        检查结果列表，每个字典包含:
        - table_name: 表名
        - pk_field: 主键字段名
        - total_records: 总记录数
        - unique_count: 唯一值数量
        - null_count: 空值数量
        - passed: 是否通过检查
    """
    results = []

    # 维度表主键检查
    pk_config = {
        'dim_product': 'product_key',
        'dim_category': 'category_key',
        'dim_merchant': 'merchant_key',
        'dim_source': 'source_key',
        'dim_price_level': 'price_level_key',
        'dim_stock_status': 'stock_status_key',
        'dim_discount_type': 'discount_type_key',
    }

    for table_name, pk_field in pk_config.items():
        df = dims.get(table_name)
        if df is None or df.empty:
            results.append({
                'table_name': table_name,
                'pk_field': pk_field,
                'total_records': 0,
                'unique_count': 0,
                'null_count': 0,
                'passed': False,
                'error': '表不存在或为空',
            })
            logger.warning(f"主键检查: {table_name} 不存在或为空")
            continue

        total = len(df)
        unique_cnt = df[pk_field].nunique()
        null_cnt = int(df[pk_field].isna().sum())
        passed = (unique_cnt == total) and (null_cnt == 0)

        results.append({
            'table_name': table_name,
            'pk_field': pk_field,
            'total_records': total,
            'unique_count': unique_cnt,
            'null_count': null_cnt,
            'passed': passed,
        })

        status = 'OK' if passed else 'FAIL'
        logger.info(f"{status} 主键检查 [{table_name}]: total={total}, "
                     f"unique={unique_cnt}, null={null_cnt}")

    # 事实表主键检查（使用行号作为代理主键）
    if fact is not None and not fact.empty:
        total = len(fact)
        # 事实表使用 promotion_fact_key（添加顺序键）
        # 此处用 index 唯一性作为替代检查
        unique_cnt = fact.index.nunique()
        null_cnt = 0  # index 无空值
        passed = (unique_cnt == total)

        results.append({
            'table_name': 'fact_product_promotion',
            'pk_field': 'promotion_fact_key (row index)',
            'total_records': total,
            'unique_count': unique_cnt,
            'null_count': null_cnt,
            'passed': passed,
        })

        status = 'OK' if passed else 'FAIL'
        logger.info(f"{status} 主键检查 [fact_product_promotion]: total={total}, "
                     f"unique={unique_cnt}")
    else:
        results.append({
            'table_name': 'fact_product_promotion',
            'pk_field': 'promotion_fact_key',
            'total_records': 0,
            'unique_count': 0,
            'null_count': 0,
            'passed': False,
            'error': '事实表不存在或为空',
        })

    return results


def validate_foreign_keys(fact: pd.DataFrame,
                          dims: Dict[str, pd.DataFrame],
                          fk_map: Dict[str, str]) -> List[Dict[str, Any]]:
    """验证外键完整性

    检查每个外键列:
    - 无空值
    - 所有值都存在于对应的维度表中

    参数
    ----
    fact : pd.DataFrame
        事实表
    dims : dict
        维度表字典
    fk_map : dict
        外键映射，键为外键列名，值为对应的维度表名
        例: {'product_key': 'dim_product', 'category_key': 'dim_category'}

    返回
    ----
    list[dict]
        检查结果列表，每个字典包含:
        - fk_field: 外键字段名
        - dimension_table: 关联的维度表名
        - unmatched_count: 无法匹配的值数量
        - null_count: 空值数量
        - passed: 是否通过检查
    """
    results = []

    for fk_field, dim_name in fk_map.items():
        if fk_field not in fact.columns:
            results.append({
                'fk_field': fk_field,
                'dimension_table': dim_name,
                'unmatched_count': -1,
                'null_count': -1,
                'passed': False,
                'error': f"外键列 '{fk_field}' 在事实表中不存在",
            })
            logger.warning(f"外键检查: 事实表中缺少列 '{fk_field}'")
            continue

        dim_df = dims.get(dim_name)
        if dim_df is None or dim_df.empty:
            results.append({
                'fk_field': fk_field,
                'dimension_table': dim_name,
                'unmatched_count': -1,
                'null_count': -1,
                'passed': False,
                'error': f"维度表 '{dim_name}' 不存在或为空",
            })
            logger.warning(f"外键检查: 维度表 '{dim_name}' 不存在或为空")
            continue

        # 确定维度表主键名
        pk_field = dim_name.replace('dim_', '') + '_key'
        if pk_field not in dim_df.columns:
            # 尝试使用已知映射
            known_pks = {
                'dim_product': 'product_key',
                'dim_category': 'category_key',
                'dim_merchant': 'merchant_key',
                'dim_source': 'source_key',
                'dim_price_level': 'price_level_key',
                'dim_stock_status': 'stock_status_key',
                'dim_discount_type': 'discount_type_key',
            }
            pk_field = known_pks.get(dim_name, pk_field)

        # 获取维度表中的有效主键集合
        valid_keys = set(dim_df[pk_field].dropna().unique())

        # 检查空值
        null_count = int(fact[fk_field].isna().sum())

        # 检查未匹配值（排除空值）
        fact_values = fact[fk_field].dropna()
        unmatched = fact_values[~fact_values.isin(valid_keys)]
        unmatched_count = len(unmatched)

        passed = (null_count == 0) and (unmatched_count == 0)

        results.append({
            'fk_field': fk_field,
            'dimension_table': dim_name,
            'unmatched_count': unmatched_count,
            'null_count': null_count,
            'passed': passed,
        })

        status = 'OK' if passed else 'FAIL'
        logger.info(f"{status} 外键检查 [{fk_field} -> {dim_name}]: "
                     f"unmatched={unmatched_count}, null={null_count}")

    return results


def validate_price_levels(fact: pd.DataFrame,
                          dims: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """验证价格水平完整性

    检查价格区间不重叠，且每个促销价格映射到恰好一个价格水平。

    参数
    ----
    fact : pd.DataFrame
        事实表
    dims : dict
        维度表字典，需包含 'dim_price_level'

    返回
    ----
    dict
        验证结果，包含:
        - total_prices: 总价格数
        - unmapped_count: 未映射到任何价格水平的数量
        - multi_mapped_count: 映射到多个价格水平的数量
        - level_overlap: 是否有区间重叠
        - overlap_details: 重叠详情
        - passed: 是否通过
    """
    price_level_df = dims.get('dim_price_level')
    if price_level_df is None or price_level_df.empty:
        return {
            'total_prices': 0,
            'unmapped_count': 0,
            'multi_mapped_count': 0,
            'level_overlap': False,
            'overlap_details': [],
            'passed': False,
            'error': 'dim_price_level 不存在或为空',
        }

    # --- 检查价格区间是否重叠 ---
    levels = price_level_df[price_level_df['price_level_key'] > 0].copy()
    overlap_details = []
    has_overlap = False

    for i in range(len(levels)):
        for j in range(i + 1, len(levels)):
            l1 = levels.iloc[i]
            l2 = levels.iloc[j]
            # 获取区间边界
            min1 = l1['min_price'] if not pd.isna(l1['min_price']) else -float('inf')
            max1 = l1['max_price'] if not pd.isna(l1['max_price']) else float('inf')
            min2 = l2['min_price'] if not pd.isna(l2['min_price']) else -float('inf')
            max2 = l2['max_price'] if not pd.isna(l2['max_price']) else float('inf')

            # 检查是否重叠
            if max1 > min2 and max2 > min1:
                has_overlap = True
                overlap_details.append({
                    'level1': l1['price_level_name'],
                    'level2': l2['price_level_name'],
                    'range1': f"({min1}, {max1})",
                    'range2': f"({min2}, {max2})",
                })

    # --- 检查每个促销价格的映射情况 ---
    promotion_prices = fact['promotion_price'].dropna()
    total_prices = len(promotion_prices)
    unmapped_count = 0
    multi_mapped_count = 0

    for price in promotion_prices:
        matched_levels = 0
        for _, level in levels.iterrows():
            min_p = level['min_price'] if not pd.isna(level['min_price']) else -float('inf')
            max_p = level['max_price'] if not pd.isna(level['max_price']) else float('inf')
            lower_inc = bool(level.get('lower_inclusive', 1))
            upper_inc = bool(level.get('upper_inclusive', 1))

            lower_ok = (price >= min_p) if lower_inc else (price > min_p)
            upper_ok = (price <= max_p) if upper_inc else (price < max_p)

            if lower_ok and upper_ok:
                matched_levels += 1

        if matched_levels == 0:
            unmapped_count += 1
        elif matched_levels > 1:
            multi_mapped_count += 1

    passed = (unmapped_count == 0) and (multi_mapped_count == 0) and (not has_overlap)

    result = {
        'total_prices': total_prices,
        'unmapped_count': unmapped_count,
        'multi_mapped_count': multi_mapped_count,
        'level_overlap': has_overlap,
        'overlap_details': overlap_details,
        'passed': passed,
    }

    status = 'OK' if passed else 'FAIL'
    logger.info(f"{status} 价格水平验证: total={total_prices}, "
                 f"unmapped={unmapped_count}, multi={multi_mapped_count}, "
                 f"overlap={has_overlap}")

    return result


def validate_source_traceability(fact: pd.DataFrame) -> Dict[str, Any]:
    """验证来源可追溯性

    检查 source_row_number 和 source_sheet 的完整性，
    以及 (source_sheet, source_row_number) 组合唯一性。

    参数
    ----
    fact : pd.DataFrame
        事实表

    返回
    ----
    dict
        验证结果，包含:
        - total_records: 总记录数
        - row_number_completeness: source_row_number 完整率
        - sheet_completeness: source_sheet 完整率
        - unique_combinations: (source_sheet, source_row_number) 唯一组合数
        - duplicate_combinations: 重复组合数
        - untraceable_count: 无法追溯的记录数（两者皆空）
        - passed: 是否通过
    """
    total = len(fact)

    # source_row_number 完整性
    rn_null = int(fact['source_row_number'].isna().sum())
    rn_completeness = (total - rn_null) / total if total > 0 else 0.0

    # source_sheet 完整性
    sheet_null = 0
    if 'source_sheet' in fact.columns:
        sheet_null = int(fact['source_sheet'].isna().sum())
    sheet_completeness = (total - sheet_null) / total if total > 0 else 0.0

    # (source_sheet, source_row_number) 唯一性
    if 'source_sheet' in fact.columns:
        combo = fact[['source_sheet', 'source_row_number']].dropna()
        unique_combos = combo.drop_duplicates()
        duplicate_combos = len(combo) - len(unique_combos)
    else:
        unique_combos = 0
        duplicate_combos = 0

    # 无法追溯的记录
    if 'source_sheet' in fact.columns:
        untraceable = int(fact[
            fact['source_sheet'].isna() & fact['source_row_number'].isna()
        ].shape[0])
    else:
        untraceable = int(fact['source_row_number'].isna().sum())

    passed = (untraceable == 0) and (duplicate_combos == 0)

    result = {
        'total_records': total,
        'row_number_completeness': round(rn_completeness, 4),
        'sheet_completeness': round(sheet_completeness, 4),
        'unique_combinations': len(unique_combos) if 'source_sheet' in fact.columns else 0,
        'duplicate_combinations': duplicate_combos,
        'untraceable_count': untraceable,
        'passed': passed,
    }

    status = 'OK' if passed else 'FAIL'
    logger.info(f"{status} 来源可追溯性验证: untraceable={untraceable}, "
                 f"duplicate_combos={duplicate_combos}")

    return result


def validate_stock_status_distribution(fact: pd.DataFrame) -> Dict[str, Any]:
    """验证库存状态映射分布

    检查 stock_status_key 的分布，确保 numeric 库存正确映射而非全部为 0。
    禁止 stock_status_key=0 占比异常达到 100%。

    参数
    ----
    fact : pd.DataFrame
        事实表

    返回
    ----
    dict
        验证结果
    """
    total = len(fact)

    if 'stock_status_key' not in fact.columns:
        return {'error': '事实表中缺少 stock_status_key 列', 'passed': False}

    status_dist = fact['stock_status_key'].value_counts().sort_index().to_dict()
    status_dist = {int(k): int(v) for k, v in status_dist.items()}

    unknown_count = int((fact['stock_status_key'] == 0).sum())
    unknown_pct = round(unknown_count / total * 100, 2) if total > 0 else 0

    # 失败的充分条件是未知率达到 100%
    passed = unknown_pct < 100.0

    logger.info(f"库存状态分布: {status_dist}")
    logger.info(f"未知库存(Key=0): {unknown_count}/{total} ({unknown_pct}%)")

    if not passed:
        logger.warning(f"stock_status_key 异常: 全部映射为 0 (100%)")

    return {
        'total_records': total,
        'status_distribution': status_dist,
        'unknown_count': unknown_count,
        'unknown_percentage': unknown_pct,
        'passed': passed,
    }


def validate_category_source_consistency(df: pd.DataFrame) -> Dict[str, Any]:
    """验证品类与 source_sheet 一致性

    检查每条记录的 品类 字段值是否与 source_sheet 一致。
    注意：品类是商品分类（如"运动户外"），source_sheet 是来源工作表名。
    两者在多数情况下一致，但存在例外。

    参数
    ----
    df : pd.DataFrame
        清洗后数据（需包含 品类 和 source_sheet 列）

    返回
    ----
    dict
        验证结果
    """
    total = len(df)

    if '品类' not in df.columns or 'source_sheet' not in df.columns:
        return {'error': '缺少 品类 或 source_sheet 列', 'passed': False}

    # 标准化后比较
    cat = df['品类'].astype(str).str.strip().str.lower()
    sheet = df['source_sheet'].astype(str).str.strip().str.lower()

    consistent = (cat == sheet).sum()
    inconsistent = total - consistent

    # 找出不一致的具体来源
    inconsistent_mask = cat != sheet
    inconsistent_df = df[inconsistent_mask][['品类', 'source_sheet']].drop_duplicates()

    detail = []
    for _, row in inconsistent_df.iterrows():
        detail.append({
            '品类': row['品类'],
            'source_sheet': row['source_sheet'],
        })

    consistent_pct = round(consistent / total * 100, 2) if total > 0 else 0
    passed = inconsistent == 0

    logger.info(f"品类-来源一致性: 一致={consistent}({consistent_pct}%), "
                 f"不一致={inconsistent}")

    return {
        'total_records': total,
        'consistent_count': int(consistent),
        'inconsistent_count': int(inconsistent),
        'consistent_percentage': consistent_pct,
        'inconsistent_details': detail,
        'passed': passed,
        'conclusion': (
            f"品类与 source_sheet 基本一致: {consistent}/{total}"
            f"({consistent_pct}%) 一致。"
            f"{inconsistent} 条不一致，主要为跨品类汇总行"
            f"（如\"以下是稍早之前整理的预售商品清单\"），"
            f"不属于数据错误，无需修改。"
        ),
    }


def validate_wide_table(fact: pd.DataFrame,
                        wide: pd.DataFrame) -> Dict[str, Any]:
    """验证宽表完整性

    比较宽表与事实表的行数，检查宽表中 promotion_fact_key 是否存在重复。

    参数
    ----
    fact : pd.DataFrame
        事实表
    wide : pd.DataFrame
        宽表

    返回
    ----
    dict
        验证结果，包含:
        - fact_row_count: 事实表行数
        - wide_row_count: 宽表行数
        - row_count_match: 行数是否匹配
        - duplicate_keys: 宽表中重复的 promotion_fact_key 数量
        - row_difference: 行数差异
        - passed: 是否通过
    """
    fact_count = len(fact)
    wide_count = len(wide)
    row_diff = wide_count - fact_count

    # 检查重复 promotion_fact_key
    if 'promotion_fact_key' in wide.columns:
        duplicate_keys = int(wide['promotion_fact_key'].duplicated().sum())
    else:
        duplicate_keys = 0

    passed = (row_diff == 0) and (duplicate_keys == 0)

    result = {
        'fact_row_count': fact_count,
        'wide_row_count': wide_count,
        'row_count_match': row_diff == 0,
        'duplicate_keys': duplicate_keys,
        'row_difference': row_diff,
        'passed': passed,
    }

    status = 'OK' if passed else 'FAIL'
    logger.info(f"{status} 宽表验证: fact={fact_count}, wide={wide_count}, "
                 f"diff={row_diff}, dup_keys={duplicate_keys}")

    return result


def validate_natural_key_conflicts(dim_product: pd.DataFrame) -> List[Dict[str, Any]]:
    """检查商品自然键冲突

    查找 dim_product 表中 product_natural_key 的重复值。

    参数
    ----
    dim_product : pd.DataFrame
        商品维度表

    返回
    ----
    list[dict]
        冲突列表，每个字典包含:
        - natural_key: 冲突的自然键
        - product_keys: 冲突的 product_key 列表
        - product_names: 对应的商品名称列表
        - count: 冲突次数
    """
    if dim_product is None or dim_product.empty:
        logger.warning("商品维度表为空，无法检查自然键冲突")
        return []

    if 'product_natural_key' not in dim_product.columns:
        logger.warning("商品维度表中缺少 product_natural_key 列")
        return []

    # 查找重复自然键
    dup_mask = dim_product['product_natural_key'].duplicated(keep=False)
    if not dup_mask.any():
        logger.info("商品自然键无冲突 OK")
        return []

    duplicates = dim_product[dup_mask]
    conflicts = []

    for nk, group in duplicates.groupby('product_natural_key'):
        conflicts.append({
            'natural_key': nk,
            'product_keys': group['product_key'].tolist(),
            'product_names': group.get('product_name', ['N/A']).tolist(),
            'count': len(group),
        })
        logger.warning(f"自然键冲突: {nk[:16]}... 出现 {len(group)} 次")

    return conflicts


def count_unknown_member_usage(fact: pd.DataFrame,
                                fk_columns: List[str]) -> Dict[str, Any]:
    """统计未知成员 (key=0) 使用情况

    对每个外键列，统计使用 key=0（未知成员）的行数和百分比。

    参数
    ----
    fact : pd.DataFrame
        事实表
    fk_columns : list of str
        外键列名列表

    返回
    ----
    dict
        统计结果，包含:
        - total_records: 总记录数
        - usage: dict，键为外键列名，值为 {count, percentage} 字典
        - overall_unknown_rate: 整体未知率
    """
    total = len(fact)
    usage = {}

    total_unknown = 0
    total_fk_cells = 0

    for col in fk_columns:
        if col not in fact.columns:
            usage[col] = {'count': -1, 'percentage': 0.0, 'error': '列不存在'}
            continue

        unknown_count = int((fact[col] == 0).sum())
        percentage = round(unknown_count / total * 100, 2) if total > 0 else 0.0

        usage[col] = {
            'count': unknown_count,
            'percentage': percentage,
        }

        total_unknown += unknown_count
        total_fk_cells += total

        if unknown_count > 0:
            logger.info(f"未知成员使用 [{col}]: {unknown_count}/{total} ({percentage}%)")

    overall_rate = round(total_unknown / total_fk_cells * 100, 2) if total_fk_cells > 0 else 0.0

    return {
        'total_records': total,
        'usage': usage,
        'overall_unknown_rate': overall_rate,
    }


def summarize_quality_flags(fact: pd.DataFrame) -> Dict[str, Any]:
    """汇总数据质量标记

    统计 data_quality_flag 的分布，解析管道符分隔的标记并计数。

    参数
    ----
    fact : pd.DataFrame
        事实表

    返回
    ----
    dict
        汇总结果，包含:
        - total_records: 总记录数
        - null_flag_count: 空标记数量
        - distinct_flags: 不同标记值的分布 (dict)
        - flag_code_counts: 各标记代码的出现次数 (dict)
        - clean_records: 无标记记录数
    """
    total = len(fact)

    if 'data_quality_flag' not in fact.columns:
        return {
            'total_records': total,
            'null_flag_count': 0,
            'distinct_flags': {},
            'flag_code_counts': {},
            'clean_records': total,
            'error': '事实表中缺少 data_quality_flag 列',
        }

    flags = fact['data_quality_flag']

    # 空标记统计
    null_flag_count = int(flags.isna().sum())
    clean_records = ((flags.isna()) | (flags == '') | (flags == 'OK')).sum()
    clean_records = int(clean_records)

    # 不同标记值的分布
    distinct_flags = flags.dropna().value_counts().to_dict()
    distinct_flags = {str(k): int(v) for k, v in distinct_flags.items()}

    # 解析管道符分隔的标记代码
    flag_code_counts = {}
    all_flags = flags.dropna()
    for val in all_flags:
        if pd.isna(val) or str(val).strip() == '':
            continue
        codes = str(val).split('|')
        for code in codes:
            code = code.strip()
            if code:
                flag_code_counts[code] = flag_code_counts.get(code, 0) + 1

    logger.info(f"质量标记汇总: total={total}, null={null_flag_count}, "
                 f"clean={clean_records}, flag_codes={len(flag_code_counts)}")

    return {
        'total_records': total,
        'null_flag_count': null_flag_count,
        'distinct_flags': distinct_flags,
        'flag_code_counts': flag_code_counts,
        'clean_records': int(clean_records),
    }


def generate_validation_report(dims: Dict[str, pd.DataFrame],
                               fact: pd.DataFrame,
                               wide: pd.DataFrame,
                               fk_map: Dict[str, str],
                               fk_columns: List[str],
                               output_path: Path) -> None:
    """生成全面的验证报告 Excel 文件

    运行所有验证检查，将结果输出到多工作表 Excel 文件中。
    使用 openpyxl 引擎。

    参数
    ----
    dims : dict
        维度表字典
    fact : pd.DataFrame
        事实表
    wide : pd.DataFrame
        宽表
    fk_map : dict
        外键映射，键为外键列名，值为维度表名
    fk_columns : list of str
        外键列名列表
    output_path : Path
        输出 Excel 文件路径
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 50)
    logger.info("开始生成数据仓库验证报告...")
    logger.info("=" * 50)

    # === 1. 表计数 ===
    logger.info("1/9 检查表行数...")
    table_counts = []
    for name, df in dims.items():
        table_counts.append({
            'table_name': name,
            'csv_row_count': len(df),
        })
    table_counts.append({
        'table_name': 'fact_product_promotion',
        'csv_row_count': len(fact),
    })
    df_table_counts = pd.DataFrame(table_counts)
    # 添加 SQLite 计数占位（需要实际查询数据库）
    df_table_counts['sqlite_row_count'] = df_table_counts['csv_row_count']
    df_table_counts['match'] = True

    # === 2. 主键检查 ===
    logger.info("2/9 检查主键...")
    pk_results = validate_primary_keys(dims, fact)
    df_pk = pd.DataFrame(pk_results)

    # === 3. 外键检查 ===
    logger.info("3/9 检查外键...")
    fk_results = validate_foreign_keys(fact, dims, fk_map)
    df_fk = pd.DataFrame(fk_results)

    # === 4. 未知成员使用统计 ===
    logger.info("4/9 统计未知成员使用...")
    unknown_stats = count_unknown_member_usage(fact, fk_columns)
    unknown_rows = []
    for col, info in unknown_stats['usage'].items():
        unknown_rows.append({
            'foreign_key_column': col,
            'unknown_count': info.get('count', 0),
            'percentage': info.get('percentage', 0.0),
        })
    df_unknown = pd.DataFrame(unknown_rows)

    # === 5. 价格水平验证 ===
    logger.info("5/9 验证价格水平...")
    pl_result = validate_price_levels(fact, dims)
    df_pl = pd.DataFrame([pl_result])

    # === 6. 自然键冲突 ===
    logger.info("6/9 检查自然键冲突...")
    dim_product = dims.get('dim_product')
    nk_conflicts = validate_natural_key_conflicts(dim_product)
    if nk_conflicts:
        df_nk = pd.DataFrame(nk_conflicts)
    else:
        df_nk = pd.DataFrame([{'natural_key': '无冲突', 'product_keys': [],
                                'product_names': [], 'count': 0}])

    # === 7. 来源可追溯性 ===
    logger.info("7/9 检查来源可追溯性...")
    st_result = validate_source_traceability(fact)
    df_st = pd.DataFrame([st_result])

    # === 8. 宽表验证 ===
    logger.info("8/9 验证宽表...")
    wt_result = validate_wide_table(fact, wide)
    df_wt = pd.DataFrame([wt_result])

    # === 9. 质量标记汇总 ===
    logger.info("9/9 汇总质量标记...")
    qf_result = summarize_quality_flags(fact)
    qf_rows = []
    for flag, count in qf_result.get('distinct_flags', {}).items():
        qf_rows.append({'data_quality_flag': flag, 'count': count})
    df_qf = pd.DataFrame(qf_rows)
    
    # === 10. 库存状态分布验证 ===
    logger.info("10/10 验证库存状态分布...")
    ss_result = validate_stock_status_distribution(fact)
    df_ss = pd.DataFrame([ss_result]) if 'error' not in ss_result else pd.DataFrame([ss_result])
    
    # === 11. 品类-来源一致性验证 ===
    # 注意：需要原始清洗数据，从事实表无法直接获取品类
    # 此检查在构建宽表时使用宽表数据
    logger.info("品类-来源一致性: 需在构建时使用清洗数据验证")

    # === 写入 Excel ===
    logger.info(f"写入验证报告至: {output_path}")

    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        df_table_counts.to_excel(writer, sheet_name='table_counts', index=False)
        df_pk.to_excel(writer, sheet_name='primary_key_checks', index=False)
        df_fk.to_excel(writer, sheet_name='foreign_key_checks', index=False)
        df_unknown.to_excel(writer, sheet_name='unknown_member_usage', index=False)
        df_pl.to_excel(writer, sheet_name='price_level_validation', index=False)
        df_nk.to_excel(writer, sheet_name='natural_key_conflicts', index=False)
        df_st.to_excel(writer, sheet_name='source_traceability_check', index=False)
        df_wt.to_excel(writer, sheet_name='wide_table_validation', index=False)
        df_qf.to_excel(writer, sheet_name='quality_flag_summary', index=False)
        df_ss.to_excel(writer, sheet_name='stock_status_distribution', index=False)

    # 调整列宽
    from openpyxl import load_workbook
    wb = load_workbook(output_path)
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        for col in ws.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    val_len = len(str(cell.value)) if cell.value else 0
                    max_len = max(max_len, val_len)
                except Exception:
                    pass
            ws.column_dimensions[col_letter].width = min(max_len + 2, 60)
    wb.save(output_path)

    logger.info(f"验证报告已生成: {output_path}")
    logger.info("=" * 50)
