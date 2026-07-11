"""
数据仓库建表脚本
使用 SQLite 作为数据仓库存储引擎
"""

import sqlite3
from pathlib import Path
from .schema import ALL_TABLES


DB_PATH = Path(__file__).parents[2] / 'data' / 'warehouse' / 'database' / 'product_warehouse.db'


def get_connection(db_path: str = None) -> sqlite3.Connection:
    """获取数据库连接"""
    if db_path is None:
        db_path = str(DB_PATH)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def create_all_tables(conn: sqlite3.Connection = None):
    """创建所有数据仓库表"""
    if conn is None:
        conn = get_connection()
    cursor = conn.cursor()
    for table_sql in ALL_TABLES:
        cursor.execute(table_sql)
    conn.commit()
    print("所有表创建成功！")


if __name__ == '__main__':
    conn = get_connection()
    create_all_tables(conn)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print(f"已创建的表: {[t[0] for t in tables]}")
    conn.close()
