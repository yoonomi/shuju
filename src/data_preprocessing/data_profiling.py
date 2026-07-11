"""
数据探索与质量评估模块（第一阶段）

功能：
1. 检查原始 Excel 文件是否存在、大小、扩展名
2. 获取全部 Sheet 名称及基本信息
3. 读取单个 Sheet 并分析其结构
4. 标准化字段名称
5. 比较不同 Sheet 的字段差异
6. 合并多个 Sheet
7. 生成原始数据概览 Excel 报告
8. 导出字段名称映射文件

注意事项：
- 本阶段不执行数据删除、缺失值填充或异常值处理
- 原始文件只读，不覆盖或修改
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any
import logging
import traceback

from src.utils.path_utils import (
    get_raw_data_file, get_data_quality_report_dir,
    get_interim_data_dir, ensure_dir
)
from src.utils.logger import get_logger

# 获取日志记录器
logger = get_logger()

# ──────────────────────────────────────────────────
# 一、原始文件检查
# ──────────────────────────────────────────────────


def check_raw_file(file_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    检查原始数据文件是否存在、大小、扩展名等信息。
    
    Args:
        file_path: 原始文件路径，默认为标准路径
        
    Returns:
        dict: 包含文件信息的字典：
            - exists: 文件是否存在
            - path: 文件绝对路径
            - size_bytes: 文件大小（字节）
            - size_mb: 文件大小（MB）
            - extension: 文件扩展名
            - is_valid: 是否满足基本要求
        
    Raises:
        FileNotFoundError: 文件不存在时抛出
    """
    if file_path is None:
        file_path = get_raw_data_file()
    
    file_path = Path(file_path).resolve()
    result = {
        'path': str(file_path),
        'exists': file_path.exists(),
        'extension': file_path.suffix.lower(),
        'size_bytes': 0,
        'size_mb': 0.0,
        'is_valid': False,
    }
    
    if not file_path.exists():
        logger.error(f"原始文件不存在: {file_path}")
        raise FileNotFoundError(f"原始数据文件不存在: {file_path}")
    
    # 获取文件大小
    stat = file_path.stat()
    result['size_bytes'] = stat.st_size
    result['size_mb'] = round(stat.st_size / (1024 * 1024), 2)
    
    # 检查扩展名
    valid_extensions = ['.xls', '.xlsx']
    if result['extension'] not in valid_extensions:
        logger.warning(f"文件扩展名 {result['extension']} 不是标准Excel格式，将尝试读取")
    
    result['is_valid'] = True
    logger.info(f"文件检查通过: {file_path.name} ({result['size_mb']} MB)")
    return result


# ──────────────────────────────────────────────────
# 二、Excel Sheet 信息获取
# ──────────────────────────────────────────────────


