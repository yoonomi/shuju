"""
ETL - 数据抽取模块
从原始Excel文件读取数据
"""

import pandas as pd
from pathlib import Path


def extract_data(file_path: str) -> pd.DataFrame:
    """从Excel文件抽取原始数据"""
    df = pd.read_excel(file_path, header=1)
    df = df.dropna(axis=1, how='all')
    print(f"  抽取完成: {len(df)} 条记录, {len(df.columns)} 个字段")
    return df
