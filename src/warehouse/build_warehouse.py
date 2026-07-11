"""
数据仓库构建统一入口（第三阶段）
=========================================
编排维度构建、事实表构建、宽表构建、数据库加载、
ER 图生成和验证报告生成等完整数据仓库构建流程。
"""

import sys
import time
import pandas as pd
import yaml
from pathlib import Path
from typing import Dict, Any, Optional

from src.utils.logger import get_logger, setup_logger
from src.utils.path_utils import (
    get_project_root, get_processed_data_dir, get_reports_dir,
    get_figures_dir, get_data_quality_report_dir,
)

# 数据仓库模块
from src.warehouse.dimension_builder import build_all_dimensions
from src.warehouse.fact_builder import build_fact_table
from src.warehouse.database_loader import (
    get_connection, load_warehouse, export_to_csv,
)
from src.warehouse.wide_table_builder import (
    build_wide_table, export_wide_table, capture_wide_table_preview,
)
from src.warehouse.er_diagram import (
    generate_er_diagram_png, generate_er_diagram_mermaid,
)

logger = get_logger()


# ============================================================
# 路径配置
# ============================================================

def _get_stage3_paths() -> Dict[str, Path]:
    """获取 Stage 3 各输出路径

    返回
    ----
    dict
        包含各输出目录和文件路径的字典:
        - processed_data: 清洗后数据文件路径
        - warehouse_dir: 数据仓库输出根目录
        - db_path: SQLite 数据库路径
        - wide_csv_path: 宽表 CSV 路径
        - wide_preview_path: 宽表预览图像路径
        - er_diagram_path: ER 图 PNG 路径
        - er_mermaid_path: ER 图 Mermaid 路径
        - validation_report_path: 验证报告 Excel 路径
        - data_dict_path: 数据字典文档路径
        - design_doc_path: 设计说明文档路径
    """
    root = get_project_root()

    warehouse_dir = root / 'data' / 'warehouse'
    db_path = warehouse_dir / 'database' / 'product_warehouse.db'
    marts_dir = warehouse_dir / 'marts'
    reports_dir = get_reports_dir()
    figures_dir = get_figures_dir()

    return {
        'processed_data': get_processed_data_dir() / 'cleaned_product_data.csv',
        'warehouse_dir': warehouse_dir,
        'db_path': db_path,
        'wide_csv_path': marts_dir / 'product_analysis_wide_table.csv',
        'wide_preview_path': figures_dir / 'wide_table_preview.png',
        'er_diagram_path': figures_dir / 'er_diagram_star_schema.png',
        'er_mermaid_path': reports_dir / 'er_diagram_star_schema.md',
        'validation_report_path': reports_dir / 'data_quality' / 'warehouse_validation_report.xlsx',
        'data_dict_path': root / 'docs' / '数据字典.md',
        'design_doc_path': root / 'docs' / '系统设计说明.md',
    }


# ============================================================
# 辅助函数
# ============================================================

def _build_dim_maps(dims: dict, result: dict) -> dict:
    """从维度构建结果中提取映射字典

    参数
    ----
    dims : dict
        维度表字典
    result : dict
        build_all_dimensions 返回的完整结果

    返回
    ----
    dict
        映射字典，包含所有维度键映射
    """
    dim_maps = {
        'product_key_map': result.get('product_key_map', {}),
    }

    # 品类映射
    dim_category = dims.get('dim_category')
    if dim_category is not None:
        dim_maps['category_key_map'] = {
            row['category_name']: row['category_key']
            for _, row in dim_category.iterrows()
            if row['category_key'] > 0
        }

    # 商家映射
    dim_merchant = dims.get('dim_merchant')
    if dim_merchant is not None:
        dim_maps['merchant_key_map'] = {
            row['merchant_name']: row['merchant_key']
            for _, row in dim_merchant.iterrows()
            if row['merchant_key'] > 0
        }

    # 来源映射
    dim_source = dims.get('dim_source')
    if dim_source is not None:
        dim_maps['source_key_map'] = {
            row['source_sheet']: row['source_key']
            for _, row in dim_source.iterrows()
            if row['source_key'] > 0
        }

    # 库存状态映射
    dim_stock_status = dims.get('dim_stock_status')
    if dim_stock_status is not None:
        dim_maps['stock_status_key_map'] = {
            row['stock_status']: row['stock_status_key']
            for _, row in dim_stock_status.iterrows()
            if row['stock_status_key'] > 0
        }

    # 折扣类型映射
    dim_discount_type = dims.get('dim_discount_type')
    if dim_discount_type is not None:
        dim_maps['discount_type_key_map'] = {
            row['discount_type']: row['discount_type_key']
            for _, row in dim_discount_type.iterrows()
            if row['discount_type_key'] > 0
        }

    return dim_maps


