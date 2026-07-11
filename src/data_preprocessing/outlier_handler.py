"""
异常值处理模块
- 业务规则检查（价格范围、折扣范围）
- IQR方法检测统计异常值
- 仅标记异常值，不自动删除
- 新增异常标记字段
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Tuple, Optional, Any


def detect_outliers_iqr(
    df: pd.DataFrame,
    column: str,
    multiplier: float = 1.5
) -> pd.Series:
    """
    使用 IQR 方法检测异常值。
    
    Args:
        df: 输入 DataFrame
        column: 列名
        multiplier: IQR 倍数，默认1.5
        
    Returns:
        pd.Series: 是否为异常值的布尔标记
    """
    if column not in df.columns:
        return pd.Series(False, index=df.index)
    
    valid = df[column].notna()
    if valid.sum() < 4:
        return pd.Series(False, index=df.index)
    
    Q1 = df.loc[valid, column].quantile(0.25)
    Q3 = df.loc[valid, column].quantile(0.75)
    IQR = Q3 - Q1
    
    lower_bound = Q1 - multiplier * IQR
    upper_bound = Q3 + multiplier * IQR
    
    outlier_mask = pd.Series(False, index=df.index, dtype='bool')
    outlier_mask.loc[valid] = ((df.loc[valid, column] < lower_bound) | (df.loc[valid, column] > upper_bound)).astype(bool)
    
    return outlier_mask


def check_business_rules_price(val) -> Optional[str]:
    """
    业务规则检查：价格合法性。
    
    Args:
        val: 价格值
        
    Returns:
        str 或 None: 异常原因，None表示正常
    """
    if pd.isna(val):
        return None
    if val < 0:
        return '负数价格'
    if val == 0:
        return '零价格'
    if val > 1000000:
        return '价格过高(>100万)'
    if val < 0.01:
        return '价格过低(<0.01)'
    return None


def check_business_rules_discount(val) -> Optional[str]:
    """
    业务规则检查：折扣合法性。
    
    Args:
        val: 折扣率值
        
    Returns:
        str 或 None: 异常原因
    """
    if pd.isna(val):
        return None
    if val < 0:
        return '负折扣'
    if val > 1:
        return '折扣率>1(超过100%)'
    if val == 0:
        return '零折扣'
    return None


def check_business_rules_stock(val) -> Optional[str]:
    """
    业务规则检查：库存合法性。
    
    Args:
        val: 库存值
        
    Returns:
        str 或 None: 异常原因
    """
    if pd.isna(val):
        return None
    if val < 0:
        return '负数库存'
    return None


def add_outlier_flags(
    df: pd.DataFrame,
    price_cols: List[str] = None,
    discount_col: str = 'discount_rate',
    stock_col: str = 'stock_quantity',
    iqr_multiplier: float = 1.5,
) -> Tuple[pd.DataFrame, Dict[str, Any], pd.DataFrame]:
    """
    添加异常值标记字段，输出异常值清单。
    
    Args:
        df: 输入 DataFrame
        price_cols: 价格列名列表
        discount_col: 折扣率列名
        stock_col: 库存数列名
        iqr_multiplier: IQR 倍数
        
    Returns:
        tuple: (标记后的DataFrame, 统计信息, 异常值清单DataFrame)
    """
    df = df.copy()
    
    if price_cols is None:
        price_cols = ['market_price_clean', 'double11_price_clean']
    # 尝试读取标准列名
    actual_price_cols = [c for c in price_cols if c in df.columns]
    if not actual_price_cols:
        actual_price_cols = [c for c in ['市场价', '双11价'] if c in df.columns]
    
    outlier_records = []
    all_flags = pd.DataFrame(False, index=df.index, columns=[])
    
    # 价格业务规则检查
    for col in actual_price_cols:
        flag_col = f'{col}_biz_outlier'
        biz_flags = df[col].apply(check_business_rules_price)
        df[flag_col] = biz_flags.notna()
        all_flags[flag_col] = df[flag_col]
        
        for idx in df[df[flag_col]].index:
            outlier_records.append({
                'field': col,
                'value': df.loc[idx, col],
                'rule': biz_flags.loc[idx],
                'type': 'business',
                'index': idx,
            })
    
    # 折扣业务规则检查
    if discount_col in df.columns:
        flag_col = f'{discount_col}_biz_outlier'
        biz_flags = df[discount_col].apply(check_business_rules_discount)
        df[flag_col] = biz_flags.notna()
        
        for idx in df[df[flag_col]].index:
            outlier_records.append({
                'field': discount_col,
                'value': df.loc[idx, discount_col],
                'rule': biz_flags.loc[idx],
                'type': 'business',
                'index': idx,
            })
    
    # 库存业务规则检查
    if stock_col in df.columns:
        flag_col = f'{stock_col}_biz_outlier'
        biz_flags = df[stock_col].apply(check_business_rules_stock)
        df[flag_col] = biz_flags.notna()
        
        for idx in df[df[flag_col]].index:
            outlier_records.append({
                'field': stock_col,
                'value': df.loc[idx, stock_col],
                'rule': biz_flags.loc[idx],
                'type': 'business',
                'index': idx,
            })
    
    # IQR 异常值检测（仅标记，不处理）
    for col in actual_price_cols:
        flag_col = f'{col}_iqr_outlier'
        iqr_flags = detect_outliers_iqr(df, col, iqr_multiplier)
        df[flag_col] = iqr_flags
        
        for idx in df[iqr_flags].index:
            outlier_records.append({
                'field': col,
                'value': df.loc[idx, col],
                'rule': f'IQR异常值(倍数={iqr_multiplier})',
                'type': 'iqr',
                'index': idx,
            })
    
    if discount_col in df.columns:
        flag_col = f'{discount_col}_iqr_outlier'
        iqr_flags = detect_outliers_iqr(df, discount_col, iqr_multiplier)
        df[flag_col] = iqr_flags
        
        for idx in df[iqr_flags].index:
            outlier_records.append({
                'field': discount_col,
                'value': df.loc[idx, discount_col],
                'rule': f'IQR异常值(倍数={iqr_multiplier})',
                'type': 'iqr',
                'index': idx,
            })
    
    # 生成 data_quality_flag
    flag_cols = [c for c in df.columns if c.endswith('_outlier')]
    if flag_cols:
        df['data_quality_flag'] = df[flag_cols].any(axis=1)
    else:
        df['data_quality_flag'] = False
    
    # 统计
    stats = {
        'total_outliers': len(outlier_records),
        'business_outliers': sum(1 for r in outlier_records if r['type'] == 'business'),
        'iqr_outliers': sum(1 for r in outlier_records if r['type'] == 'iqr'),
        'flagged_records': int(df['data_quality_flag'].sum()),
    }
    
    # 构建异常值清单
    outlier_df = pd.DataFrame(outlier_records)
    if not outlier_df.empty:
        # 合并源数据信息
        info_cols = ['商品名称', '商家名称', 'source_sheet', 'source_row_number']
        existing_info = [c for c in info_cols if c in df.columns]
        for col in existing_info:
            outlier_df[col] = outlier_df['index'].map(df[col])
        outlier_df = outlier_df.sort_values(['field', 'value'], ascending=[True, False])
    
    return df, stats, outlier_df

    return df, results
