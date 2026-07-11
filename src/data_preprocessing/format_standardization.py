"""
格式标准化模块（第二阶段）
- 文本字段清洗（去除空格、控制字符、无效文本）
- 价格字段清洗（¥￥符号、逗号、"元"、异常值处理）
- 折扣力度字段清洗（百分比、几折、文本描述）
- 库存字段结构化处理（数字、文本状态）
- 折扣-价格交叉验证（一致性检查）

所有清洗均保留原始字段，新增标准化字段。
"""

import pandas as pd
import numpy as np
import re
from typing import List, Dict, Tuple, Optional, Any
from pathlib import Path


# ═══════════════════════════════════════════════
# 一、文本字段清洗
# ═══════════════════════════════════════════════


def clean_text_field(series: pd.Series) -> pd.Series:
    """
    清洗单个文本字段。
    
    规则：
    1. 去除首尾空格
    2. 去除换行符、制表符和不可见字符
    3. 将连续多个空格合并为一个空格
    4. 空字符串转为 NaN
    
    Args:
        series: 输入文本列
        
    Returns:
        pd.Series: 清洗后的文本列
    """
    result = series.copy()
    
    # 仅处理非空值
    mask = result.notna()
    
    # 转为字符串
    result = result.astype(object)
    
    # 1. 去除首尾空格
    result[mask] = result[mask].astype(str).str.strip()
    
    # 2. 去除控制字符
    result[mask] = result[mask].str.replace(r'[\n\r\t\v\f\x00-\x1f\x7f]', '', regex=True)
    
    # 3. 合并连续空格
    result[mask] = result[mask].str.replace(r' +', ' ', regex=True)
    
    # 4. 空字符串转 NaN
    result[mask] = result[mask].replace(r'^\s*$', np.nan, regex=True)
    
    return result


