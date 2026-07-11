"""
数据仓库单元测试
"""

import pytest
import pandas as pd
from pathlib import Path
import sys
import sqlite3

sys.path.append(str(Path(__file__).parents[1]))
from src.warehouse.schema import ALL_TABLES


class TestWarehouseSchema:
    def test_all_tables_defined(self):
        """验证所有表都有建表SQL"""
        assert len(ALL_TABLES) >= 7  # 至少7张表

    def test_sql_executable(self):
        """验证建表SQL可执行"""
        conn = sqlite3.connect(':memory:')
        conn.execute("PRAGMA foreign_keys = ON;")
        # ALL_TABLES 现在是 dict，值才是 SQL 语句
        for sql in ALL_TABLES.values():
            cursor = conn.execute(sql)
            assert cursor is not None
        conn.close()

    def test_tables_created(self):
        """验证表创建成功"""
        conn = sqlite3.connect(':memory:')
        conn.execute("PRAGMA foreign_keys = ON;")
        for sql in ALL_TABLES.values():
            conn.execute(sql)
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        assert 'fact_product_promotion' in tables
        assert 'dim_product' in tables
        assert 'dim_merchant' in tables
        assert 'dim_category' in tables
        assert 'dim_source' in tables
        assert 'dim_price_level' in tables
        assert 'dim_stock_status' in tables
        assert 'dim_discount_type' in tables
        conn.close()
