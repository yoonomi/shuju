"""
ETL流程单元测试（第二阶段变换）
"""

import pytest
import pandas as pd
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parents[1]))
from src.etl.extract import extract_data
from src.warehouse.dimension_builder import build_dim_product


class TestETL:
    def test_extract(self):
        data_path = Path(__file__).parents[1] / 'data' / 'raw' / 'pconlinebest20141111list.xls'
        raw_df = extract_data(str(data_path))
        assert len(raw_df) > 0
        assert '品类' in raw_df.columns

    def test_dim_product(self):
        df = pd.DataFrame({
            '商品名称': ['A', 'B', 'A'],
            '商家名称': ['商家1', '商家2', '商家1'],
            'Unnamed:_9': ['url1', 'url2', 'url1'],
            '商品链接': ['立即购买', '立即购买', '立即购买'],
            '推荐理由': ['好', '优', '好'],
        })
        dim, key_map = build_dim_product(df)
        assert len(dim) >= 2  # 含未知成员
        assert 'product_name' in dim.columns
        assert 'product_natural_key' in dim.columns
