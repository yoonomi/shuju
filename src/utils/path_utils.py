"""
路径工具模块
- 提供项目根目录解析
- 统一管理项目中各类路径的生成
- 自动创建必要的输出目录
"""

from pathlib import Path
from typing import Union


def get_project_root() -> Path:
    """
    获取项目根目录。
    根据当前文件位置向上定位，确保不依赖硬编码路径。
    
    Returns:
        Path: 项目根目录的 Path 对象
    """
    # 当前文件在 src/utils/path_utils.py，向上3级到项目根目录
    return Path(__file__).resolve().parents[2]


def get_raw_data_dir() -> Path:
    """获取原始数据目录路径"""
    return get_project_root() / 'data' / 'raw'


def get_interim_data_dir() -> Path:
    """获取中间数据目录路径"""
    path = get_project_root() / 'data' / 'interim'
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_processed_data_dir() -> Path:
    """获取处理后数据目录路径"""
    path = get_project_root() / 'data' / 'processed'
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_reports_dir() -> Path:
    """获取报告目录路径"""
    return get_project_root() / 'reports'


def get_data_quality_report_dir() -> Path:
    """获取数据质量报告目录路径，自动创建"""
    path = get_reports_dir() / 'data_quality'
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_cleaning_log_dir() -> Path:
    """获取清洗日志目录路径，自动创建"""
    path = get_reports_dir() / 'cleaning_logs'
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_figures_dir() -> Path:
    """获取图表输出目录路径，自动创建"""
    path = get_reports_dir() / 'figures'
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_raw_data_file() -> Path:
    """
    获取原始数据文件路径。
    
    Returns:
        Path: 原始Excel文件的绝对路径
    """
    return get_raw_data_dir() / 'pconlinebest20141111list.xls'


def ensure_dir(path: Union[str, Path]) -> Path:
    """
    确保目录存在，不存在则自动创建。
    
    Args:
        path: 目录路径
        
    Returns:
        Path: 确保存在后的目录路径
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path
