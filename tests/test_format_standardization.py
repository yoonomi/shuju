"""
格式标准化模块单元测试
"""
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))
from src.data_preprocessing.format_standardization import (
    clean_text_field, parse_price_value, clean_price_field,
    parse_discount_value, parse_stock_value, validate_discount_consistency
)


class TestPriceParsing:
    def test_plain_numeric(self):
        val, status, rule = parse_price_value("1299")
        assert val == 1299.0
        assert status == 'success'
        assert rule == 'plain_numeric'

    def test_currency_symbol(self):
        val, status, rule = parse_price_value("￥99")
        assert val == 99.0

    def test_comma_separator(self):
        val, status, rule = parse_price_value("1,299")
        assert val == 1299.0
        assert rule == 'comma_removed'

    def test_unit_removed(self):
        val, status, rule = parse_price_value("99元")
        assert val == 99.0

    def test_noisy_number(self):
        val, status, rule = parse_price_value("??99")
        assert val == 99.0
        assert status == 'warning'

    def test_range_price(self):
        val, status, rule = parse_price_value("99-199")
        assert pd.isna(val)
        assert status == 'warning'
        assert rule == 'range_price'

    def test_promotion_expression(self):
        val, status, rule = parse_price_value("满300减50")
        assert pd.isna(val)
        assert rule == 'promotion_expression'

    def test_deposit_price(self):
        val, status, rule = parse_price_value("定金99")
        assert pd.isna(val)
        assert rule == 'deposit_price'

    def test_unparseable(self):
        val, status, rule = parse_price_value("惊喜价")
        assert pd.isna(val)
        assert status == 'failure'

    def test_nan(self):
        val, status, rule = parse_price_value(np.nan)
        assert pd.isna(val)
        assert status == 'missing'


class TestStockParsing:
    def test_numeric(self):
        qty, status, rule = parse_stock_value("16000")
        assert qty == 16000.0
        assert status == 'numeric'

    def test_in_stock(self):
        qty, status, rule = parse_stock_value("有货")
        assert pd.isna(qty)
        assert status == 'in_stock'

    def test_out_of_stock(self):
        qty, status, rule = parse_stock_value("无货")
        assert status == 'out_of_stock'

    def test_dash(self):
        qty, status, rule = parse_stock_value("-")
        assert status == 'unknown'

    def test_missing(self):
        qty, status, rule = parse_stock_value(np.nan)
        assert status == 'original_missing'


class TestDiscountParsing:
    def test_percentage(self):
        rate, dtype = parse_discount_value("25.6%")
        assert abs(rate - 0.256) < 0.001
        assert dtype == 'percentage'

    def test_chinese_discount(self):
        rate, dtype = parse_discount_value("8折")
        assert rate == 0.8

    def test_text_only(self):
        rate, dtype = parse_discount_value("惊喜折扣")
        assert pd.isna(rate)
        assert dtype == 'text_only'

    def test_no_discount(self):
        rate, dtype = parse_discount_value("无折扣")
        assert rate == 1.0


class TestDiscountConsistency:
    def test_consistent(self):
        df = pd.DataFrame({
            '市场价_clean': [100.0, 200.0],
            '双11价_clean': [50.0, 150.0],
            'discount_rate': [0.5, 0.25],
        })
        result, stats = validate_discount_consistency(
            df,
            market_price_col='市场价_clean',
            promotion_price_col='双11价_clean',
            discount_rate_col='discount_rate',
            tolerance=0.02
        )
        assert 'calculated_discount_rate' in result.columns
        assert 'discount_consistency_flag' in result.columns
        
    def test_price_higher(self):
        df = pd.DataFrame({
            '市场价_clean': [100.0],
            '双11价_clean': [150.0],
            'discount_rate': [0.5],
        })
        result, stats = validate_discount_consistency(
            df,
            market_price_col='市场价_clean',
            promotion_price_col='双11价_clean',
            discount_rate_col='discount_rate'
        )
        assert result['discount_consistency_flag'].iloc[0] == 'invalid_price_relation'
