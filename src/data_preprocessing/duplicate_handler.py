"""
重复值处理模块
- 分层重复识别：完全重复、严格业务重复、疑似重复
- 完全重复可自动删除
- 严格业务重复和疑似重复仅标记，输出供人工审查
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Tuple, Optional, Any
from pathlib import Path
from difflib import SequenceMatcher


def detect_exact_duplicates(
    df: pd.DataFrame,
    exclude_fields: List[str] = None
) -> pd.DataFrame:
    """
    检测完全重复记录（排除追踪字段后所有业务字段完全一致）。
    
    Args:
        df: 输入 DataFrame
        exclude_fields: 排除的追踪字段列表
        
    Returns:
        pd.DataFrame: 完全重复记录（含重复组编号）
    """
    if exclude_fields is None:
        exclude_fields = ['source_sheet', 'source_row_number']
    
    biz_cols = [c for c in df.columns if c not in exclude_fields]
    
    # 标记重复组
    dup_mask = df.duplicated(subset=biz_cols, keep=False)
    if not dup_mask.any():
        return pd.DataFrame()
    
    dup_df = df[dup_mask].copy()
    dup_df['duplicate_group_id'] = dup_df.groupby(biz_cols).ngroup()
    dup_df['duplicate_type'] = 'exact'
    dup_df['处理建议'] = '可删除（保留第一条）'
    
    return dup_df


def detect_strict_business_duplicates(
    df: pd.DataFrame,
    key_fields: List[str],
    already_removed: Optional[pd.Index] = None
) -> pd.DataFrame:
    """
    检测严格业务重复：关键字段组合完全一致。
    
    Args:
        df: 输入 DataFrame
        key_fields: 关键字段列表
        already_removed: 已被删除的索引
        
    Returns:
        pd.DataFrame: 严格业务重复记录
    """
    if already_removed is not None:
        df_check = df.drop(already_removed, errors='ignore')
    else:
        df_check = df
    
    existing_fields = [f for f in key_fields if f in df_check.columns]
    if len(existing_fields) < 2:
        return pd.DataFrame()
    
    dup_mask = df_check.duplicated(subset=existing_fields, keep=False)
    if not dup_mask.any():
        return pd.DataFrame()
    
    dup_df = df_check[dup_mask].copy()
    dup_df['duplicate_group_id'] = dup_df.groupby(existing_fields).ngroup()
    dup_df['duplicate_type'] = 'strict_business'
    dup_df['处理建议'] = '建议人工审查后决定是否删除'
    
    return dup_df


def detect_suspected_duplicates(
    df: pd.DataFrame,
    name_field: str = '商品名称',
    threshold: float = 0.85,
    already_flagged: Optional[pd.Index] = None
) -> pd.DataFrame:
    """
    检测疑似重复：商品名称高度相似。
    
    Args:
        df: 输入 DataFrame
        name_field: 商品名称字段
        threshold: 相似度阈值
        already_flagged: 已被标记的索引
        
    Returns:
        pd.DataFrame: 疑似重复记录
    """
    if name_field not in df.columns:
        return pd.DataFrame()
    
    if already_flagged is not None:
        df_check = df.drop(already_flagged, errors='ignore')
    else:
        df_check = df
    
    names = df_check[name_field].dropna().astype(str)
    if len(names) < 2:
        return pd.DataFrame()
    
    # 简化名称做初步匹配
    def simplify(name):
        import re
        return re.sub(r'[：:：\s\-_\(\)（）【】\[\]]', '', str(name).lower())
    
    simplified = names.apply(simplify)
    name_df = pd.DataFrame({
        'orig': names,
        'simplified': simplified,
        'idx': names.index
    })
    
    # 分组匹配简化后相同的
    dup_groups = name_df.groupby('simplified')
    records = []
    group_id = 0
    
    for simp, group in dup_groups:
        if len(group) < 2:
            continue
        ids = group['idx'].tolist()
        # 检查相似度
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                ratio = SequenceMatcher(None, 
                    str(df_check.loc[ids[i], name_field]),
                    str(df_check.loc[ids[j], name_field])).ratio()
                if ratio >= threshold:
                    group_id += 1
                    records.append({
                        'duplicate_group_id': group_id,
                        'duplicate_type': 'suspected',
                        '处理建议': '疑似重复，需人工确认',
                        'similarity': round(ratio, 4),
                    })
                    break
            if group_id > 0:
                break
    
    if not records:
        return pd.DataFrame()
    
    result = df_check.loc[names.index].copy()
    # 只保留有疑似匹配的记录
    matched_indices = set()
    for _, row in name_df.groupby('simplified').filter(lambda x: len(x) >= 2).iterrows():
        matched_indices.add(row['idx'])
    
    if not matched_indices:
        return pd.DataFrame()
    
    result = df_check.loc[list(matched_indices)].copy()
    result['duplicate_type'] = 'suspected'
    result['处理建议'] = '疑似重复，需人工确认'
    
    return result


def remove_exact_duplicates(
    df: pd.DataFrame,
    exclude_fields: List[str] = None,
    keep: str = 'first'
) -> Tuple[pd.DataFrame, Dict[str, Any], pd.DataFrame]:
    """
    删除完全重复记录。
    
    Args:
        df: 输入 DataFrame
        exclude_fields: 排除的追踪字段
        keep: 保留策略
        
    Returns:
        tuple: (清洗后DataFrame, 删除统计, 被删除记录)
    """
    if exclude_fields is None:
        exclude_fields = ['source_sheet', 'source_row_number']
    
    biz_cols = [c for c in df.columns if c not in exclude_fields]
    
    before = len(df)
    dup_mask = df.duplicated(subset=biz_cols, keep=keep)
    removed_records = df[dup_mask].copy()
    removed_records['reject_reason'] = '完全重复'
    removed_records['cleaning_step'] = 'duplicate_removal'
    
    df_clean = df[~dup_mask].copy()
    after = len(df_clean)
    
    stats = {
        'before': before,
        'after': after,
        'removed': before - after,
        'method': 'exact_match',
        'exclude_fields': exclude_fields,
    }
    
    return df_clean, stats, removed_records
