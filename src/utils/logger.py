"""
日志工具模块
- 提供统一的日志记录功能
- 支持同时输出到控制台和文件
"""

import logging
import sys
from pathlib import Path
from typing import Optional


def setup_logger(
    name: str = 'keshe',
    log_file: Optional[str] = None,
    level: int = logging.INFO,
    console: bool = True
) -> logging.Logger:
    """
    设置并返回一个配置好的日志记录器。
    
    Args:
        name: 日志记录器名称
        log_file: 日志文件路径（可选）
        level: 日志级别
        console: 是否同时输出到控制台
        
    Returns:
        logging.Logger: 配置好的日志记录器
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # 清除已有的处理器，避免重复
    logger.handlers.clear()

    # 定义日志格式
    formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 控制台输出
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # 文件输出
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(str(log_path), encoding='utf-8')
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


# 默认日志记录器
_default_logger: Optional[logging.Logger] = None


def get_logger() -> logging.Logger:
    """
    获取默认日志记录器。如果尚未初始化，则创建一个仅控制台输出的记录器。
    
    Returns:
        logging.Logger: 默认日志记录器
    """
    global _default_logger
    if _default_logger is None:
        _default_logger = setup_logger('keshe')
    return _default_logger
