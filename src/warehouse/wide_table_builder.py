"""
宽表构建模块（完整重写）
=========================================
将事实表与所有维度表进行 LEFT JOIN，构建分析宽表。
提供 CSV 导出和预览截图功能。
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict

from src.utils.logger import get_logger

logger = get_logger()


# ============================================================
# 宽表列定义
# ============================================================
WIDE_TABLE_COLUMNS = [
    # 键
    'promotion_fact_key',
    # 维度属性
    'product_name',
    'category_name',
    'merchant_name',
    'source_sheet',
    'price_level_name',
    'stock_status',
    'discount_type',
    # 度量
    'market_price',
    'promotion_price',
    'source_discount_rate',
    'calculated_discount_rate',
    'discount_amount',
    'price_reduction_rate',
    'stock_quantity',
    # 解析状态
    'market_price_parse_status',
    'promotion_price_parse_status',
    # 质量标记
    'discount_consistency_flag',
    'recommendation_missing_flag',
    'data_quality_flag',
    # 追溯信息
    'product_short_url',
    'source_row_number',
]


# ============================================================
# 合并映射配置
# ============================================================
JOIN_MAP = {
    'product_key':      ('dim_product',       'product_key'),
    'category_key':     ('dim_category',      'category_key'),
    'merchant_key':     ('dim_merchant',      'merchant_key'),
    'source_key':       ('dim_source',        'source_key'),
    'price_level_key':  ('dim_price_level',   'price_level_key'),
    'stock_status_key': ('dim_stock_status',  'stock_status_key'),
    'discount_type_key':('dim_discount_type', 'discount_type_key'),
}


def build_wide_table(fact: pd.DataFrame, dims: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """构建分析宽表

    将事实表 fact_product_promotion 与所有维度表进行 LEFT JOIN，
    选取用于分析的关键列，并验证行数一致性。

    参数
    ----
    fact : pd.DataFrame
        事实表 DataFrame，必须包含所有外键列
    dims : dict
        维度表字典，键为维度名称，值为对应的 DataFrame。
        应包含以下键:
        - dim_product, dim_category, dim_merchant, dim_source
        - dim_price_level, dim_stock_status, dim_discount_type

    返回
    ----
    pd.DataFrame
        宽表 DataFrame，包含 WIDE_TABLE_COLUMNS 中定义的所有列
    """
    logger.info("开始构建分析宽表...")

    # 为事实表添加顺序主键（模拟 AUTOINCREMENT）
    wide = fact.copy()
    wide['promotion_fact_key'] = range(1, len(wide) + 1)

    # 依次 LEFT JOIN 每个维度表
    for fk, (dim_name, pk) in JOIN_MAP.items():
        dim_df = dims.get(dim_name)
        if dim_df is None:
            logger.warning(f"维度表 '{dim_name}' 不存在，跳过关联")
            continue

        logger.info(f"关联维度表: {dim_name} (FK={fk} -> PK={pk})")
        wide = wide.merge(dim_df, left_on=fk, right_on=pk, how='left', suffixes=('', f'_{dim_name}'))

    # 选择并组装需要的列
    result = pd.DataFrame()
    result['promotion_fact_key'] = wide['promotion_fact_key']

    # 维度属性列
    result['product_name'] = wide.get('product_name', np.nan)
    result['category_name'] = wide.get('category_name', np.nan)
    result['merchant_name'] = wide.get('merchant_name', np.nan)
    result['source_sheet'] = wide.get('source_sheet', np.nan)
    result['price_level_name'] = wide.get('price_level_name', np.nan)
    result['stock_status'] = wide.get('stock_status', np.nan)
    result['discount_type'] = wide.get('discount_type', np.nan)

    # 度量列（来自事实表）
    result['market_price'] = wide.get('market_price', np.nan)
    result['promotion_price'] = wide.get('promotion_price', np.nan)
    result['source_discount_rate'] = wide.get('source_discount_rate', np.nan)
    result['calculated_discount_rate'] = wide.get('calculated_discount_rate', np.nan)
    result['discount_amount'] = wide.get('discount_amount', np.nan)
    result['price_reduction_rate'] = wide.get('price_reduction_rate', np.nan)
    result['stock_quantity'] = wide.get('stock_quantity', np.nan)

    # 解析状态
    result['market_price_parse_status'] = wide.get('market_price_parse_status', np.nan)
    result['promotion_price_parse_status'] = wide.get('promotion_price_parse_status', np.nan)

    # 质量标记
    result['discount_consistency_flag'] = wide.get('discount_consistency_flag', np.nan)
    result['recommendation_missing_flag'] = wide.get('recommendation_missing_flag', 0)
    result['data_quality_flag'] = wide.get('data_quality_flag', np.nan)

    # 追溯信息
    result['product_short_url'] = wide.get('product_short_url', np.nan)
    result['source_row_number'] = wide.get('source_row_number', 0)

    # 验证行数一致性
    if len(result) != len(fact):
        logger.warning(
            f"宽表行数 ({len(result)}) 与事实表行数 ({len(fact)}) 不一致！"
            "可能存在重复关联导致的行爆炸。"
        )
    else:
        logger.info(f"宽表构建完成: {len(result)} 行, {len(result.columns)} 列")

    return result


def export_wide_table(wide: pd.DataFrame, output_path: Path) -> None:
    """导出宽表到 CSV 文件

    使用 UTF-8-SIG 编码（兼容 Excel），不保存行索引，自动创建父目录。

    参数
    ----
    wide : pd.DataFrame
        宽表数据
    output_path : Path
        输出 CSV 文件路径
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wide.to_csv(output_path, index=False, encoding='utf-8-sig')
    logger.info(f"宽表已导出至: {output_path} (共 {len(wide)} 行, {len(wide.columns)} 列)")


