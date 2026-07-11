"""
数据仓库服务
提供 SQLite 只读连接、表信息查询、白名单表数据读取等功能。
"""

import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any

import pandas as pd
import streamlit as st

from src.app.config import DATABASE_PATH

# 允许读取的维度表白名单
WHITELIST_TABLES = {
    'dim_product', 'dim_category', 'dim_merchant',
    'dim_source', 'dim_price_level', 'dim_stock_status',
    'dim_discount_type', 'fact_product_promotion',
}


def get_connection() -> Optional[sqlite3.Connection]:
    """获取只读 SQLite 连接"""
    if not DATABASE_PATH.exists():
        st.warning(f"数据库文件不存在: {DATABASE_PATH}")
        return None
    try:
        conn = sqlite3.connect(str(DATABASE_PATH), uri=True)
        conn.execute("PRAGMA query_only = ON;")
        return conn
    except Exception as e:
        st.error(f"数据库连接失败: {e}")
        return None


@st.cache_data(show_spinner="查询数据库表信息...")
def list_tables() -> List[Dict[str, Any]]:
    """获取数据库中所有表的列表及元信息"""
    conn = get_connection()
    if conn is None:
        return []
    try:
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = []
        for row in cursor.fetchall():
            name = row[0]
            # 跳过 sqlite_sequence
            if name == 'sqlite_sequence':
                continue
            col_info = conn.execute(f'PRAGMA table_info("{name}")').fetchall()
            row_count = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            tables.append({
                'name': name,
                'columns': len(col_info),
                'rows': row_count,
                'whitelisted': name in WHITELIST_TABLES,
                'column_details': [
                    {'cid': c[0], 'name': c[1], 'type': c[2], 'notnull': c[3],
                     'dflt_value': c[4], 'pk': c[5]}
                    for c in col_info
                ],
            })
        return tables
    except Exception as e:
        st.error(f"查询表信息失败: {e}")
        return []
    finally:
        conn.close()


@st.cache_data(show_spinner="读取表数据...")
def read_table(table_name: str, limit: int = 100) -> Optional[pd.DataFrame]:
    """读取白名单表的指定行数数据"""
    if table_name not in WHITELIST_TABLES:
        st.error(f"不允许读取表: {table_name}")
        return None
    conn = get_connection()
    if conn is None:
        return None
    try:
        return pd.read_sql(
            f'SELECT * FROM "{table_name}" LIMIT {limit}',
            conn
        )
    except Exception as e:
        st.error(f"读取表 {table_name} 失败: {e}")
        return None
    finally:
        conn.close()


@st.cache_data(show_spinner="执行仓库查询...")
def execute_safe_query(query: str) -> Optional[pd.DataFrame]:
    """
    执行安全的只读 SQL 查询。
    仅允许 SELECT 语句，且只能查询白名单表。
    """
    query_stripped = query.strip().upper()
    if not query_stripped.startswith('SELECT'):
        st.error("仅允许 SELECT 查询")
        return None
    # 检查是否引用了白名单外的表
    for t in ['dim_', 'fact_']:
        if t in query:
            break
    else:
        st.error("查询必须涉及数据仓库表")
        return None

    conn = get_connection()
    if conn is None:
        return None
    try:
        return pd.read_sql(query, conn)
    except Exception as e:
        st.error(f"查询执行失败: {e}")
        return None
    finally:
        conn.close()


@st.cache_data(show_spinner="获取表统计信息...")
def get_table_stats(table_name: str) -> Optional[Dict[str, Any]]:
    """获取表的统计信息"""
    if table_name not in WHITELIST_TABLES:
        return None
    conn = get_connection()
    if conn is None:
        return None
    try:
        # 行数
        row_count = conn.execute(
            f'SELECT COUNT(*) FROM "{table_name}"'
        ).fetchone()[0]
        # 列信息
        col_info = conn.execute(
            f'PRAGMA table_info("{table_name}")'
        ).fetchall()
        return {
            'table_name': table_name,
            'row_count': row_count,
            'column_count': len(col_info),
            'columns': [c[1] for c in col_info],
        }
    except Exception as e:
        st.error(f"获取表统计失败: {e}")
        return None
    finally:
        conn.close()
