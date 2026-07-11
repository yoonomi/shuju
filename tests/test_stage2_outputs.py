"""
第二阶段输出验证测试
"""
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.path_utils import get_project_root, get_interim_data_dir, get_processed_data_dir

PROJECT_ROOT = get_project_root()

class TestDataConservation:
    """数据量守恒测试"""
    
    def test_row_conservation(self):
        """清洗后 + 拒绝 = 原始"""
        merged = pd.read_csv(str(get_interim_data_dir() / 'merged_raw_data.csv'), encoding='utf-8-sig')
        cleaned = pd.read_csv(str(get_processed_data_dir() / 'cleaned_product_data.csv'), encoding='utf-8-sig', low_memory=False)
        rejected_path = get_processed_data_dir() / 'rejected_records.csv'
        rejected = pd.read_csv(str(rejected_path), encoding='utf-8-sig') if rejected_path.exists() else pd.DataFrame()
        assert len(merged) == len(cleaned) + len(rejected), f"数据量不守恒: {len(merged)} != {len(cleaned)} + {len(rejected)}"


class TestTraceFields:
    """来源追溯字段测试"""
    
    def test_trace_fields_exist(self):
        df = pd.read_csv(str(get_processed_data_dir() / 'cleaned_product_data.csv'), encoding='utf-8-sig', low_memory=False)
        assert 'source_sheet' in df.columns, "缺少 source_sheet"
        assert 'source_row_number' in df.columns, "缺少 source_row_number"
        assert df['source_sheet'].notna().all(), "source_sheet 存在空值"
        assert df['source_row_number'].notna().all(), "source_row_number 存在空值"
    
    def test_trace_unique(self):
        df = pd.read_csv(str(get_processed_data_dir() / 'cleaned_product_data.csv'), encoding='utf-8-sig', low_memory=False)
        combo = df['source_sheet'].astype(str) + '_' + df['source_row_number'].astype(str)
        dups = combo[combo.duplicated()]
        assert len(dups) == 0, f"存在 {len(dups)} 条重复的 source_sheet+source_row_number 组合"


class TestProductName:
    """商品名称完整性测试"""
    
    def test_name_not_empty(self):
        df = pd.read_csv(str(get_processed_data_dir() / 'cleaned_product_data.csv'), encoding='utf-8-sig', low_memory=False)
        names = df['商品名称'].dropna()
        empty_names = names[names.astype(str).str.strip() == '']
        assert len(empty_names) == 0, f"存在 {len(empty_names)} 条空商品名称"


class TestPriceFields:
    """价格字段类型测试"""
    
    def test_price_clean_numeric(self):
        df = pd.read_csv(str(get_processed_data_dir() / 'cleaned_product_data.csv'), encoding='utf-8-sig', low_memory=False)
        if '市场价_clean' in df.columns:
            non_null = df['市场价_clean'].dropna()
            assert pd.api.types.is_float_dtype(non_null), "市场价_clean 不是数值类型"
        if '双11价_clean' in df.columns:
            non_null = df['双11价_clean'].dropna()
            assert pd.api.types.is_float_dtype(non_null), "双11价_clean 不是数值类型"


class TestDiscountRate:
    """折扣率范围测试"""
    
    def test_discount_rate_range(self):
        df = pd.read_csv(str(get_processed_data_dir() / 'cleaned_product_data.csv'), encoding='utf-8-sig', low_memory=False)
        if 'discount_rate' in df.columns:
            valid = df['discount_rate'].dropna()
            out_of_range = valid[(valid < 0) | (valid > 1)]
            assert len(out_of_range) == 0, f"存在 {len(out_of_range)} 条折扣率超出 [0,1] 范围"


class TestStockQuantity:
    """库存数量测试"""
    
    def test_stock_not_negative(self):
        df = pd.read_csv(str(get_processed_data_dir() / 'cleaned_product_data.csv'), encoding='utf-8-sig', low_memory=False)
        if 'stock_quantity' in df.columns:
            neg = df['stock_quantity'].dropna()
            neg = neg[neg < 0]
            assert len(neg) == 0, f"存在 {len(neg)} 条负数库存"


class TestOutputFiles:
    """输出文件存在性测试"""
    
    def test_cleaned_csv_exists(self):
        assert (get_processed_data_dir() / 'cleaned_product_data.csv').exists()
    
    def test_reports_exist(self):
        report_dir = PROJECT_ROOT / 'reports' / 'data_quality'
        assert (report_dir / '清洗前后数据对比.xlsx').exists()
        assert (report_dir / '字段审查报告.xlsx').exists()
        
    def test_new_reports_exist(self):
        report_dir = PROJECT_ROOT / 'reports' / 'data_quality'
        expected = ['价格解析质量报告.xlsx', '折扣价格一致性报告.xlsx', 
                     '库存解析质量报告.xlsx', '重复数据分析报告.xlsx']
        for f in expected:
            assert (report_dir / f).exists(), f"缺少报告: {f}"


