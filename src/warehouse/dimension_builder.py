"""
维度表构建模块
=========================================
从清洗后的数据构建维度表, 用于星型模式数据仓库。
包括: dim_product, dim_category, dim_merchant, dim_source,
      dim_price_level, dim_stock_status, dim_discount_type
"""

import hashlib
from typing import Dict, List, Tuple, Any, Optional

import pandas as pd
import numpy as np
from pathlib import Path


def _sha256_hash(*parts: str) -> str:
    """将多个字段用 '|' 连接后计算 SHA-256 哈希"""
    raw = '|'.join('' if pd.isna(p) else str(p) for p in parts)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def build_dim_product(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """构建商品维度表 dim_product

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框 (8891行, 41列)

    返回
    ----
    dim_product : pd.DataFrame
        商品维度表, 包含 product_key, product_natural_key, product_name,
        product_short_url, purchase_button_text, recommendation_reason,
        recommendation_missing_flag, etl_timestamp
    product_key_map : dict
        映射字典 {(商品名称, 商家名称) -> product_key}, 供事实表构建使用
    """
    # 提取关键字段用于构建维度
    raw = df[['商品名称', '商家名称', 'Unnamed:_9', '商品链接', '推荐理由']].copy()

    # 构建自然键 (SHA-256)
    raw['product_natural_key'] = raw.apply(
        lambda row: _sha256_hash(row['商品名称'], row['商家名称'], row['Unnamed:_9']),
        axis=1
    )

    # 构建输出字段
    raw['product_name'] = raw['商品名称']
    raw['product_merchant_name'] = raw['商家名称'].fillna('未知商家')
    raw['product_short_url'] = raw['Unnamed:_9']
    raw['purchase_button_text'] = raw['商品链接']
    raw['recommendation_reason'] = raw['推荐理由']
    raw['recommendation_missing_flag'] = raw['推荐理由'].isna().astype(int)

    # 去重 (按自然键)
    dim = raw.drop_duplicates(subset=['product_natural_key']).copy()

    # 按自然键排序后分配 product_key (从1开始)
    dim = dim.sort_values('product_natural_key').reset_index(drop=True)
    dim['product_key'] = range(1, len(dim) + 1)

    # 选择最终列
    dim = dim[['product_key', 'product_natural_key', 'product_name',
               'product_merchant_name', 'product_short_url', 'purchase_button_text',
               'recommendation_reason', 'recommendation_missing_flag']].copy()

    # 添加未知成员 (product_key=0) 作为第一行
    unknown = pd.DataFrame([{
        'product_key': 0,
        'product_natural_key': '0' * 64,
        'product_name': '未知商品',
        'product_merchant_name': '未知商家',
        'product_short_url': None,
        'purchase_button_text': None,
        'recommendation_reason': None,
        'recommendation_missing_flag': 1,
    }])
    dim = pd.concat([unknown, dim], ignore_index=True)

    # 构建映射字典 (用于事实表关联, 复合键: product_name + product_merchant_name)
    product_key_map = {}
    for _, row in dim.iterrows():
        # 主键: (product_name, merchant_name)
        main_key = (row['product_name'], row['product_merchant_name'])
        product_key_map[main_key] = row['product_key']
        # 备选键: (product_name,) — 兼容 fact_builder 中商家名称为空的情况
        fallback_key = (row['product_name'],)
        if fallback_key not in product_key_map:
            product_key_map[fallback_key] = row['product_key']

    return dim, product_key_map


def build_dim_category(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """构建品类维度表 dim_category, 并返回一致性检查报告

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框

    返回
    ----
    dim_category : pd.DataFrame
        品类维度表, 包含 category_key, category_name, category_source,
        category_description
    consistency_report : dict
        品类与来源工作表一致性检查报告
    """
    # 提取去重后的品类列表
    categories = df['品类'].dropna().unique()
    dim_data = []
    for i, cat in enumerate(sorted(categories), start=1):
        dim_data.append({
            'category_key': i,
            'category_name': cat,
            'category_source': 'source_sheet',
            'category_description': f'商品品类: {cat}',
        })

    dim = pd.DataFrame(dim_data)
    if len(dim) == 0:
        dim = pd.DataFrame(columns=['category_key', 'category_name',
                                     'category_source', 'category_description'])

    # 添加未知成员 (category_key=0)
    unknown = pd.DataFrame([{
        'category_key': 0,
        'category_name': '未知品类',
        'category_source': None,
        'category_description': '未知/缺失品类',
    }])
    dim = pd.concat([unknown, dim], ignore_index=True)

    # --- 一致性检查 ---
    # 检查品类 与 source_sheet 是否一致
    consistency_mask = df['品类'] == df['source_sheet']
    consistent_count = int(consistency_mask.sum())
    inconsistent_count = int((~consistency_mask).sum())
    total = len(df)

    # 检查是否存在 "以下是..." 类别的行
    below_pattern = r'以下是'
    below_mask = df['品类'].str.contains(below_pattern, na=False)
    below_count = int(below_mask.sum())
    below_categories = df.loc[below_mask, '品类'].dropna().unique().tolist() if below_count > 0 else []

    consistency_report = {
        'total_records': total,
        'consistent_count': consistent_count,
        'consistent_rate': round(consistent_count / total * 100, 2) if total > 0 else 0.0,
        'inconsistent_count': inconsistent_count,
        'inconsistent_rate': round(inconsistent_count / total * 100, 2) if total > 0 else 0.0,
        'has_below_type_rows': below_count > 0,
        'below_type_count': below_count,
        'below_type_categories': below_categories,
    }

    return dim, consistency_report


def build_dim_merchant(df: pd.DataFrame) -> pd.DataFrame:
    """构建商家维度表 dim_merchant

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框

    返回
    ----
    dim_merchant : pd.DataFrame
        商家维度表, 包含 merchant_key, merchant_name, merchant_missing_flag
    """
    # 提取去重后的商家名称 (去除首尾空格)
    merchants = df['商家名称'].dropna().apply(lambda x: str(x).strip()).unique()
    merchants = sorted([m for m in merchants if m != ''])

    dim_data = []
    for i, name in enumerate(merchants, start=1):
        dim_data.append({
            'merchant_key': i,
            'merchant_name': name,
            'merchant_missing_flag': 0,
        })

    dim = pd.DataFrame(dim_data)
    if len(dim) == 0:
        dim = pd.DataFrame(columns=['merchant_key', 'merchant_name', 'merchant_missing_flag'])

    # 添加未知成员 (merchant_key=0)
    unknown = pd.DataFrame([{
        'merchant_key': 0,
        'merchant_name': '未知商家',
        'merchant_missing_flag': 1,
    }])
    dim = pd.concat([unknown, dim], ignore_index=True)

    return dim


def build_dim_source(df: pd.DataFrame) -> pd.DataFrame:
    """构建来源维度表 dim_source

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框

    返回
    ----
    dim_source : pd.DataFrame
        来源维度表, 包含 source_key, source_sheet, source_file, source_type
    """
    # 提取去重后的来源工作表名称
    sheets = sorted(df['source_sheet'].dropna().unique())

    dim_data = []
    for i, sheet in enumerate(sheets, start=1):
        dim_data.append({
            'source_key': i,
            'source_sheet': sheet,
            'source_file': 'pconlinebest20141111list.xls',
            'source_type': 'Excel Sheet',
        })

    dim = pd.DataFrame(dim_data)
    if len(dim) == 0:
        dim = pd.DataFrame(columns=['source_key', 'source_sheet', 'source_file', 'source_type'])

    # 添加未知成员 (source_key=0)
    unknown = pd.DataFrame([{
        'source_key': 0,
        'source_sheet': '未知来源',
        'source_file': None,
        'source_type': 'Excel Sheet',
    }])
    dim = pd.concat([unknown, dim], ignore_index=True)

    return dim


def build_dim_price_level(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """构建价格水平维度表 dim_price_level, 并返回设计依据

    根据 双11价_clean 的实际分布特征设计价格区间。

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框

    返回
    ----
    dim_price_level : pd.DataFrame
        价格水平维度表, 包含 price_level_key, price_level_name, min_price,
        max_price, lower_inclusive, upper_inclusive, sort_order
    design_rationale : dict
        价格水平设计依据, 包含分布统计和分组信息
    """
    prices = df['双11价_clean'].dropna()

    # --- 分布统计分析 ---
    stats = {
        'min': float(prices.min()),
        'max': float(prices.max()),
        'mean': float(prices.mean()),
        'median': float(prices.median()),
        'q1': float(prices.quantile(0.25)),
        'q3': float(prices.quantile(0.75)),
        'p90': float(prices.quantile(0.90)),
        'p95': float(prices.quantile(0.95)),
        'p99': float(prices.quantile(0.99)),
    }

    # 按品类统计中位数
    category_median = df.groupby('品类')['双11价_clean'].median().sort_values()
    category_median_dict = {str(k): float(v) for k, v in category_median.items()}

    # --- 设计价格区间 (7个等级 + 未知) ---
    # 基于实际分布:
    #   min=1,  Q1=129,  median=248,  Q3=499,  P90=1280,  P95=2090,  P99=5999,  max=200000
    price_levels = [
        (0, '未知价格', None, None, 0, 0, 0),
        (1, '超低价', 0, 99, 0, 1, 1),
        (2, '低价', 99, 199, 0, 1, 2),
        (3, '中低价', 199, 399, 0, 1, 3),
        (4, '中价', 399, 799, 0, 1, 4),
        (5, '中高价', 799, 1999, 0, 1, 5),
        (6, '高价', 1999, 5999, 0, 1, 6),
        (7, '超高价', 5999, float('inf'), 0, 0, 7),
    ]

    dim = pd.DataFrame(price_levels, columns=[
        'price_level_key', 'price_level_name', 'min_price', 'max_price',
        'lower_inclusive', 'upper_inclusive', 'sort_order',
    ])

    design_rationale = {
        'distribution_stats': stats,
        'category_median_prices': category_median_dict,
        'num_levels': len(price_levels) - 1,  # 排除未知
        'level_names': [l[1] for l in price_levels[1:]],
    }

    return dim, design_rationale


def build_dim_stock_status(df: pd.DataFrame) -> pd.DataFrame:
    """构建库存状态维度表 dim_stock_status

    优先使用 库存_parse_status 字段; 如不存在则使用 stock_status。

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框

    返回
    ----
    dim_stock_status : pd.DataFrame
        库存状态维度表, 包含 stock_status_key, stock_status,
        status_description, is_available
    """
    # 确定使用的状态字段
    if '库存_parse_status' in df.columns:
        status_col = '库存_parse_status'
    else:
        status_col = 'stock_status'

    # 提取去重后的库存状态
    statuses = sorted(df[status_col].dropna().unique())

    # 预定义状态描述
    STATUS_DESCRIPTIONS = {
        'plain_numeric': ('数值库存', 1),
        'missing': ('缺失值(原始缺失)', 1),
        'dash_marker': ('占位符(横线标记)', 0),
        'numeric': ('数值库存', 1),
        'original_missing': ('原始缺失', 0),
        'unknown': ('未知/无法解析', 0),
    }

    dim_data = []
    for i, s in enumerate(statuses, start=1):
        desc, available = STATUS_DESCRIPTIONS.get(s, (f'库存状态: {s}', 0))
        dim_data.append({
            'stock_status_key': i,
            'stock_status': s,
            'status_description': desc,
            'is_available': available,
        })

    dim = pd.DataFrame(dim_data)
    if len(dim) == 0:
        dim = pd.DataFrame(columns=['stock_status_key', 'stock_status',
                                     'status_description', 'is_available'])

    # 添加未知成员 (stock_status_key=0)
    unknown = pd.DataFrame([{
        'stock_status_key': 0,
        'stock_status': '未知',
        'status_description': '未知库存状态',
        'is_available': 0,
    }])
    dim = pd.concat([unknown, dim], ignore_index=True)

    return dim


def build_dim_discount_type(df: pd.DataFrame) -> pd.DataFrame:
    """构建折扣类型维度表 dim_discount_type

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框

    返回
    ----
    dim_discount_type : pd.DataFrame
        折扣类型维度表, 包含 discount_type_key, discount_type,
        discount_description, is_numeric_discount
    """
    # 提取去重后的折扣类型
    types = sorted(df['discount_type'].dropna().unique())

    # 预定义类型描述
    TYPE_DESCRIPTIONS = {
        'percentage': ('百分比折扣(如 50%)', 1),
        'decimal': ('小数折扣(如 0.5)', 1),
        'text_only': ('纯文本折扣描述', 0),
        'missing': ('缺失值', 0),
    }

    dim_data = []
    for i, t in enumerate(types, start=1):
        desc, is_num = TYPE_DESCRIPTIONS.get(t, (f'折扣类型: {t}', 0))
        dim_data.append({
            'discount_type_key': i,
            'discount_type': t,
            'discount_description': desc,
            'is_numeric_discount': is_num,
        })

    dim = pd.DataFrame(dim_data)
    if len(dim) == 0:
        dim = pd.DataFrame(columns=['discount_type_key', 'discount_type',
                                     'discount_description', 'is_numeric_discount'])

    # 添加未知成员 (discount_type_key=0)
    unknown = pd.DataFrame([{
        'discount_type_key': 0,
        'discount_type': '未知',
        'discount_description': '未知折扣类型',
        'is_numeric_discount': 0,
    }])
    dim = pd.concat([unknown, dim], ignore_index=True)

    return dim


def build_all_dimensions(df: pd.DataFrame) -> Dict[str, Any]:
    """编排所有维度表构建函数

    依次构建商品、品类、商家、来源、价格水平、库存状态、折扣类型维度表，
    并将结果打包为字典返回。

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框

    返回
    ----
    result : dict
        包含以下键:
        - 'dim_product': pd.DataFrame
        - 'product_key_map': dict
        - 'dim_category': pd.DataFrame
        - 'category_consistency_report': dict
        - 'dim_merchant': pd.DataFrame
        - 'dim_source': pd.DataFrame
        - 'dim_price_level': pd.DataFrame
        - 'price_level_design_rationale': dict
        - 'dim_stock_status': pd.DataFrame
        - 'dim_discount_type': pd.DataFrame
    """
    dim_product, product_key_map = build_dim_product(df)
    dim_category, category_report = build_dim_category(df)
    dim_merchant = build_dim_merchant(df)
    dim_source = build_dim_source(df)
    dim_price_level, price_rationale = build_dim_price_level(df)
    dim_stock_status = build_dim_stock_status(df)
    dim_discount_type = build_dim_discount_type(df)

    return {
        'dim_product': dim_product,
        'product_key_map': product_key_map,
        'dim_category': dim_category,
        'category_consistency_report': category_report,
        'dim_merchant': dim_merchant,
        'dim_source': dim_source,
        'dim_price_level': dim_price_level,
        'price_level_design_rationale': price_rationale,
        'dim_stock_status': dim_stock_status,
        'dim_discount_type': dim_discount_type,
    }