def capture_wide_table_preview(wide: pd.DataFrame, output_path: Path) -> None:
    """捕获宽表预览图像（前 20 行）

    使用 matplotlib 绘制截图风格的表格图像，支持中文显示。
    若系统中未安装中文字体，则回退到英文显示。

    参数
    ----
    wide : pd.DataFrame
        宽表数据
    output_path : Path
        输出 PNG 图像路径
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.table import Table

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # --- 尝试配置中文字体 ---
    chinese_fonts = ['SimHei', 'Microsoft YaHei', 'SimSun', 'FangSong']
    font_found = False
    for font_name in chinese_fonts:
        try:
            plt.rcParams['font.sans-serif'] = [font_name, 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            # 测试字体是否可用
            fig_test, ax_test = plt.subplots(figsize=(1, 1))
            ax_test.text(0.5, 0.5, '测试', fontsize=10)
            fig_test.savefig(output_path, dpi=10)
            plt.close(fig_test)
            font_found = True
            logger.info(f"使用中文字体: {font_name}")
            break
        except Exception:
            continue

    if not font_found:
        logger.warning("未找到中文字体，将使用默认字体")
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False

    # --- 准备预览数据 ---
    preview = wide.head(20).copy()
    col_labels = list(preview.columns)
    data_rows = preview.values

    n_rows, n_cols = data_rows.shape
    # 限制列数以获得可读的宽度
    max_display_cols = min(n_cols, 25)

    # --- 绘制表格 ---
    fig, ax = plt.subplots(figsize=(max_display_cols * 1.8, n_rows * 0.5 + 1.5))
    ax.axis('off')

    table_data = data_rows[:, :max_display_cols]
    table_cols = col_labels[:max_display_cols]

    tbl = ax.table(
        cellText=table_data,
        colLabels=table_cols,
        cellLoc='center',
        loc='center',
    )

    # 设置表格样式
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8)
    tbl.scale(1.0, 1.2)

    # 表头样式
    for j in range(len(table_cols)):
        cell = tbl[0, j]
        cell.set_facecolor('#4472C4')
        cell.set_text_props(color='white', weight='bold')

    # 交替行颜色
    for i in range(1, len(table_data) + 1):
        for j in range(len(table_cols)):
            cell = tbl[i, j]
            if i % 2 == 0:
                cell.set_facecolor('#D9E2F3')
            else:
                cell.set_facecolor('white')

    plt.title('宽表数据预览 (前20行)', fontsize=14, pad=20)
    plt.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)
    logger.info(f"宽表预览图像已保存至: {output_path}")
