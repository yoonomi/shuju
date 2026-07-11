"""
数据库加载模块
=========================================
负责将维度表和事实表加载到 SQLite 数据库，
并提供 CSV 导出功能，支持完整的数据仓库加载流水线。
"""

import sqlite3
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Any
from . import schema


# ============================================================
# 数据库连接
# ============================================================

def get_connection(db_path: str = None) -> sqlite3.Connection:
    """获取 SQLite 数据库连接

    创建到 SQLite 数据库的连接，并启用外键约束。

    参数
    ----
    db_path : str, optional
        数据库文件路径，默认为 None（使用 schema 模块默认路径）

    返回
    ----
    sqlite3.Connection
        SQLite 数据库连接对象
    """
    if db_path is not None:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


# ============================================================
# 建表与删表
# ============================================================

def create_warehouse_tables(conn: sqlite3.Connection, schema_module) -> None:
    """创建数据仓库所有表及索引

    先删除已存在的表（DROP IF EXISTS），再执行所有 CREATE TABLE
    和 CREATE INDEX 语句，确保幂等性。整个操作在事务中执行，
    出错时自动回滚。

    参数
    ----
    conn : sqlite3.Connection
        数据库连接
    schema_module : module
        schema 模块，需包含 ALL_TABLES（dict）和 ALL_INDEXES（list）
    """
    cursor = conn.cursor()
    try:
        # 删除已有表（逆序避免外键冲突）
        for table_name in reversed(list(schema_module.ALL_TABLES.keys())):
            cursor.execute(f"DROP TABLE IF EXISTS {table_name};")

        # 创建所有表
        for table_name, create_sql in schema_module.ALL_TABLES.items():
            cursor.execute(create_sql)

        # 创建所有索引
        for index_sql in schema_module.ALL_INDEXES:
            cursor.execute(index_sql)

        conn.commit()
    except Exception as e:
        conn.rollback()
        raise RuntimeError(f"创建数据仓库表失败: {e}") from e


def drop_all_tables(conn: sqlite3.Connection) -> None:
    """删除所有数据仓库表

    按外键依赖的逆序依次删除所有表，用于完全重建。
    顺序: fact_product_promotion -> dim_discount_type -> dim_stock_status
        -> dim_price_level -> dim_source -> dim_merchant
        -> dim_category -> dim_product

    参数
    ----
    conn : sqlite3.Connection
        数据库连接
    """
    tables = [
        'fact_product_promotion',
        'dim_discount_type',
        'dim_stock_status',
        'dim_price_level',
        'dim_source',
        'dim_merchant',
        'dim_category',
        'dim_product',
    ]
    cursor = conn.cursor()
    for table in tables:
        cursor.execute(f"DROP TABLE IF EXISTS {table};")
    conn.commit()


# ============================================================
# 数据加载
# ============================================================

def load_dimension_to_db(conn: sqlite3.Connection, table_name: str,
                         df: pd.DataFrame) -> int:
    """加载维度表到 SQLite 数据库

    将维度 DataFrame 写入指定的 SQLite 表中，使用 if_exists='replace'
    以确保幂等性。

    参数
    ----
    conn : sqlite3.Connection
        数据库连接
    table_name : str
        目标表名（如 'dim_product'）
    df : pd.DataFrame
        要写入的维度数据

    返回
    ----
    int
        写入的行数
    """
    df.to_sql(table_name, conn, if_exists='replace', index=False)
    return len(df)


def load_fact_to_db(conn: sqlite3.Connection, table_name: str,
                    df: pd.DataFrame) -> int:
    """加载事实表到 SQLite 数据库

    将事实 DataFrame 写入指定的 SQLite 表中，使用 if_exists='replace'
    以确保幂等性。

    参数
    ----
    conn : sqlite3.Connection
        数据库连接
    table_name : str
        目标表名（如 'fact_product_promotion'）
    df : pd.DataFrame
        要写入的事实数据

    返回
    ----
    int
        写入的行数
    """
    df.to_sql(table_name, conn, if_exists='replace', index=False)
    return len(df)


# ============================================================
# CSV 导出
# ============================================================