def clean_text_columns(
    df: pd.DataFrame,
    columns: List[str]
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """
    批量清洗文本字段。
    
    Args:
        df: 输入 DataFrame
        columns: 需要清洗的文本列名列表
        
    Returns:
        tuple: (清洗后DataFrame, 各字段影响记录数)
    """
    df = df.copy()
    affected = {}
    
    for col in columns:
        if col not in df.columns:
            continue
        before_missing = df[col].isnull().sum()
        df[col] = clean_text_field(df[col])
        after_missing = df[col].isnull().sum()
        affected[col] = int(before_missing - after_missing)
    
    return df, affected


# ═══════════════════════════════════════════════
# 二、价格字段清洗
# ═══════════════════════════════════════════════


def parse_price_value(val) -> Tuple[Optional[float], str, str]:
    """
    解析单个价格值，返回(清洗值, 解析状态, 解析规则)。

    支持格式：
    - 纯数字: 99, 99.00
    - 带货币符号: ￥99, ¥99, $99, €99
    - 带千位分隔: 1,299
    - 带单位: 99元
    - 前导噪声: ??99, ?99
    - 起价: 99起
    - 范围: 99-199
    - 定金: 定金99
    - 促销: 满99减50

    Args:
        val: 输入的价格值

    Returns:
        tuple: (float或NaN, 解析状态, 解析规则)
    """
    if pd.isna(val):
        return np.nan, 'missing', 'missing'

    text = str(val).strip()

    # 1) 直接数字解析
    try:
        return float(text), 'success', 'plain_numeric'
    except (ValueError, TypeError):
        pass

    # 2) 去除货币符号尝试
    text_no_currency = re.sub(r'[￥¥$€]', '', text).strip()
    if text_no_currency != text:
        try:
            return float(text_no_currency), 'success', 'currency_symbol_removed'
        except (ValueError, TypeError):
            pass
    else:
        text_no_currency = text

    # 3) 去除逗号
    text_no_comma = text_no_currency.replace(',', '')
    if text_no_comma != text_no_currency:
        try:
            return float(text_no_comma), 'success', 'comma_removed'
        except (ValueError, TypeError):
            pass
    else:
        text_no_comma = text_no_currency

    # 4) 去除尾部"元"
    text_no_unit = text_no_comma.replace('元', '').strip()
    if text_no_unit != text_no_comma:
        try:
            return float(text_no_unit), 'success', 'unit_removed'
        except (ValueError, TypeError):
            pass
    else:
        text_no_unit = text_no_comma

    # 5) "??99"或"?99"前导噪声模式
    noise_match = re.search(r'\?\?*(\d+\.?\d*)', text_no_unit)
    if noise_match:
        return float(noise_match.group(1)), 'warning', 'leading_noise_removed'

    # 6) "XX起"起价模式
    qi_match = re.search(r'(\d+\.?\d*)\s*起', text_no_unit)
    if qi_match:
        return float(qi_match.group(1)), 'warning', 'starting_price'

    # 7) "XX-YY"范围模式
    range_match = re.search(r'(\d+\.?\d*)\s*[-~]\s*(\d+\.?\d*)', text_no_unit)
    if range_match:
        return np.nan, 'warning', 'range_price'

    # 8) "定金XX"模式
    deposit_match = re.search(r'定金\s*(\d+\.?\d*)', text_no_unit)
    if deposit_match:
        return np.nan, 'warning', 'deposit_price'

    # 9) "满XX减YY"促销模式
    promo_match = re.search(r'满\s*(\d+\.?\d*)\s*减', text_no_unit)
    if promo_match:
        return np.nan, 'warning', 'promotion_expression'

    # 10) 纯文本（仅含中文和空白）
    if re.match(r'^[\u4e00-\u9fff\s]+$', text_no_unit):
        return np.nan, 'failure', 'unparseable'

    # 11) 最后尝试提取第一个数字
    num_match = re.search(r'(\d+\.?\d*)', text_no_unit)
    if num_match:
        return float(num_match.group(1)), 'warning', 'leading_noise_removed'

    return np.nan, 'failure', 'unparseable'


def clean_price_field(
    df: pd.DataFrame,
    source_col: str,
    clean_col: str,
    raw_col: str,
    max_valid_price: float = 1000000.0,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    清洗价格字段：保留原始值，新增清洗后数值字段及解析状态/规则列。

    对每个价格值进行多级解析，记录解析状态与规则，
    并应用业务规则检查（负数、零值、超上限）。

    Args:
        df: 输入 DataFrame
        source_col: 源字段名
        clean_col: 清洗后字段名
        raw_col: 原始值保留字段名
        max_valid_price: 有效价格上限，超过此值仅标记不处理

    Returns:
        tuple: (清洗后DataFrame, 统计信息)
    """
    df = df.copy()

    # 保留原始值
    df[raw_col] = df[source_col].copy()

    # 解析价格：返回 (value, status, rule)
    results = df[source_col].apply(parse_price_value)
    df[clean_col] = results.apply(lambda x: x[0])
    parse_status_col = f'{source_col}_parse_status'
    parse_rule_col = f'{source_col}_parse_rule'
    df[parse_status_col] = results.apply(lambda x: x[1])
    df[parse_rule_col] = results.apply(lambda x: x[2])

    # 业务规则检查
    neg_mask = df[clean_col].notna() & (df[clean_col] < 0)
    df.loc[neg_mask, clean_col] = np.nan
    df.loc[neg_mask, parse_status_col] = 'invalid'
    df.loc[neg_mask, parse_rule_col] = 'negative_price'

    zero_mask = df[clean_col].notna() & (df[clean_col] == 0)
    df.loc[zero_mask, clean_col] = np.nan
    df.loc[zero_mask, parse_status_col] = 'invalid'
    df.loc[zero_mask, parse_rule_col] = 'zero_price'

    # 超上限仅标记（不修改值）
    over_max_mask = df[clean_col].notna() & (df[clean_col] > max_valid_price)
    df.loc[over_max_mask, parse_status_col] = df.loc[over_max_mask, parse_status_col].apply(
        lambda s: f'{s}_over_max' if pd.notna(s) else 'over_max'
    )

    # 统计
    total = len(df)
    original_missing = int(df[source_col].isna().sum())
    parsed_success = int((df[parse_status_col] == 'success').sum())
    parsed_failure = int((df[parse_status_col] == 'failure').sum())
    parse_warning = int((df[parse_status_col] == 'warning').sum())
    invalid_business = int((df[parse_status_col] == 'invalid').sum())
    parsed = df[clean_col].notna().sum()
    failed = df[source_col].notna().sum() - parsed
    neg_count = int(neg_mask.sum())
    zero_count = int(zero_mask.sum())

    stats = {
        'total': total,
        'parsed': int(parsed),
        'failed': int(max(0, failed)),
        'negative_count': neg_count,
        'zero_count': zero_count,
        'original_missing': original_missing,
        'parsed_success': parsed_success,
        'parsed_failure': parsed_failure,
        'parse_warning': parse_warning,
        'invalid_business': invalid_business,
        'min': float(df[clean_col].min()) if parsed > 0 else None,
        'max': float(df[clean_col].max()) if parsed > 0 else None,
        'median': float(df[clean_col].median()) if parsed > 0 else None,
        'mean': float(df[clean_col].mean()) if parsed > 0 else None,
    }

    # 失败样例
    if failed > 0:
        failed_mask = df[source_col].notna() & df[clean_col].isna()
        stats['failed_samples'] = df.loc[failed_mask, source_col].unique().tolist()[:20]
    else:
        stats['failed_samples'] = []

    return df, stats


# ═══════════════════════════════════════════════
# 三、折扣力度字段清洗
# ═══════════════════════════════════════════════


def parse_discount_value(val) -> Tuple[Optional[float], str]:
    """
    解析折扣力度值。
    
    Args:
        val: 输入值
        
    Returns:
        tuple: (标准化折扣率 0-1, 折扣类型标记)
        
    折扣类型:
    - percentage: 百分比，如 25.6%
    - chinese_discount: 几折，如 8折
    - decimal: 已为小数，如 0.256
    - no_discount: 无折扣
    - text_only: 纯文本无法解析
    - missing: 缺失
    - invalid: 无效格式
    """
    if pd.isna(val):
        return np.nan, 'missing'
    
    text = str(val).strip()
    
    # 空字符串
    if not text:
        return np.nan, 'missing'
    
    # "无折扣"
    if text in ('无折扣', '无优惠', '不打折'):
        return 1.0, 'no_discount'
    
    # 百分比: "25.6%", "50%"
    pct_match = re.match(r'^(\d+\.?\d*)\s*%$', text)
    if pct_match:
        rate = float(pct_match.group(1)) / 100.0
        return min(rate, 1.0), 'percentage'
    
    # 几折: "8折", "8.5折"
    zhe_match = re.match(r'^(\d+\.?\d*)\s*折$', text)
    if zhe_match:
        rate = float(zhe_match.group(1)) / 10.0
        return rate, 'chinese_discount'
    
    # 已经是纯数字
    try:
        rate = float(text)
        if 0 <= rate <= 1:
            return rate, 'decimal'
        elif 1 < rate <= 100:
            # 可能是百分比数值但没带%符号
            return rate / 100.0, 'percentage'
        else:
            return np.nan, 'invalid'
    except (ValueError, TypeError):
        pass
    
    # 包含%但格式不规范
    if '%' in text:
        nums = re.findall(r'\d+\.?\d*', text)
        if nums:
            rate = float(nums[0]) / 100.0
            return min(rate, 1.0), 'percentage'
    
    # 纯文本无法解析
    return np.nan, 'text_only'


def clean_discount_field(
    df: pd.DataFrame,
    source_col: str = '折扣力度',
    rate_col: str = 'discount_rate',
    type_col: str = 'discount_type',
    raw_col: str = 'discount_raw',
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    清洗折扣力度字段。
    
    Args:
        df: 输入 DataFrame
        source_col: 源字段名
        rate_col: 标准化折扣率字段名
        type_col: 折扣类型字段名
        raw_col: 原始值保留字段名
        
    Returns:
        tuple: (清洗后DataFrame, 类型统计)
    """
    df = df.copy()
    
    # 保留原始值
    df[raw_col] = df[source_col].copy()
    
    # 解析每个值
    results = df[source_col].apply(parse_discount_value)
    df[rate_col] = results.apply(lambda x: x[0])
    df[type_col] = results.apply(lambda x: x[1])
    
    # 类型统计
    type_counts = df[type_col].value_counts().to_dict()
    type_counts = {str(k): int(v) for k, v in type_counts.items()}
    
    stats = {
        'total': len(df),
        'type_counts': type_counts,
        'parsed': int(df[rate_col].notna().sum()),
        'failed': int(df[rate_col].isna().sum() - df[source_col].isna().sum()),
    }
    
    return df, stats


# ═══════════════════════════════════════════════
# 四、库存字段结构化处理
# ═══════════════════════════════════════════════


def parse_stock_value(val) -> Tuple[Optional[float], str, str]:
    """
    解析库存值，返回(数值库存或NaN, 库存状态, 解析规则)。

    支持格式：
    - 纯数字: 99
    - 带单位: 99件, 库存99, 仅剩99件
    - 文本状态: 有货, 无货, 库存紧张
    - 特殊标记: -

    Args:
        val: 输入值

    Returns:
        tuple: (数值库存或NaN, 库存状态标记, 解析规则)

    库存状态:
    - original_missing: 原始缺失
    - numeric: 纯数字解析成功
    - numeric_with_unit: 带单位数字解析成功
    - in_stock: 有货/有库存
    - out_of_stock: 无货/无库存
    - low_stock: 库存紧张/紧张/少量
    - text_status: 其他文本状态
    - parse_failure: 纯文本无法解析
    - invalid_negative: 负数
    - unknown: "-"或未知
    """
    if pd.isna(val):
        return np.nan, 'original_missing', 'missing'

    text = str(val).strip()

    if not text:
        return np.nan, 'original_missing', 'missing'

    # 文本状态
    if text in ('有货', '有库存'):
        return np.nan, 'in_stock', 'in_stock_text'
    if text in ('无货', '无库存'):
        return np.nan, 'out_of_stock', 'out_of_stock_text'
    if text in ('库存紧张', '紧张', '少量'):
        return np.nan, 'low_stock', 'low_stock_text'
    if text == '-':
        return np.nan, 'unknown', 'dash_marker'

    # 先尝试纯数字解析（必须在文本模式之前，避免"余?量?"误匹配纯数字）
    try:
        qty = float(text)
        if qty >= 0:
            return qty, 'numeric', 'plain_numeric'
        else:
            return np.nan, 'invalid_negative', 'negative_value'
    except (ValueError, TypeError):
        pass

    # 带单位的数字模式: "XX件", "库存XX", "仅剩XX件"
    unit_match = re.search(r'(?:库存|仅剩|余?量?|共)(\d+\.?\d*)\s*件?', text)
    if unit_match:
        try:
            qty = float(unit_match.group(1))
            if qty >= 0:
                return qty, 'numeric_with_unit', 'unit_removed'
        except (ValueError, TypeError):
            pass

    # 如果文本只含中文，视为parse_failure
    if re.match(r'^[\u4e00-\u9fff]+$', text):
        return np.nan, 'parse_failure', 'pure_text'

    return np.nan, 'parse_failure', 'unparseable'


def clean_stock_field(
    df: pd.DataFrame,
    source_col: str = '库存',
    quantity_col: str = 'stock_quantity',
    status_col: str = 'stock_status',
    raw_col: str = 'stock_raw',
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    清洗库存字段：保留原始值，新增数值库存、库存状态、解析规则和解析状态列。

    Args:
        df: 输入 DataFrame
        source_col: 源字段名
        quantity_col: 数值库存字段名
        status_col: 库存状态字段名
        raw_col: 原始值保留字段名

    Returns:
        tuple: (清洗后DataFrame, 统计信息)
    """
    df = df.copy()

    # 保留原始值
    df[raw_col] = df[source_col].copy()

    # 解析
    results = df[source_col].apply(parse_stock_value)
    df[quantity_col] = results.apply(lambda x: x[0])
    df[status_col] = results.apply(lambda x: x[1])
    # 新增解析规则列
    parse_rule_col = f'{source_col}_parse_status'
    df[parse_rule_col] = results.apply(lambda x: x[2])

    # 类型统计
    status_counts = df[status_col].value_counts().to_dict()
    status_counts = {str(k): int(v) for k, v in status_counts.items()}

    stats = {
        'total': len(df),
        'status_counts': status_counts,
        'numeric_count': int(df[quantity_col].notna().sum()),
        'missing_count': int(df[source_col].isna().sum()),
    }

    return df, stats


# ═══════════════════════════════════════════════
# 五、商家名称填充
# ═══════════════════════════════════════════════


def fill_merchant_name(
    df: pd.DataFrame,
    col: str = '商家名称',
    fill_value: str = '未知商家'
) -> Tuple[pd.DataFrame, int]:
    """
    处理商家名称缺失。
    
    Args:
        df: 输入 DataFrame
        col: 商家名称字段
        fill_value: 填充值
        
    Returns:
        tuple: (清洗后DataFrame, 填充数量)
    """
    df = df.copy()
    missing = df[col].isnull().sum()
    # 此处标记但不填充——保留缺失值供分析，展示层再处理
    # 但如果需要填充，取消注释下一行
    # df[col] = df[col].fillna(fill_value)
    return df, int(missing)


# ═══════════════════════════════════════════════
# 六、推荐理由处理
# ═══════════════════════════════════════════════


def fill_recommendation(
    df: pd.DataFrame,
    col: str = '推荐理由',
    fill_value: str = ''
) -> Tuple[pd.DataFrame, int]:
    """
    处理推荐理由缺失。
    保留原始NaN值，新增 recommendation_missing_flag 布尔列标记缺失。

    Args:
        df: 输入 DataFrame
        col: 推荐理由字段
        fill_value: 保留参数（不再用于填充）

    Returns:
        tuple: (清洗后DataFrame, 缺失标记数量)
    """
    df = df.copy()
    missing = df[col].isnull().sum()
    # 不填充，改为标记缺失
    df['recommendation_missing_flag'] = df[col].isna()
    return df, int(missing)


# ═══════════════════════════════════════════════
# 七、折扣-价格交叉验证
# ═══════════════════════════════════════════════


def validate_discount_consistency(
    df: pd.DataFrame,
    market_price_col: str,
    promotion_price_col: str,
    discount_rate_col: str,
    tolerance: float = 0.02,
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """
    验证折扣-价格一致性：比较折扣率与通过价格计算出的折扣率是否一致。

    通过市场价和促销价计算实际折扣率，与记录的折扣率进行比较，
    标记不一致的记录以便后续质量分析。

    Args:
        df: 输入 DataFrame
        market_price_col: 市场价字段名（清洗后）
        promotion_price_col: 促销价字段名（清洗后）
        discount_rate_col: 折扣率字段名
        tolerance: 允许的差异阈值，默认0.02（2%）

    Returns:
        tuple: (添加验证列后的DataFrame, 各一致性状态的统计字典)

    一致性状态说明:
    - consistent: 两者存在且差异 <= tolerance
    - minor_difference: 两者存在且 tolerance < 差异 <= 0.10
    - major_difference: 两者存在且差异 > 0.10
    - missing_source_discount: discount_rate 缺失
    - missing_price: 一个或两个价格缺失
    - invalid_price_relation: 促销价 > 市场价 或 市场价 <= 0
    - not_applicable: 其他无法计算的情况
    """
    df = df.copy()

    # 初始化标志列
    df['calculated_discount_rate'] = np.nan
    df['discount_rate_difference'] = np.nan
    df['discount_consistency_flag'] = 'not_applicable'

    # 找出可计算的行：两个价格都存在且市场价 > 0
    price_exists = df[market_price_col].notna() & df[promotion_price_col].notna()
    valid_price = price_exists & (df[market_price_col] > 0)

    # 计算折扣率
    df.loc[valid_price, 'calculated_discount_rate'] = (
        df.loc[valid_price, promotion_price_col] / df.loc[valid_price, market_price_col]
    )

    # 计算差异
    df.loc[valid_price, 'discount_rate_difference'] = (
        (df.loc[valid_price, discount_rate_col] - df.loc[valid_price, 'calculated_discount_rate']).abs()
        if discount_rate_col in df.columns else np.nan
    )

    # 标记一致性状态
    # 无效价格关系
    invalid_relation = valid_price & (df[promotion_price_col] > df[market_price_col])
    df.loc[invalid_relation, 'discount_consistency_flag'] = 'invalid_price_relation'

    # 缺失折扣率
    if discount_rate_col in df.columns:
        missing_discount = valid_price & ~invalid_relation & df[discount_rate_col].isna()
        df.loc[missing_discount, 'discount_consistency_flag'] = 'missing_source_discount'

        # 可比较的行
        comparable = valid_price & ~invalid_relation & df[discount_rate_col].notna()

        df.loc[comparable & (df['discount_rate_difference'] <= tolerance),
               'discount_consistency_flag'] = 'consistent'

        df.loc[comparable & (df['discount_rate_difference'] > tolerance) &
               (df['discount_rate_difference'] <= 0.10),
               'discount_consistency_flag'] = 'minor_difference'

        df.loc[comparable & (df['discount_rate_difference'] > 0.10),
               'discount_consistency_flag'] = 'major_difference'
    else:
        # 无折扣率列，标记缺失
        df.loc[valid_price, 'discount_consistency_flag'] = 'missing_source_discount'

    # 缺失价格
    missing_price = ~valid_price & price_exists
    df.loc[missing_price, 'discount_consistency_flag'] = 'invalid_price_relation'

    # 缺失价格（一个或两个都没有）
    df.loc[~price_exists, 'discount_consistency_flag'] = 'missing_price'

    # 统计
    stats = df['discount_consistency_flag'].value_counts().to_dict()
    stats = {str(k): int(v) for k, v in stats.items()}

    return df, stats


# ═══════════════════════════════════════════════
# 八、综合清洗入口
# ═══════════════════════════════════════════════


def run_text_standardization(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """
    执行完整的文本标准化流程。
    
    Args:
        df: 输入 DataFrame
        
    Returns:
        tuple: (清洗后DataFrame, 统计信息)
    """
    text_cols = ['商品名称', '商家名称', '推荐理由', '品类', '商品链接']
    existing = [c for c in text_cols if c in df.columns]
    
    df, affected = clean_text_columns(df, existing)
    
    return df, {'affected': affected, 'columns': existing}