def _build_fk_map() -> Dict[str, str]:
    """构建外键映射字典

    返回
    ----
    dict
        外键列名 -> 维度表名 的映射
    """
    return {
        'product_key': 'dim_product',
        'category_key': 'dim_category',
        'merchant_key': 'dim_merchant',
        'source_key': 'dim_source',
        'price_level_key': 'dim_price_level',
        'stock_status_key': 'dim_stock_status',
        'discount_type_key': 'dim_discount_type',
    }


def _build_fk_columns() -> list:
    """获取所有外键列名列表"""
    return list(_build_fk_map().keys())


def _generate_design_doc(output_path: Path) -> None:
    """生成系统设计说明文档（追加模式）"""
    content = """
## 第三阶段：数据仓库构建

### 星型模式设计

- **中心事实表**: `fact_product_promotion` - 存储商品促销事实和度量值
- **维度表**:
  - `dim_product` - 商品维度（含自然键）
  - `dim_category` - 品类维度
  - `dim_merchant` - 商家维度
  - `dim_source` - 来源维度
  - `dim_price_level` - 价格水平维度
  - `dim_stock_status` - 库存状态维度
  - `dim_discount_type` - 折扣类型维度

### 宽表设计

- 将事实表与所有维度表 LEFT JOIN 构建分析宽表
- 包含 23 个分析常用字段
- 用于后续数据挖掘和可视化

### ETL 流程

1. 读取清洗后数据
2. 构建维度表
3. 构建事实表
4. 加载至 SQLite 数据库
5. 导出 CSV
6. 构建宽表
"""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'a', encoding='utf-8') as f:
        f.write(content)
    logger.info(f"设计说明已追加至: {output_path}")


# ============================================================
# 核心编排函数
# ============================================================

