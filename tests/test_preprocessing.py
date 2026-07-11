"""
数据预处理单元测试（第一阶段）
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parents[1]))
from src.data_preprocessing.data_profiling import check_raw_file, analyze_dataframe
from src.utils.path_utils import get_raw_data_file


class TestDataProfiling:
    def test_check_raw_file(self):
        info = check_raw_file()
        assert info['exists'] is True
        assert info['extension'] == '.xls'
        assert info['size_mb'] > 0

    def test_analyze_dataframe(self):
        df = pd.DataFrame({'a': [1, 2, None], 'b': ['x', 'y', 'z']})
        profile = analyze_dataframe(df)
        assert profile['row_count'] == 3
        assert profile['col_count'] == 2
        assert profile['missing_count']['a'] == 1