def export_to_csv(df: pd.DataFrame, output_path: Path) -> None:
    """导出 DataFrame 到 CSV 文件

    使用 UTF-8-SIG 编码（兼容 Excel），不保存行索引，
    自动创建父目录。

    参数
    ----
    df : pd.DataFrame
        要导出的数据
    output_path : Path
        CSV 输出文件路径
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding='utf-8-sig')


# ============================================================
# 完整加载流水线
# ============================================================

def load_warehouse(conn: sqlite3.Connection, dims: Dict[str, pd.DataFrame],
                   fact: pd.DataFrame, dim_names: List[str],
                   output_dir: Path) -> Dict[str, Any]:
    """完整的数据仓库加载流水线

    按以下步骤执行完整的数据仓库加载:
    1. 创建所有表（先删后建）
    2. 依次加载每个维度表（同时导出 CSV 和写入 SQLite）
    3. 加载事实表（同时导出 CSV 和写入 SQLite）
    4. 验证 CSV 与 SQLite 的行数是否一致
    5. 返回包含各步骤结果的字典

    参数
    ----
    conn : sqlite3.Connection
        数据库连接
    dims : dict
        维度表字典，键为维度名称，值为 DataFrame
    fact : pd.DataFrame
        事实表数据
    dim_names : list of str
        需加载的维度名称列表（按加载顺序）
    output_dir : Path
        输出目录，维度表导出至 {output_dir}/dimensions/，
        事实表导出至 {output_dir}/facts/

    返回
    ----
    dict
        加载结果，包含:
        - 'dimensions_loaded': dict, 各维度表名 -> 行数
        - 'fact_loaded': int, 事实表行数
        - 'csv_paths': dict, 各表名 -> CSV 文件路径
        - 'row_count_discrepancies': dict, 行数差异（如有）
        - 'success': bool, 是否全部成功
    """
    output_dir = Path(output_dir)
    dim_out = output_dir / 'dimensions'
    fact_out = output_dir / 'facts'

    # Step 1: 创建表
    create_warehouse_tables(conn, schema)

    # Step 2: 加载维度表
    dims_loaded = {}
    csv_paths = {}

    for name in dim_names:
        df = dims.get(name)
        if df is None or df.empty:
            dims_loaded[name] = 0
            continue

        # CSV 导出
        csv_path = dim_out / f"{name}.csv"
        export_to_csv(df, csv_path)
        csv_paths[name] = str(csv_path)

        # SQLite 加载
        row_count = load_dimension_to_db(conn, name, df)
        dims_loaded[name] = row_count

    # Step 3: 加载事实表
    fact_csv_path = fact_out / 'fact_product_promotion.csv'
    export_to_csv(fact, fact_csv_path)
    csv_paths['fact_product_promotion'] = str(fact_csv_path)
    fact_loaded = load_fact_to_db(conn, 'fact_product_promotion', fact)

    # Step 4: 验证行数
    expected_counts = dict(dims_loaded)
    expected_counts['fact_product_promotion'] = fact_loaded
    discrepancies = verify_row_counts(conn, expected_counts)

    success = len(discrepancies) == 0

    return {
        'dimensions_loaded': dims_loaded,
        'fact_loaded': fact_loaded,
        'csv_paths': csv_paths,
        'row_count_discrepancies': discrepancies,
        'success': success,
    }


# ============================================================
# 验证
# ============================================================

def verify_row_counts(conn: sqlite3.Connection,
                      expected_counts: Dict[str, int]) -> Dict[str, int]:
    """验证 SQLite 中各表的行数是否符合预期

    查询 SQLite 中每个表的实际行数，与期望值对比，
    返回存在差异的表及其差异。

    参数
    ----
    conn : sqlite3.Connection
        数据库连接
    expected_counts : dict
        期望行数字典，键为表名，值为期望行数

    返回
    ----
    dict
        行数差异字典，键为表名，值为实际行数与期望行数的差值；
        若全部一致则返回空字典
    """
    cursor = conn.cursor()
    discrepancies = {}

    for table_name, expected in expected_counts.items():
        cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
        actual = cursor.fetchone()[0]
        if actual != expected:
            discrepancies[table_name] = actual - expected

    return discrepancies
