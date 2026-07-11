"""
事实表构建模块
=========================================
从清洗后的数据和维度表构建 fact_product_promotion 事实表。
包含度量计算（折扣金额、降价幅度）和外键关联逻辑。
"""

import pandas as pd
import numpy as np
from typing import Dict, Any


def resolve_price_level(promotion_price: float, price_level_df: pd.DataFrame) -> int:
    """解析价格所属的价格水平键

    根据促销价格（双11价）查找所属的价格区间，返回对应的 price_level_key。

    参数
    ----
    promotion_price : float
        促销价格（双11价_clean），可能为 NaN
    price_level_df : pd.DataFrame
        价格水平维度表，包含 price_level_key, min_price, max_price,
        lower_inclusive, upper_inclusive 等列

    返回
    ----
    int
        匹配的 price_level_key；若价格为 NaN 则返回 0（未知）
    """
    if pd.isna(promotion_price):
        return 0

    # 遍历所有价格等级（排除未知等级 key=0）
    for _, level in price_level_df.iterrows():
        key = level['price_level_key']
        if key == 0:
            continue

        min_p = level['min_price']
        max_p = level['max_price']
        lower_inc = bool(level.get('lower_inclusive', 1))
        upper_inc = bool(level.get('upper_inclusive', 1))

        # 检查下限
        if pd.isna(min_p):
            lower_ok = True
        elif lower_inc:
            lower_ok = promotion_price >= min_p
        else:
            lower_ok = promotion_price > min_p

        # 检查上限
        if pd.isna(max_p) or max_p == float('inf'):
            upper_ok = True
        elif upper_inc:
            upper_ok = promotion_price <= max_p
        else:
            upper_ok = promotion_price < max_p

        if lower_ok and upper_ok:
            return int(key)

    # 未匹配任何区间，返回 0（未知）
    return 0