def run_stage3(input_path: Optional[Path] = None,
               validate: bool = False) -> Dict[str, Any]:
    """运行第三阶段：数据仓库构建

    执行完整的数据仓库构建流程:
    1. 读取清洗后的数据
    2. 构建所有维度表
    3. 构建事实表
    4. 加载到 SQLite 数据库并导出 CSV
    5. 构建分析宽表
    6. 生成 ER 图
    7. 生成验证报告（可选）
    8. 生成数据字典和设计说明

    参数
    ----
    input_path : Path, optional
        清洗后数据文件路径，默认为 processed/cleaned_product_data.csv
    validate : bool
        是否执行全面验证并生成验证报告

    返回
    ----
    dict
        构建结果摘要，包含:
        - success: 是否成功
        - dims_built: 构建的维度表数量
        - fact_rows: 事实表行数
        - wide_rows: 宽表行数
        - db_loaded: 是否成功加载到数据库
        - er_diagram_generated: ER 图是否已生成
        - validation_passed: 验证是否通过（仅 validate=True 时）
        - paths: 各输出文件路径
        - errors: 错误信息列表
    """
    start_time = time.time()
    paths = _get_stage3_paths()
    errors = []

    logger.info("=" * 60)
    logger.info("  第三阶段：数据仓库构建")
    logger.info("=" * 60)

    # --- Step 1: 读取清洗后数据 ---
    logger.info("\n[Step 1/8] 读取清洗后数据...")
    if input_path is None:
        input_path = paths['processed_data']

    input_path = Path(input_path)
    if not input_path.exists():
        msg = f"清洗后数据文件不存在: {input_path}"
        logger.error(msg)
        return {
            'success': False,
            'errors': [msg],
        }

    df = pd.read_csv(input_path)
    logger.info(f"已读取 {len(df)} 行, {len(df.columns)} 列 来自: {input_path}")

    # --- Step 2: 构建维度表 ---
    logger.info("\n[Step 2/8] 构建维度表...")
    build_result = build_all_dimensions(df)

    # 提取维度表
    dims = {
        'dim_product': build_result.get('dim_product', pd.DataFrame()),
        'dim_category': build_result.get('dim_category', pd.DataFrame()),
        'dim_merchant': build_result.get('dim_merchant', pd.DataFrame()),
        'dim_source': build_result.get('dim_source', pd.DataFrame()),
        'dim_price_level': build_result.get('dim_price_level', pd.DataFrame()),
        'dim_stock_status': build_result.get('dim_stock_status', pd.DataFrame()),
        'dim_discount_type': build_result.get('dim_discount_type', pd.DataFrame()),
    }

    dims_built = sum(1 for d in dims.values() if not d.empty)
    for name, dim_df in dims.items():
        logger.info(f"  {name}: {len(dim_df)} 行")
    logger.info(f"维度表构建完成: {dims_built}/7")

    # --- Step 3: 构建事实表 ---
    logger.info("\n[Step 3/8] 构建事实表...")
    dim_maps = _build_dim_maps(dims, build_result)
    fact = build_fact_table(df, dims, dim_maps)
    logger.info(f"事实表构建完成: {len(fact)} 行, {len(fact.columns)} 列")

    # --- Step 4: 加载到数据库 ---
    logger.info("\n[Step 4/8] 加载数据到 SQLite 数据库...")
    dim_names = [
        'dim_product', 'dim_category', 'dim_merchant', 'dim_source',
        'dim_price_level', 'dim_stock_status', 'dim_discount_type',
    ]
    output_dir = paths['warehouse_dir']
    db_path = paths['db_path']

    try:
        conn = get_connection(str(db_path))
        load_result = load_warehouse(conn, dims, fact, dim_names, output_dir)
        conn.close()
        db_loaded = load_result.get('success', False)
        logger.info(f"数据库加载 {'成功' if db_loaded else '失败'}")
        if load_result.get('row_count_discrepancies'):
            logger.warning(f"行数差异: {load_result['row_count_discrepancies']}")
    except Exception as e:
        db_loaded = False
        errors.append(f"数据库加载失败: {e}")
        logger.error(f"数据库加载失败: {e}")

    # --- Step 5: 构建宽表 ---
    logger.info("\n[Step 5/8] 构建分析宽表...")
    try:
        wide = build_wide_table(fact, dims)
        export_wide_table(wide, paths['wide_csv_path'])
        capture_wide_table_preview(wide, paths['wide_preview_path'])
        wide_rows = len(wide)
        logger.info(f"宽表构建完成: {wide_rows} 行, {len(wide.columns)} 列")
    except Exception as e:
        wide = pd.DataFrame()
        wide_rows = 0
        errors.append(f"宽表构建失败: {e}")
        logger.error(f"宽表构建失败: {e}")

    # --- Step 6: 生成 ER 图 ---
    logger.info("\n[Step 6/8] 生成 ER 图...")
    try:
        generate_er_diagram_png(paths['er_diagram_path'])
        generate_er_diagram_mermaid(paths['er_mermaid_path'])
        er_diagram_generated = True
    except Exception as e:
        er_diagram_generated = False
        errors.append(f"ER 图生成失败: {e}")
        logger.error(f"ER 图生成失败: {e}")

    # --- Step 7: 验证报告 ---
    validation_passed = None
    if validate:
        logger.info("\n[Step 7/8] 生成验证报告...")
        try:
            from src.warehouse.warehouse_validator import generate_validation_report

            fk_map = _build_fk_map()
            fk_columns = _build_fk_columns()

            generate_validation_report(
                dims=dims,
                fact=fact,
                wide=wide,
                fk_map=fk_map,
                fk_columns=fk_columns,
                output_path=paths['validation_report_path'],
            )

            # 检查验证是否通过
            from src.warehouse.warehouse_validator import (
                validate_primary_keys, validate_foreign_keys,
                validate_stock_status_distribution,
                validate_category_source_consistency,
            )
            pk_results = validate_primary_keys(dims, fact)
            fk_results = validate_foreign_keys(fact, dims, fk_map)
            ss_result = validate_stock_status_distribution(fact)
            
            # 品类-来源一致性检查
            logger.info("生成品类来源一致性报告...")
            cat_result = validate_category_source_consistency(df)
            cat_report_path = Path(output_dir) / 'warehouse' / '品类来源一致性报告.xlsx'
            cat_report_path.parent.mkdir(parents=True, exist_ok=True)
            if cat_result.get('inconsistent_details'):
                cat_detail = pd.DataFrame(cat_result['inconsistent_details'])
            else:
                cat_detail = pd.DataFrame(columns=['品类', 'source_sheet'])
            with pd.ExcelWriter(str(cat_report_path), engine='openpyxl') as writer:
                pd.DataFrame([{
                    'total_records': cat_result['total_records'],
                    'consistent_count': cat_result['consistent_count'],
                    'inconsistent_count': cat_result['inconsistent_count'],
                    'consistent_percentage': cat_result['consistent_percentage'],
                    'conclusion': cat_result['conclusion'],
                }]).to_excel(writer, sheet_name='summary', index=False)
                cat_detail.to_excel(writer, sheet_name='inconsistent_records', index=False)
            logger.info(f"品类来源一致性报告: {cat_report_path}")

            pk_passed = all(r.get('passed', False) for r in pk_results)
            fk_passed = all(r.get('passed', False) for r in fk_results)
            ss_passed = ss_result.get('passed', False)
            validation_passed = pk_passed and fk_passed and ss_passed

            logger.info(f"验证结果: 主键={'OK' if pk_passed else 'FAIL'}, "
                         f"外键={'OK' if fk_passed else 'FAIL'}, "
                         f"库存分布={'OK' if ss_passed else 'FAIL'}")
        except Exception as e:
            errors.append(f"验证报告生成失败: {e}")
            logger.error(f"验证报告生成失败: {e}")
    else:
        logger.info("\n[Step 7/8] 跳过验证（使用 --validate 启用）")

    # --- Step 8: 生成数据字典和设计说明 ---
    logger.info("\n[Step 8/8] 生成文档...")
    try:
        _generate_design_doc(paths['design_doc_path'])
    except Exception as e:
        errors.append(f"文档生成失败: {e}")
        logger.warning(f"文档生成失败: {e}")

    # --- 汇总 ---
    elapsed = time.time() - start_time
    success = len(errors) == 0

    summary = {
        'success': success,
        'dims_built': dims_built,
        'fact_rows': len(fact),
        'wide_rows': wide_rows,
        'db_loaded': db_loaded,
        'er_diagram_generated': er_diagram_generated,
        'validation_passed': validation_passed,
        'elapsed_seconds': round(elapsed, 2),
        'paths': {k: str(v) for k, v in paths.items()},
        'errors': errors,
    }

    logger.info("\n" + "=" * 60)
    logger.info("  第三阶段构建完成！")
    logger.info(f"  耗时: {elapsed:.2f} 秒")
    logger.info(f"  维度表: {dims_built}/7")
    logger.info(f"  事实表: {len(fact)} 行")
    logger.info(f"  宽表: {wide_rows} 行")
    logger.info(f"  数据库加载: {'OK' if db_loaded else 'FAIL'}")
    logger.info(f"  ER 图: {'OK' if er_diagram_generated else 'FAIL'}")
    if validation_passed is not None:
        logger.info(f"  验证: {'PASS' if validation_passed else 'FAIL'}")
    if errors:
        logger.warning(f"  错误: {len(errors)} 个")
        for e in errors:
            logger.warning(f"    - {e}")
    logger.info("=" * 60)

    return summary


