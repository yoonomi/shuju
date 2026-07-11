"""
ETL - 数据转换模块
应用第二阶段的清洗流程
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parents[1]))
from src.data_preprocessing.data_cleaning import run_stage2


def transform_data(logger=None) -> dict:
    """
    执行第二阶段清洗流程（别名，保持API兼容）。
    
    实际清洗逻辑委托给 data_cleaning.run_stage2。
    
    Returns:
        dict: 清洗结果
    """
    return run_stage2()
