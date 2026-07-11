"""
数据准备模块（第四阶段）
- 加载宽表数据
- 检测建模数据质量
- 特征工程与预处理
- 生成建模数据报告
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List

from src.utils.logger import get_logger
from src.utils.path_utils import get_project_root, get_reports_dir, ensure_dir

logger = get_logger()

# 默认数值特征列
DEFAULT_NUMERIC_FEATURES = [
    'market_price',
    'promotion_price',
    'source_discount_rate',
    'calculated_discount_rate',
    'discount_amount',
    'price_reduction_rate',
    'stock_quantity',
]


def load_wide_table(path: Optional[str] = None) -> pd.DataFrame:
    """加载分析宽表 CSV 数据

    从指定路径或默认路径读取宽表数据，使用 UTF-8-SIG 编码。

    Args:
        path: CSV 文件路径，为 None 时使用默认路径

    Returns:
        包含宽表数据的 DataFrame
    """
    if path is None:
        path = str(get_project_root() / 'data' / 'warehouse' / 'marts' / 'product_analysis_wide_table.csv')

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"宽表文件不存在: {path}")

    df = pd.read_csv(path, encoding='utf-8-sig', low_memory=False)
    logger.info(f"已加载宽表: {len(df)} 行, {len(df.columns)} 列 来自: {path}")
    return df


def check_modeling_data(df: pd.DataFrame) -> Dict[str, Any]:
    """生成数据建模可行性分析报告

    检查数据集的基本信息、缺失值分布、列类型、唯一值数量等，
    评估是否适合进行后续建模。

    Args:
        df: 输入 DataFrame

    Returns:
        包含数据概况信息的字典:
        - row_count: 行数
        - col_count: 列数
        - missing_summary: 各列缺失值数量
        - dtypes: 各列数据类型
        - nunique: 各列唯一值数量
        - numeric_cols: 数值列列表
        - categorical_cols: 类别列列表
        - memory_usage: 内存占用（MB）
    """
    logger.info("开始检查建模数据...")

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()

    missing_summary = df.isnull().sum().to_dict()
    missing_pct = (df.isnull().sum() / len(df) * 100).round(2).to_dict()

    report = {
        'row_count': len(df),
        'col_count': len(df.columns),
        'memory_usage_mb': round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
        'numeric_cols': numeric_cols,
        'categorical_cols': categorical_cols,
        'missing_summary': missing_summary,
        'missing_percentage': missing_pct,
        'dtypes': {col: str(dtype) for col, dtype in df.dtypes.items()},
        'nunique': {col: int(df[col].nunique()) for col in df.columns},
    }

    logger.info(f"行数: {report['row_count']}, 列数: {report['col_count']}")
    logger.info(f"数值列: {len(numeric_cols)}, 类别列: {len(categorical_cols)}")
    logger.info(f"内存占用: {report['memory_usage_mb']} MB")

    return report


def _derive_quality_issue_count(df: pd.DataFrame) -> pd.Series:
    """从 data_quality_flag 派生质量问题计数

    将 data_quality_flag 按 '|' 分割，统计非空部分数量。

    Args:
        df: 输入 DataFrame

    Returns:
        质量问题计数的 Series
    """
    flag = df['data_quality_flag']
    # 处理 NaN 和空值
    flag = flag.fillna('').astype(str)
    count = flag.apply(lambda x: len([p for p in x.split('|') if p.strip()]))
    return count


def prepare_features(
    df: pd.DataFrame,
    config: Optional[Dict[str, Any]] = None
) -> Tuple[Optional[pd.DataFrame], Optional[pd.Series], Dict[str, Any]]:
    """特征工程与预处理

    选择特征列、处理缺失值、派生新特征、可选缩放。
    支持两种模式:
    - Option A: 删除 stock_quantity，使用 6 个数值特征
    - Option B: 保留 stock_quantity + 添加 stock_missing_flag，使用 7+1 个特征

    Args:
        df: 输入 DataFrame
        config: 配置字典，支持:
            - option: 'A' 或 'B'，默认 'A'
            - scale: 是否标准化，默认 False
            - handle_missing: 缺失值处理方式，'drop', 'median', 默认 'median'

    Returns:
        (X, y, feature_info) 元组:
        - X: 特征 DataFrame（可能为 None 如果无法构建）
        - y: 目标 Series（可能为 None 如果未设置）
        - feature_info: 特征信息字典
    """
    if config is None:
        config = {}

    option = config.get('option', 'A')
    scale = config.get('scale', False)
    handle_missing = config.get('handle_missing', 'median')

    logger.info(f"准备特征 (Option {option})...")

    # 派生 quality_issue_count
    df = df.copy()
    df['quality_issue_count'] = _derive_quality_issue_count(df)

    feature_info = {
        'option': option,
        'derived_features': ['quality_issue_count'],
        'numeric_features': [],
        'dropped_features': [],
        'missing_handling': handle_missing,
    }

    # 基础数值特征
    base_features = [
        'market_price',
        'promotion_price',
        'source_discount_rate',
        'calculated_discount_rate',
        'discount_amount',
        'price_reduction_rate',
    ]

    numeric_features = list(base_features)

    if option == 'A':
        # Option A: 不包含 stock_quantity
        feature_info['dropped_features'].append('stock_quantity')
        feature_info['dropped_reason'] = '库存数据缺失严重（仅1243/8891非空）'
    else:
        # Option B: 包含 stock_quantity + stock_missing_flag
        numeric_features.append('stock_quantity')
        df['stock_missing_flag'] = df['stock_quantity'].isna().astype(int)
        feature_info['derived_features'].append('stock_missing_flag')

    # 添加 quality_issue_count
    numeric_features.append('quality_issue_count')
    feature_info['numeric_features'] = numeric_features

    # 检查列是否存在
    available_features = [c for c in numeric_features if c in df.columns]
    missing_cols = [c for c in numeric_features if c not in df.columns]
    if missing_cols:
        logger.warning(f"下列特征列不存在: {missing_cols}")
        numeric_features = available_features

    X = df[numeric_features].copy()

    # 处理缺失值
    missing_before = X.isnull().sum().sum()
    if missing_before > 0:
        logger.info(f"缺失值数量（处理前）: {missing_before}")

        if handle_missing == 'drop':
            X = X.dropna()
            logger.info(f"删除缺失值后剩余: {len(X)} 行")
        elif handle_missing == 'median':
            for col in X.columns:
                if X[col].isnull().any():
                    median_val = X[col].median()
                    X[col] = X[col].fillna(median_val)
                    logger.info(f"  列 '{col}' 缺失值以中位数 {median_val:.4f} 填充")

    feature_info['missing_filled'] = missing_before > 0
    feature_info['missing_count_before'] = int(missing_before)
    feature_info['final_row_count'] = len(X)
    feature_info['final_feature_count'] = X.shape[1]

    logger.info(f"最终特征矩阵: {X.shape[0]} 行 x {X.shape[1]} 列")
    logger.info(f"特征列: {list(X.columns)}")

    # 暂不生成目标变量（聚类无监督）
    y = None

    return X, y, feature_info


def generate_modeling_report(
    df: pd.DataFrame,
    X_info: Dict[str, Any],
    output_path: Optional[str] = None
) -> None:
    """生成建模数据报告并保存为 Excel

    包含数据概况、特征信息、缺失值统计等。

    Args:
        df: 原始宽表 DataFrame
        X_info: prepare_features 返回的特征信息字典
        output_path: 输出 Excel 路径，为 None 时保存到默认位置
    """
    if output_path is None:
        output_dir = ensure_dir(get_reports_dir() / 'data_quality')
        output_path = str(output_dir / 'modeling_data_report.xlsx')

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Sheet 1: 数据概况
    overview = pd.DataFrame([{
        '总行数': len(df),
        '总列数': len(df.columns),
        '数值列数': len(df.select_dtypes(include=[np.number]).columns),
        '类别列数': len(df.select_dtypes(include=['object', 'category']).columns),
        '内存占用_MB': round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
        '特征选项': X_info.get('option', 'N/A'),
        '最终特征数': X_info.get('final_feature_count', 0),
        '最终行数': X_info.get('final_row_count', 0),
        '填充缺失值': X_info.get('missing_filled', False),
        '填充前缺失数': X_info.get('missing_count_before', 0),
    }])

    # Sheet 2: 每列信息
    col_info_rows = []
    for col in df.columns:
        col_info_rows.append({
            '列名': col,
            '数据类型': str(df[col].dtype),
            '非空数量': int(df[col].notna().sum()),
            '空值数量': int(df[col].isna().sum()),
            '空值比率': round(df[col].isna().sum() / len(df) * 100, 2),
            '唯一值数量': int(df[col].nunique()),
        })
    col_info = pd.DataFrame(col_info_rows)

    # Sheet 3: 特征信息
    feature_info_rows = []
    for col in X_info.get('numeric_features', []):
        if col in df.columns:
            feature_info_rows.append({
                '特征列': col,
                '均值': round(df[col].mean(), 4) if df[col].dtype.kind in 'fc' else 'N/A',
                '标准差': round(df[col].std(), 4) if df[col].dtype.kind in 'fc' else 'N/A',
                '最小值': round(df[col].min(), 4) if df[col].dtype.kind in 'fc' else 'N/A',
                '25%': round(df[col].quantile(0.25), 4) if df[col].dtype.kind in 'fc' else 'N/A',
                '50%': round(df[col].median(), 4) if df[col].dtype.kind in 'fc' else 'N/A',
                '75%': round(df[col].quantile(0.75), 4) if df[col].dtype.kind in 'fc' else 'N/A',
                '最大值': round(df[col].max(), 4) if df[col].dtype.kind in 'fc' else 'N/A',
            })
    feature_stats = pd.DataFrame(feature_info_rows)

    with pd.ExcelWriter(str(output_path), engine='openpyxl') as writer:
        overview.to_excel(writer, sheet_name='数据概况', index=False)
        col_info.to_excel(writer, sheet_name='列信息', index=False)
        feature_stats.to_excel(writer, sheet_name='特征统计', index=False)

    logger.info(f"建模数据报告已保存: {output_path}")