# ============================================================
# 命令行入口
# ============================================================

def main():
    """命令行入口函数"""
    validate = '--validate' in sys.argv

    # 设置文件日志
    log_dir = get_project_root() / 'reports' / 'cleaning_logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    setup_logger('keshe', log_file=str(log_dir / 'stage3_build.log'))

    summary = run_stage3(validate=validate)

    # 输出摘要
    print("\n" + "=" * 50)
    print("构建摘要")
    print("=" * 50)
    print(f"  状态: {'成功' if summary['success'] else '部分失败'}")
    print(f"  维度表: {summary['dims_built']}/7")
    print(f"  事实表: {summary['fact_rows']} 行")
    print(f"  宽表: {summary['wide_rows']} 行")
    print(f"  数据库: {'已加载' if summary['db_loaded'] else '失败'}")
    print(f"  ER 图: {'已生成' if summary['er_diagram_generated'] else '失败'}")
    print(f"  耗时: {summary['elapsed_seconds']} 秒")
    if summary['validation_passed'] is not None:
        print(f"  验证: {'通过' if summary['validation_passed'] else '失败'}")

    if summary['errors']:
        print(f"\n  错误 ({len(summary['errors'])}):")
        for e in summary['errors']:
            print(f"    - {e}")

    # 验证失败时返回非零退出码
    if validate and summary.get('validation_passed') is False:
        sys.exit(1)
    if not summary['success']:
        sys.exit(1)


if __name__ == '__main__':
    main()
