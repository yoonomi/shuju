"""
缺失值处理模块
- 将无效文本值转换为真正的 NaN
- 统计各字段缺失情况
- 不在此阶段进行填充（填充在 transform 中决定）
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Tuple


# 需要被视为缺失值的无效文本
DEFAULT_INVALID_TEXTS = ['', 'null', 'None', 'nan', 'N/A', '暂无', '暂无推荐', '暂无推荐理由']


def convert_invalid_text_to_nan(
    df: pd.DataFrame,
    columns: List[str],
    invalid_texts: List[str] = None
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """
    将指定列中的无效文本值转换为 NaN。
    
    Args:
        df: 输入 DataFrame
        columns: 要检查的列名列表
        invalid_texts: 无效文本列表，默认使用 DEFAULT_INVALID_TEXTS
        
    Returns:
        tuple: (清洗后的DataFrame, 各字段转换数量字典)
    """
    if invalid_texts is None:
        invalid_texts = DEFAULT_INVALID_TEXTS
    
    df = df.copy()
    converted = {}
    
    for col in columns:
        if col not in df.columns:
            continue
        # 将字符串列中的无效文本替换为 NaN
        mask = df[col].astype(str).str.strip().str.lower().isin(
            [t.strip().lower() for t in invalid_texts]
        )
        # 排除已经是 NaN 的行
        mask = mask & df[col].notna()
        count = mask.sum()
        if count > 0:
            df.loc[mask, col] = np.nan
            converted[col] = int(count)
    
    return df, converted


def count_missing(df: pd.DataFrame) -> Dict[str, int]:
    """统计各字段缺失值数量"""
    return df.isnull().sum().to_dict()


def count_total_missing(df: pd.DataFrame) -> int:
    """统计总缺失值数"""
    return int(df.isnull().sum().sum())
    """保存清洗日志"""
    if logs:
        log_df = pd.DataFrame(logs)
        log_df.to_csv(log_path, index=False, encoding='utf-8-sig')
