"""
ETL - 数据加载模块
将维度表和事实表加载到数据仓库(SQLite)并导出CSV
"""

import sqlite3
import pandas as pd
from pathlib import Path
from src.warehouse.schema import ALL_TABLES


def create_warehouse_tables(conn: sqlite3.Connection):
    """创建数据仓库表"""
    cursor = conn.cursor()
    for table_sql in ALL_TABLES:
        cursor.execute(table_sql)
    conn.commit()


def load_to_warehouse(dims: dict, fact: pd.DataFrame, db_path: str, logger=None):
    """将数据加载到数据仓库"""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON;")

    # 创建表
    create_warehouse_tables(conn)

    # 加载维度表
    dim_name_map = {
        'dim_product': 'dim_product',
        'dim_brand': 'dim_brand',
        'dim_category': 'dim_category',
        'dim_price_level': 'dim_price_level',
    }

    for dim_key, table_name in dim_name_map.items():
        if dim_key in dims:
            dims[dim_key].to_sql(table_name, conn, if_exists='replace', index=False)
            count = len(dims[dim_key])
            print(f"  加载维度表 {table_name}: {count} 条")
            if logger:
                logger.log('load', f'加载维度表 {table_name}', 0, count, '')

    # 加载事实表
    fact.to_sql('fact_product', conn, if_exists='replace', index=False)
    print(f"  加载事实表 fact_product: {len(fact)} 条")
    if logger:
        logger.log('load', '加载事实表 fact_product', 0, len(fact), '')

    conn.commit()
    conn.close()
    print(f"  数据仓库已保存至: {db_path}")

    # 导出CSV
    base_dir = db_path.parents[1]
    for dim_key, table_name in dim_name_map.items():
        if dim_key in dims:
            csv_path = base_dir / 'dimensions' / f'{table_name}.csv'
            csv_path.parent.mkdir(parents=True, exist_ok=True)
            dims[dim_key].to_csv(csv_path, index=False, encoding='utf-8-sig')

    fact_csv = base_dir / 'facts' / 'fact_product.csv'
    fact_csv.parent.mkdir(parents=True, exist_ok=True)
    fact.to_csv(fact_csv, index=False, encoding='utf-8-sig')
    print(f"  CSV文件已导出至: {base_dir / 'dimensions' / '...'} 和 {fact_csv}")
