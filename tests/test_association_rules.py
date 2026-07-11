"""关联规则测试"""
import pytest
import pandas as pd
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))
from src.mining.association_rules import (
    prepare_transaction_data, find_frequent_itemsets, generate_rules, filter_rules
)

WIDE_TABLE = Path(__file__).parent.parent / 'data' / 'warehouse' / 'marts' / 'product_analysis_wide_table.csv'

class TestAssociationRules:
    @classmethod
    def setup_class(cls):
        cls.df = pd.read_csv(str(WIDE_TABLE), encoding='utf-8-sig', low_memory=False)
        cls.cat_cols = ['category_name', 'price_level_name', 'discount_type', 'stock_status', 'discount_consistency_flag']
        cls.available = [c for c in cls.cat_cols if c in cls.df.columns]
    
    def test_prepare_transaction(self):
        encoded = prepare_transaction_data(self.df, self.available)
        assert encoded.shape[0] == len(self.df)
    
    def test_frequent_itemsets(self):
        encoded = prepare_transaction_data(self.df, self.available)
        itemsets = find_frequent_itemsets(encoded, min_support=0.05)
        assert len(itemsets) > 0
    
    def test_rules_support_confidence_range(self):
        encoded = prepare_transaction_data(self.df, self.available)
        itemsets = find_frequent_itemsets(encoded, min_support=0.02)
        if len(itemsets) > 0:
            rules = generate_rules(itemsets, min_confidence=0.5, min_lift=1.0)
            if len(rules) > 0:
                filtered = filter_rules(rules)
                assert (filtered['support'] >= 0).all() and (filtered['support'] <= 1).all()
                assert (filtered['confidence'] >= 0).all() and (filtered['confidence'] <= 1).all()
                assert (filtered['lift'] > 0).all()