def get_excel_sheet_info(file_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    获取 Excel 文件的所有 Sheet 名称和基本信息。
    
    自动检测 Excel 引擎（xlrd 用于 .xls, openpyxl 用于 .xlsx）。
    
    Args:
        file_path: 原始文件路径
        
    Returns:
        dict: 包含 'sheet_names'（列表）和 'sheets'（每个Sheet的详细信息）
        
    Raises:
        ValueError: 文件读取失败或Sheet为空时
    """
    if file_path is None:
        file_path = get_raw_data_file()
    
    file_path = Path(file_path)
    logger.info(f"正在读取Excel文件: {file_path.name}")
    
    try:
        # 根据扩展名选择引擎
        engine = 'xlrd' if file_path.suffix.lower() == '.xls' else None
        xls = pd.ExcelFile(str(file_path), engine=engine)
        sheet_names = xls.sheet_names
        logger.info(f"发现 {len(sheet_names)} 个Sheet: {sheet_names}")
    except Exception as e:
        logger.error(f"读取Excel文件失败: {e}")
        raise ValueError(f"无法读取Excel文件 {file_path}: {e}")
    
    sheet_info_list = []
    for name in sheet_names:
        try:
            # 先读取全部数据（不设header）以确定结构
            df_raw = pd.read_excel(xls, sheet_name=name, header=None)
            info = {
                'sheet_name': name,
                'raw_rows': len(df_raw),
                'raw_columns': df_raw.shape[1],
                'is_empty': len(df_raw) == 0,
            }
            sheet_info_list.append(info)
            
            if len(df_raw) == 0:
                logger.warning(f"Sheet '{name}' 为空")
                
        except Exception as e:
            logger.error(f"读取Sheet '{name}' 失败: {e}")
            sheet_info_list.append({
                'sheet_name': name,
                'error': str(e),
                'raw_rows': 0,
                'raw_columns': 0,
                'is_empty': True,
            })
    
    return {
        'sheet_names': sheet_names,
        'sheet_count': len(sheet_names),
        'sheets': sheet_info_list,
    }


# ──────────────────────────────────────────────────
# 三、读取单个 Sheet 为 DataFrame
# ──────────────────────────────────────────────────


def read_sheet_dataframe(
    file_path: Path,
    sheet_name: str,
    header_row: int = 1,
) -> pd.DataFrame:
    """
    读取指定 Sheet 并返回 DataFrame。
    
    默认使用第2行（索引1）作为表头，自动丢弃全空列。
    
    Args:
        file_path: Excel文件路径
        sheet_name: Sheet名称
        header_row: 表头行号（0-based），默认1（第2行）
        
    Returns:
        pd.DataFrame: 读取后的数据
        
    Raises:
        ValueError: 读取失败或DataFrame为空时
    """
    file_path = Path(file_path)
    logger.info(f"读取Sheet '{sheet_name}' (header_row={header_row})")
    
    try:
        engine = 'xlrd' if file_path.suffix.lower() == '.xls' else None
        df = pd.read_excel(
            str(file_path),
            sheet_name=sheet_name,
            header=header_row,
            engine=engine,
        )
        # 丢弃全空列
        df = df.dropna(axis=1, how='all')
        
        if df.empty:
            logger.warning(f"Sheet '{sheet_name}' 读取后为空DataFrame")
        
        return df
        
    except Exception as e:
        logger.error(f"读取Sheet '{sheet_name}' 失败: {e}")
        raise ValueError(f"读取Sheet '{sheet_name}' 失败: {e}")


# ──────────────────────────────────────────────────
# 四、分析单个 DataFrame
# ──────────────────────────────────────────────────


def analyze_dataframe(df: pd.DataFrame, sheet_name: str = 'unknown') -> Dict[str, Any]:
    """
    分析单个 DataFrame 的结构信息。
    
    Args:
        df: 待分析的 DataFrame
        sheet_name: Sheet 名称（用于标识）
        
    Returns:
        dict: 包含以下键的分析结果：
            - sheet_name: Sheet名称
            - row_count: 行数
            - col_count: 列数
            - columns: 字段名称列表
            - dtypes: 字段数据类型字典
            - missing_count: 各字段缺失值数量
            - missing_rate: 各字段缺失值比率
            - total_missing: 总缺失值数
            - duplicate_count: 完全重复记录数
            - unique_counts: 各字段唯一值数量
        
    Raises:
        ValueError: 传入空DataFrame时抛出
    """
    if df is None or df.empty:
        logger.warning(f"收到空DataFrame (sheet={sheet_name})")
        return {
            'sheet_name': sheet_name,
            'row_count': 0,
            'col_count': 0,
            'columns': [],
            'dtypes': {},
            'missing_count': {},
            'missing_rate': {},
            'total_missing': 0,
            'duplicate_count': 0,
            'unique_counts': {},
            'is_empty': True,
        }
    
    # 处理重复列名的情况（列名重复时pandas会自动添加后缀）
    if len(df.columns) != len(set(df.columns)):
        logger.warning(f"Sheet '{sheet_name}' 存在重复列名，已自动处理")
    
    result = {
        'sheet_name': sheet_name,
        'row_count': len(df),
        'col_count': len(df.columns),
        'columns': list(df.columns),
        'dtypes': {str(col): str(dtype) for col, dtype in df.dtypes.items()},
        'missing_count': df.isnull().sum().to_dict(),
        'missing_rate': (df.isnull().sum() / len(df) * 100).round(2).to_dict(),
        'total_missing': int(df.isnull().sum().sum()),
        'duplicate_count': int(df.duplicated().sum()),
        'unique_counts': {str(col): int(df[col].nunique()) for col in df.columns},
        'is_empty': False,
    }
    
    logger.info(
        f"Sheet '{sheet_name}': {result['row_count']}行 x {result['col_count']}列, "
        f"缺失值{result['total_missing']}个, 重复{result['duplicate_count']}条"
    )
    return result


# ──────────────────────────────────────────────────
# 五、字段名称标准化
# ──────────────────────────────────────────────────


def standardize_column_names(columns: List[str], sheet_name: str = 'unknown') -> Tuple[List[str], List[Dict]]:
    """
    对字段名称进行基础标准化处理。
    
    规则：
    1. 去除首尾空格
    2. 将连续空格替换为单个下划线
    3. 去除换行符、制表符和不可见字符
    
    Args:
        columns: 原始字段名称列表
        sheet_name: Sheet名称（用于记录映射）
        
    Returns:
        tuple: (标准化后的字段名称列表, 字段映射记录列表)
            - 映射记录包含: original_column, standardized_column, sheet_name, change_reason
    """
    import re
    
    mapping_records = []
    standardized = []
    
    for col in columns:
        original = str(col)
        new_name = original
        
        # 规则1: 去除首尾空格
        new_name = new_name.strip()
        
        # 规则2: 去除换行符、制表符和不可见字符
        new_name = re.sub(r'[\n\r\t\v\f\x00-\x1f\x7f]', '', new_name)
        
        # 规则3: 将连续空格替换为单个下划线
        new_name = re.sub(r' +', '_', new_name)
        
        # 规则4: 如果末尾还有下划线，去除
        new_name = new_name.rstrip('_')
        
        if new_name != original:
            mapping_records.append({
                'original_column': original,
                'standardized_column': new_name,
                'sheet_name': sheet_name,
                'change_reason': '去除空格/特殊字符/连续空格替换为下划线',
            })
            logger.info(f"  字段名标准化: '{original}' -> '{new_name}'")
        
        standardized.append(new_name)
    
    return standardized, mapping_records


# ──────────────────────────────────────────────────
# 六、比较不同 Sheet 的字段
# ──────────────────────────────────────────────────


def compare_sheet_fields(sheets_data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """
    比较多个 Sheet 的字段是否一致，输出字段差异。
    
    Args:
        sheets_data: { sheet_name: DataFrame } 字典
        
    Returns:
        dict: 比较结果，包含：
            - all_identical: 所有Sheet字段是否完全一致
            - common_fields: 所有Sheet共有的字段
            - all_fields: 所有出现过的字段
            - differences: 各Sheet的字段差异详情
    """
    if not sheets_data:
        return {'all_identical': True, 'common_fields': [], 'all_fields': [], 'differences': {}}
    
    sheet_names = list(sheets_data.keys())
    all_fields_set = set()
    sheet_fields = {}
    
    for name, df in sheets_data.items():
        fields = set(str(col) for col in df.columns)
        sheet_fields[name] = fields
        all_fields_set.update(fields)
    
    all_fields = sorted(all_fields_set)
    common_fields = sorted(set.intersection(*sheet_fields.values()) if sheet_fields else set())
    
    # 检查是否完全一致
    field_sets = list(sheet_fields.values())
    all_identical = all(fs == field_sets[0] for fs in field_sets) if field_sets else True
    
    # 详细差异
    differences = {}
    for name, fields in sheet_fields.items():
        missing = sorted(all_fields_set - fields)
        extra = sorted(fields - set(common_fields))
        diff = {
            'missing_fields': missing,
            'extra_fields': extra,
        }
        if missing or extra:
            differences[name] = diff
    
    result = {
        'all_identical': all_identical,
        'common_fields': common_fields,
        'all_fields': all_fields,
        'sheet_count': len(sheet_names),
        'differences': differences,
    }
    
    if all_identical:
        logger.info(f"所有 {len(sheet_names)} 个Sheet字段完全一致")
    else:
        logger.warning(f"Sheet间字段不一致，详见differences")
        for name, diff in differences.items():
            if diff['missing_fields']:
                logger.warning(f"  Sheet '{name}' 缺少字段: {diff['missing_fields']}")
    
    return result


# ──────────────────────────────────────────────────
# 七、合并多个 Sheet
# ──────────────────────────────────────────────────


def merge_sheets(
    sheets_data: Dict[str, pd.DataFrame],
    standardized_columns: Dict[str, List[str]],
) -> pd.DataFrame:
    """
    将多个 Sheet 按行合并为一个 DataFrame。
    
    合并规则：
    - 字段名已统一标准化
    - 新增 source_sheet 和 source_row_number 字段
    - 不删除重复数据
    - 不填充缺失值
    - 不对字段值做任何修改
    
    Args:
        sheets_data: { sheet_name: DataFrame } 字典
        standardized_columns: { sheet_name: [标准化列名列表] } 字典
        
    Returns:
        pd.DataFrame: 合并后的DataFrame
        
    Raises:
        ValueError: 输入为空时抛出
    """
    if not sheets_data:
        raise ValueError("没有可合并的Sheet数据")
    
    merged_pieces = []
    total_rows = 0
    
    for sheet_name, df in sheets_data.items():
        if df is None or df.empty:
            logger.warning(f"跳过空Sheet: {sheet_name}")
            continue
        
        # 创建副本，避免修改原始数据
        df_copy = df.copy()
        
        # 应用标准化列名
        if sheet_name in standardized_columns:
            std_cols = standardized_columns[sheet_name]
            if len(std_cols) == len(df_copy.columns):
                df_copy.columns = std_cols
            else:
                logger.warning(
                    f"Sheet '{sheet_name}' 列数({len(df_copy.columns)}) "
                    f"与标准化列数({len(std_cols)})不匹配，跳过列名标准化"
                )
        
        # 记录来源信息
        start_idx = total_rows
        df_copy['source_sheet'] = sheet_name
        # source_row_number: 原始Sheet中的行号（从1开始计，含表头行）
        df_copy['source_row_number'] = range(start_idx + 1, start_idx + len(df_copy) + 1)
        
        merged_pieces.append(df_copy)
        total_rows += len(df_copy)
        logger.info(f"  合并 Sheet '{sheet_name}': {len(df_copy)} 行")
    
    if not merged_pieces:
        raise ValueError("所有Sheet均为空，无法合并")
    
    merged_df = pd.concat(merged_pieces, ignore_index=True, sort=False)
    logger.info(f"合并完成: 共 {len(merged_df)} 行, {len(merged_df.columns)} 列")
    
    return merged_df


# ──────────────────────────────────────────────────
# 八、生成原始数据概览报告
# ──────────────────────────────────────────────────


def generate_overview_report(
    sheet_analyses: List[Dict[str, Any]],
    column_analyses: List[Dict[str, Any]],
    merged_df: pd.DataFrame,
    merged_analysis: Dict[str, Any],
    output_path: Path,
):
    """
    生成原始数据概览 Excel 报告。
    
    报告包含4个工作表：
    1. sheet_summary: 每个Sheet的概要信息
    2. column_summary: 每个字段的详细信息
    3. merged_summary: 合并数据的总览
    4. sample_data: 合并数据的前20行
    
    Args:
        sheet_analyses: 各Sheet的分析结果列表
        column_analyses: 各字段的分析结果列表
        merged_df: 合并后的DataFrame
        merged_analysis: 合并数据的分析结果
        output_path: 输出文件路径
    """
    output_path = Path(output_path)
    ensure_dir(output_path.parent)
    
    logger.info(f"正在生成概览报告: {output_path}")
    
    with pd.ExcelWriter(str(output_path), engine='openpyxl') as writer:
        
        # ── Sheet 1: sheet_summary ──
        sheet_summary_data = []
        for sa in sheet_analyses:
            sheet_summary_data.append({
                'Sheet名称': sa.get('sheet_name', 'unknown'),
                '行数': sa.get('row_count', 0),
                '列数': sa.get('col_count', 0),
                '字段数量': len(sa.get('columns', [])),
                '缺失值总数': sa.get('total_missing', 0),
                '重复记录数': sa.get('duplicate_count', 0),
            })
        df_sheet_summary = pd.DataFrame(sheet_summary_data)
        df_sheet_summary.to_excel(writer, sheet_name='sheet_summary', index=False)
        
        # ── Sheet 2: column_summary ──
        if column_analyses:
            df_column_summary = pd.DataFrame(column_analyses)
            # 确保列顺序
            col_order = ['sheet_name', 'column_name', 'standardized_name',
                         'dtype', 'non_null_count', 'missing_count',
                         'missing_rate', 'unique_count']
            available_cols = [c for c in col_order if c in df_column_summary.columns]
            df_column_summary = df_column_summary[available_cols]
            df_column_summary.to_excel(writer, sheet_name='column_summary', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='column_summary', index=False)
        
        # ── Sheet 3: merged_summary ──
        duplicate_count = int(merged_df.duplicated().sum()) if merged_df is not None and not merged_df.empty else 0
        source_sheets = merged_df['source_sheet'].nunique() if merged_df is not None and 'source_sheet' in merged_df.columns else 0
        total_missing = int(merged_df.isnull().sum().sum()) if merged_df is not None else 0
        
        merged_summary_data = {
            '指标': [
                '合并后总行数',
                '合并后总列数',
                '数据来源Sheet数量',
                '完全重复记录数',
                '缺失值总数',
            ],
            '数值': [
                len(merged_df) if merged_df is not None else 0,
                len(merged_df.columns) if merged_df is not None else 0,
                source_sheets,
                duplicate_count,
                total_missing,
            ],
        }
        df_merged_summary = pd.DataFrame(merged_summary_data)
        df_merged_summary.to_excel(writer, sheet_name='merged_summary', index=False)
        
        # ── Sheet 4: sample_data ──
        if merged_df is not None and not merged_df.empty:
            sample = merged_df.head(20).copy()
            sample.to_excel(writer, sheet_name='sample_data', index=False)
        else:
            pd.DataFrame().to_excel(writer, sheet_name='sample_data', index=False)
    
    logger.info(f"概览报告已生成: {output_path}")


# ──────────────────────────────────────────────────
# 九、导出字段名称映射
# ──────────────────────────────────────────────────


def export_field_mapping(
    mapping_records: List[Dict[str, str]],
    output_path: Path,
):
    """
    将字段名称映射关系保存为 CSV 文件。
    
    Args:
        mapping_records: 字段映射记录列表
        output_path: 输出CSV文件路径
    """
    output_path = Path(output_path)
    ensure_dir(output_path.parent)
    
    if not mapping_records:
        logger.info("没有字段名称变更，映射文件将包含表头信息")
        # 即使没有变更，也生成一个含表头的文件
        pd.DataFrame(columns=[
            'original_column', 'standardized_column',
            'sheet_name', 'change_reason'
        ]).to_csv(str(output_path), index=False, encoding='utf-8-sig')
        logger.info(f"字段名称映射已导出（无变更）: {output_path}")
        return
    
    df_mapping = pd.DataFrame(mapping_records)
    
    # 确保必要的列存在
    required_cols = ['original_column', 'standardized_column', 'sheet_name', 'change_reason']
    for col in required_cols:
        if col not in df_mapping.columns:
            df_mapping[col] = ''
    
    df_mapping = df_mapping[required_cols]
    df_mapping.to_csv(str(output_path), index=False, encoding='utf-8-sig')
    
    logger.info(f"字段名称映射已导出: {output_path} ({len(df_mapping)} 条映射)")


# ──────────────────────────────────────────────────
# 十、第一阶段主流程
# ──────────────────────────────────────────────────


def run_stage1(file_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    执行第一阶段完整流程。
    
    步骤：
    1. 检查原始文件
    2. 获取所有Sheet信息
    3. 读取并分析每个Sheet
    4. 标准化字段名称
    5. 比较Sheet间字段差异
    6. 合并所有Sheet
    7. 导出CSV和报告
    8. 导出字段名称映射
    
    Args:
        file_path: 原始Excel文件路径
        
    Returns:
        dict: 包含所有分析结果的汇总
    """
    if file_path is None:
        file_path = get_raw_data_file()
    
    file_path = Path(file_path)
    logger.info("=" * 60)
    logger.info("开始第一阶段：原始数据探索与质量评估")
    logger.info("=" * 60)
    
    # 步骤1：检查文件
    logger.info("\n[Step 1/8] 检查原始文件...")
    file_info = check_raw_file(file_path)
    
    # 步骤2：获取Sheet信息
    logger.info("\n[Step 2/8] 获取Excel Sheet信息...")
    sheet_info = get_excel_sheet_info(file_path)
    
    # 步骤3：读取并分析每个Sheet
    logger.info("\n[Step 3/8] 读取并分析每个Sheet...")
    sheets_data = {}
    sheet_analyses = []
    column_analyses = []
    all_mapping_records = []
    standardized_columns_map = {}
    
    for s in sheet_info['sheets']:
        sheet_name = s['sheet_name']
        if s.get('is_empty', False):
            logger.warning(f"  跳过空Sheet: {sheet_name}")
            continue
        
        try:
            df = read_sheet_dataframe(file_path, sheet_name, header_row=1)
            sheets_data[sheet_name] = df
            
            # 分析DataFrame
            analysis = analyze_dataframe(df, sheet_name)
            sheet_analyses.append(analysis)
            
            # 标准化字段名称
            std_cols, mapping = standardize_column_names(analysis['columns'], sheet_name)
            standardized_columns_map[sheet_name] = std_cols
            all_mapping_records.extend(mapping)
            
            # 构建column_summary数据（使用标准化后的列名）
            for i, col in enumerate(analysis['columns']):
                std_name = std_cols[i] if i < len(std_cols) else col
                col_analysis = {
                    'sheet_name': sheet_name,
                    'column_name': str(col),
                    'standardized_name': std_name,
                    'dtype': analysis['dtypes'].get(str(col), 'unknown'),
                    'non_null_count': int(len(df) - analysis['missing_count'].get(col, 0)),
                    'missing_count': int(analysis['missing_count'].get(col, 0)),
                    'missing_rate': float(analysis['missing_rate'].get(col, 0)),
                    'unique_count': int(analysis['unique_counts'].get(str(col), 0)),
                }
                column_analyses.append(col_analysis)
                
        except Exception as e:
            logger.error(f"  处理Sheet '{sheet_name}' 失败: {e}")
            logger.debug(traceback.format_exc())
    
    # 步骤4：比较字段差异
    logger.info("\n[Step 4/8] 比较Sheet间字段差异...")
    field_comparison = compare_sheet_fields(sheets_data)
    
    # 步骤5：合并所有Sheet
    logger.info("\n[Step 5/8] 合并所有Sheet...")
    try:
        merged_df = merge_sheets(sheets_data, standardized_columns_map)
        merged_analysis = analyze_dataframe(merged_df, 'merged')
    except ValueError as e:
        logger.error(f"合并失败: {e}")
        merged_df = pd.DataFrame()
        merged_analysis = analyze_dataframe(merged_df, 'merged')
    
    # 步骤6：导出CSV
    logger.info("\n[Step 6/8] 导出合并数据CSV...")
    if merged_df is not None and not merged_df.empty:
        interim_dir = get_interim_data_dir()
        csv_path = interim_dir / 'merged_raw_data.csv'
        merged_df.to_csv(str(csv_path), index=False, encoding='utf-8-sig')
        logger.info(f"合并数据已保存: {csv_path}")
        
        # 验证CSV
        verify_df = pd.read_csv(str(csv_path), encoding='utf-8-sig')
        assert len(verify_df) == len(merged_df), "CSV行数不一致！"
        assert len(verify_df.columns) == len(merged_df.columns), "CSV列数不一致！"
        logger.info(f"CSV验证通过: {len(verify_df)}行 x {len(verify_df.columns)}列")
    else:
        logger.warning("跳过CSV导出：合并数据为空")
    
    # 步骤7：导出字段名称映射
    logger.info("\n[Step 7/8] 导出字段名称映射...")
    mapping_path = get_data_quality_report_dir() / '字段名称映射.csv'
    export_field_mapping(all_mapping_records, mapping_path)
    
    # 步骤8：生成概览报告
    logger.info("\n[Step 8/8] 生成原始数据概览报告...")
    report_path = get_data_quality_report_dir() / '原始数据概览.xlsx'
    generate_overview_report(
        sheet_analyses, column_analyses,
        merged_df, merged_analysis,
        report_path,
    )
    
    logger.info("\n" + "=" * 60)
    logger.info("第一阶段完成！")
    logger.info("=" * 60)
    
    return {
        'file_info': file_info,
        'sheet_info': sheet_info,
        'sheet_analyses': sheet_analyses,
        'field_comparison': field_comparison,
        'column_analyses': column_analyses,
        'merged_df': merged_df,
        'merged_analysis': merged_analysis,
        'mapping_count': len(all_mapping_records),
        'outputs': {
            'merged_csv': str(interim_dir / 'merged_raw_data.csv') if merged_df is not None and not merged_df.empty else None,
            'field_mapping_csv': str(mapping_path),
            'overview_report': str(report_path),
        },
    }


# ──────────────────────────────────────────────────
# 直接运行入口
# ──────────────────────────────────────────────────

if __name__ == '__main__':
    result = run_stage1()
    print(f"\n输出文件:")
    for key, path in result['outputs'].items():
        if path:
            print(f"  {key}: {path}")