def build_fact_table(df: pd.DataFrame, dims: dict, dim_maps: dict) -> pd.DataFrame:
    """构建事实表 fact_product_promotion

    将清洗后的数据与各维度表关联，生成包含外键和度量值的事实表。
    对每个维度外键优先使用 dim_maps 中的映射字典进行查找，
    缺失时返回 0（对应维度表中的"未知"记录）。

    参数
    ----
    df : pd.DataFrame
        清洗后的数据框，应包含以下相关列:
        - 品类, 商品名称, 商家名称, source_sheet, source_row_number
        - 市场价_clean, 市场价_parse_status
        - 双11价_clean, 双11价_parse_status
        - discount_rate, calculated_discount_rate
        - discount_rate_difference, discount_consistency_flag
        - stock_quantity, stock_status
        - discount_type
        - recommendation_missing_flag, data_quality_flag
    dims : dict
        维度表字典，包含:
        - 'dim_product': pd.DataFrame
        - 'dim_category': pd.DataFrame
        - 'dim_merchant': pd.DataFrame
        - 'dim_source': pd.DataFrame
        - 'dim_price_level': pd.DataFrame
        - 'dim_stock_status': pd.DataFrame
        - 'dim_discount_type': pd.DataFrame
    dim_maps : dict
        映射字典，包含:
        - 'product_key_map': dict, 键=(商品名称, 商家名称), 值=product_key
        - 'category_key_map': dict, 键=品类名称, 值=category_key
        - 'merchant_key_map': dict, 键=商家名称, 值=merchant_key
        - 'source_key_map': dict, 键=source_sheet, 值=source_key
        - 'stock_status_key_map': dict, 键=stock_status, 值=stock_status_key
        - 'discount_type_key_map': dict, 键=discount_type, 值=discount_type_key

    返回
    ----
    pd.DataFrame
        事实表，包含以下列（与 schema 定义一致）:
        product_key, category_key, merchant_key, source_key,
        price_level_key, stock_status_key, discount_type_key,
        market_price, promotion_price, source_discount_rate,
        calculated_discount_rate, discount_amount,
        discount_rate_difference, price_reduction_rate,
        stock_quantity, market_price_parse_status,
        promotion_price_parse_status, discount_consistency_flag,
        recommendation_missing_flag, data_quality_flag,
        source_row_number
    """
    fact_rows = []

    # 提取各映射字典
    product_key_map = dim_maps.get('product_key_map', {})
    category_key_map = dim_maps.get('category_key_map', {})
    merchant_key_map = dim_maps.get('merchant_key_map', {})
    source_key_map = dim_maps.get('source_key_map', {})
    stock_status_key_map = dim_maps.get('stock_status_key_map', {})
    discount_type_key_map = dim_maps.get('discount_type_key_map', {})
    price_level_df = dims.get('dim_price_level', pd.DataFrame())

    for _, row in df.iterrows():
        # --- 外键映射 ---

        # 商品键: 使用 (商品名称, 商家名称) 作为复合键
        product_name = row.get('商品名称', None)
        merchant_name = row.get('商家名称', None)
        # 处理商家名称为空的情况
        if pd.isna(merchant_name) or merchant_name is None:
            product_key = product_key_map.get((product_name,), 0)
            if product_key == 0:
                product_key = product_key_map.get((product_name, '未知商家'), 0)
        else:
            # 先尝试复合键
            product_key = product_key_map.get((product_name, merchant_name), 0)
            if product_key == 0:
                # 回退到纯名称键
                product_key = product_key_map.get((product_name,), 0)

        # 品类键
        category = row.get('品类', None)
        if pd.isna(category):
            category_key = 0
        else:
            category_key = category_key_map.get(category, 0)

        # 商家键
        if pd.isna(merchant_name):
            merchant_key = 0
        else:
            merchant_key = merchant_key_map.get(merchant_name, 0)

        # 来源键
        source_sheet = row.get('source_sheet', None)
        if pd.isna(source_sheet):
            source_key = 0
        else:
            source_key = source_key_map.get(source_sheet, 0)

        # 价格水平键: 根据双11价确定
        promotion_price = row.get('双11价_clean', np.nan)
        price_level_key = resolve_price_level(promotion_price, price_level_df)

        # 库存状态键: 使用 库存_parse_status（与维度表构建一致）
        if '库存_parse_status' in df.columns:
            stock_status = row.get('库存_parse_status', None)
        else:
            stock_status = row.get('stock_status', None)
        if pd.isna(stock_status) or stock_status is None:
            stock_status_key = 0
        else:
            stock_status_key = stock_status_key_map.get(stock_status, 0)

        # 折扣类型键
        discount_type = row.get('discount_type', None)
        if pd.isna(discount_type):
            discount_type_key = 0
        else:
            discount_type_key = discount_type_key_map.get(discount_type, 0)

        # --- 度量计算 ---

        market_price = row.get('市场价_clean', np.nan)
        promotion_price_val = row.get('双11价_clean', np.nan)

        # 折扣金额 = 市场价 - 促销价（仅当两者均有效时计算）
        discount_amount = np.nan
        if not pd.isna(market_price) and not pd.isna(promotion_price_val):
            discount_amount = market_price - promotion_price_val

        # 降价幅度 = 1 - 促销价 / 市场价（需市场价 > 0）
        price_reduction_rate = np.nan
        if (not pd.isna(market_price) and not pd.isna(promotion_price_val)
                and market_price > 0):
            price_reduction_rate = 1.0 - promotion_price_val / market_price

        # --- 组装事实行 ---
        fact_row = {
            'product_key': product_key,
            'category_key': category_key,
            'merchant_key': merchant_key,
            'source_key': source_key,
            'price_level_key': price_level_key,
            'stock_status_key': stock_status_key,
            'discount_type_key': discount_type_key,
            'market_price': market_price if not pd.isna(market_price) else None,
            'promotion_price': (promotion_price_val
                                if not pd.isna(promotion_price_val) else None),
            'source_discount_rate': row.get('discount_rate', None),
            'calculated_discount_rate': row.get('calculated_discount_rate', None),
            'discount_amount': (discount_amount
                                if not pd.isna(discount_amount) else None),
            'discount_rate_difference': row.get('discount_rate_difference', None),
            'price_reduction_rate': (price_reduction_rate
                                     if not pd.isna(price_reduction_rate) else None),
            'stock_quantity': row.get('stock_quantity', None),
            'market_price_parse_status': row.get('市场价_parse_status', None),
            'promotion_price_parse_status': row.get('双11价_parse_status', None),
            'discount_consistency_flag': row.get('discount_consistency_flag', None),
            'recommendation_missing_flag': int(row.get('recommendation_missing_flag', 0))
                                          if not pd.isna(row.get('recommendation_missing_flag', 0))
                                          else 0,
            'data_quality_flag': row.get('data_quality_flag', None),
            'source_row_number': int(row.get('source_row_number', 0))
                                 if not pd.isna(row.get('source_row_number', 0))
                                 else 0,
        }

        fact_rows.append(fact_row)

    fact_df = pd.DataFrame(fact_rows)

    # 确保列类型一致性
    int_cols = ['product_key', 'category_key', 'merchant_key', 'source_key',
                'price_level_key', 'stock_status_key', 'discount_type_key',
                'recommendation_missing_flag', 'source_row_number']
    for col in int_cols:
        if col in fact_df.columns:
            fact_df[col] = fact_df[col].fillna(0).astype(int)

    return fact_df