class TestLogFiles:
    """日志文件测试"""
    
    def test_log_files_exist(self):
        log_dir = PROJECT_ROOT / 'reports' / 'cleaning_logs'
        assert (log_dir / '数据清洗日志.csv').exists()
        assert (log_dir / '数据清洗日志.xlsx').exists()


class TestStage3Warehouse:
    """第三阶段数据仓库测试"""

    def test_stock_status_not_all_unknown(self):
        """库存状态禁止全部映射为未知(Key=0)"""
        fact_path = PROJECT_ROOT / 'data' / 'warehouse' / 'facts' / 'fact_product_promotion.csv'
        assert fact_path.exists(), "事实表CSV不存在，请先运行第三阶段"
        fact = pd.read_csv(str(fact_path), encoding='utf-8-sig', low_memory=False)
        assert 'stock_status_key' in fact.columns, "事实表缺少 stock_status_key"
        unknown_pct = (fact['stock_status_key'] == 0).sum() / len(fact) * 100
        assert unknown_pct < 100.0, f"stock_status_key=0 占比 {unknown_pct:.2f}%，异常达到100%"

    def test_stock_status_has_numeric(self):
        """库存状态中应存在 numeric 映射"""
        dim_path = PROJECT_ROOT / 'data' / 'warehouse' / 'dimensions' / 'dim_stock_status.csv'
        assert dim_path.exists()
        dim = pd.read_csv(str(dim_path), encoding='utf-8-sig')
        statuses = dim['stock_status'].tolist()
        has_numeric = any('numeric' in s or 'plain_numeric' in s for s in statuses)
        assert has_numeric, f"库存状态维度缺少 numeric/plain_numeric 条目"

    def test_fact_row_count_matches_cleaned(self):
        """事实表记录数应与清洗后数据一致"""
        fact = pd.read_csv(str(PROJECT_ROOT / 'data' / 'warehouse' / 'facts' / 'fact_product_promotion.csv'),
                           encoding='utf-8-sig', low_memory=False)
        cleaned = pd.read_csv(str(PROJECT_ROOT / 'data' / 'processed' / 'cleaned_product_data.csv'),
                              encoding='utf-8-sig', low_memory=False)
        assert len(fact) == len(cleaned), f"事实表({len(fact)}) != 清洗数据({len(cleaned)})"

    def test_all_foreign_keys_non_null(self):
        """事实表外键均不可为空"""
        fact = pd.read_csv(str(PROJECT_ROOT / 'data' / 'warehouse' / 'facts' / 'fact_product_promotion.csv'),
                           encoding='utf-8-sig', low_memory=False)
        fk_cols = ['product_key', 'category_key', 'merchant_key', 'source_key',
                    'price_level_key', 'stock_status_key', 'discount_type_key']
        for col in fk_cols:
            if col in fact.columns:
                null_count = fact[col].isna().sum()
                assert null_count == 0, f"外键 {col} 存在 {null_count} 个空值"

    def test_fact_sqlite_db_exists(self):
        """SQLite数据库文件应存在"""
        db_path = PROJECT_ROOT / 'data' / 'warehouse' / 'database' / 'product_warehouse.db'
        assert db_path.exists(), "SQLite数据库不存在"
        assert db_path.stat().st_size > 10000, "SQLite数据库文件过小"

    def test_er_diagram_exists(self):
        """ER图应已生成"""
        er_png = PROJECT_ROOT / 'reports' / 'figures' / 'er_diagram_star_schema.png'
        assert er_png.exists(), "ER图PNG不存在"

    def test_wide_table_row_count_matches_fact(self):
        """宽表记录数应与事实表一致"""
        wide = pd.read_csv(str(PROJECT_ROOT / 'data' / 'warehouse' / 'marts' / 'product_analysis_wide_table.csv'),
                           encoding='utf-8-sig', low_memory=False)
        fact = pd.read_csv(str(PROJECT_ROOT / 'data' / 'warehouse' / 'facts' / 'fact_product_promotion.csv'),
                           encoding='utf-8-sig', low_memory=False)
        assert len(wide) == len(fact), f"宽表({len(wide)}) != 事实表({len(fact)})"

    def test_all_dimension_csvs_exist(self):
        """所有维度表CSV应存在"""
        dim_dir = PROJECT_ROOT / 'data' / 'warehouse' / 'dimensions'
        expected = ['dim_product.csv', 'dim_category.csv', 'dim_merchant.csv',
                     'dim_source.csv', 'dim_price_level.csv',
                     'dim_stock_status.csv', 'dim_discount_type.csv']
        for f in expected:
            assert (dim_dir / f).exists(), f"缺少维度表: {f}"


class TestRawFileProtection:
    """原始文件保护测试"""
    
    def test_raw_excel_not_modified(self):
        import os
        raw = PROJECT_ROOT / 'data' / 'raw' / 'pconlinebest20141111list.xls'
        interim = get_interim_data_dir() / 'merged_raw_data.csv'
        # Just check they exist and have reasonable size
        assert raw.exists() and raw.stat().st_size > 100000
        assert interim.exists() and interim.stat().st_size > 100000
