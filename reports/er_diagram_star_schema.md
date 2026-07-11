# 数据仓库星型模式 ER 图
```mermaid
erDiagram
    fact_product_promotion {
        int PK promotion_fact_key (PK)
        int FK product_key (FK)
        int FK category_key (FK)
        int FK merchant_key (FK)
        int FK source_key (FK)
        int FK price_level_key (FK)
        int FK stock_status_key (FK)
        int FK discount_type_key (FK)
        float market_price
        float promotion_price
        float source_discount_rate
        float calculated_discount_rate
        float discount_amount
        float discount_rate_difference
        float price_reduction_rate
        int stock_quantity
        float market_price_parse_status
        float promotion_price_parse_status
        int discount_consistency_flag
        int recommendation_missing_flag
        int data_quality_flag
        string source_row_number
    }
    dim_product {
        int PK product_key (PK)
        int product_natural_key
        string product_name
        string product_short_url
        string purchase_button_text
        string recommendation_reason
        int recommendation_missing_flag
        datetime etl_timestamp
    }
    dim_category {
        int PK category_key (PK)
        string category_name
        string category_source
        string category_description
    }
    dim_merchant {
        int PK merchant_key (PK)
        string merchant_name
        int merchant_missing_flag
    }
    dim_source {
        int PK source_key (PK)
        string source_sheet
        string source_file
        string source_type
    }
    dim_price_level {
        int PK price_level_key (PK)
        float price_level_name
        float min_price
        float max_price
        string lower_inclusive
        string upper_inclusive
        string sort_order
    }
    dim_stock_status {
        int PK stock_status_key (PK)
        string stock_status
        string status_description
        string is_available
    }
    dim_discount_type {
        int PK discount_type_key (PK)
        string discount_type
        string discount_description
        string is_numeric_discount
    }
    fact_product_promotion ||--o{ dim_product : "product_key -> product_key"
    fact_product_promotion ||--o{ dim_category : "category_key -> category_key"
    fact_product_promotion ||--o{ dim_merchant : "merchant_key -> merchant_key"
    fact_product_promotion ||--o{ dim_source : "source_key -> source_key"
    fact_product_promotion ||--o{ dim_price_level : "price_level_key -> price_level_key"
    fact_product_promotion ||--o{ dim_stock_status : "stock_status_key -> stock_status_key"
    fact_product_promotion ||--o{ dim_discount_type : "discount_type_key -> discount_type_key"
```

## 表说明
- **中心事实表**: `fact_product_promotion` - 记录商品促销信息
- **维度表**: `dim_product` - product_key 属性
- **维度表**: `dim_category` - category_key 属性
- **维度表**: `dim_merchant` - merchant_key 属性
- **维度表**: `dim_source` - source_key 属性
- **维度表**: `dim_price_level` - price_level_key 属性
- **维度表**: `dim_stock_status` - stock_status_key 属性
- **维度表**: `dim_discount_type` - discount_type_key 属性

## 外键关系
| 事实表外键 | 关联维度表 | 关联主键 |
|-----------|-----------|--------|
| product_key | dim_product | product_key |
| category_key | dim_category | category_key |
| merchant_key | dim_merchant | merchant_key |
| source_key | dim_source | source_key |
| price_level_key | dim_price_level | price_level_key |
| stock_status_key | dim_stock_status | stock_status_key |
| discount_type_key | dim_discount_type | discount_type_key |
