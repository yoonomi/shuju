# 星型模型 ER 图

## 数据仓库星型模式

```mermaid
erDiagram
    dim_product ||--o{ fact_product_promotion : "产品"
    dim_category ||--o{ fact_product_promotion : "品类"
    dim_merchant ||--o{ fact_product_promotion : "商家"
    dim_source ||--o{ fact_product_promotion : "来源"
    dim_price_level ||--o{ fact_product_promotion : "价格区间"
    dim_stock_status ||--o{ fact_product_promotion : "库存状态"
    dim_discount_type ||--o{ fact_product_promotion : "折扣类型"

    dim_product {
        int product_key PK
        text product_natural_key UK
        text product_name
        text product_short_url
        text purchase_button_text
        text recommendation_reason
        int recommendation_missing_flag
    }

    dim_category {
        int category_key PK
        text category_name UK
        text category_source
    }

    dim_merchant {
        int merchant_key PK
        text merchant_name UK
        int merchant_missing_flag
    }

    dim_source {
        int source_key PK
        text source_sheet UK
        text source_file
        text source_type
    }

    dim_price_level {
        int price_level_key PK
        text price_level_name
        real min_price
        real max_price
        int lower_inclusive
        int upper_inclusive
        int sort_order
    }

    dim_stock_status {
        int stock_status_key PK
        text stock_status UK
        text status_description
        int is_available
    }

    dim_discount_type {
        int discount_type_key PK
        text discount_type UK
        text discount_description
        int is_numeric_discount
    }

    fact_product_promotion {
        int promotion_fact_key PK
        int product_key FK
        int category_key FK
        int merchant_key FK
        int source_key FK
        int price_level_key FK
        int stock_status_key FK
        int discount_type_key FK
        real market_price
        real promotion_price
        real source_discount_rate
        real calculated_discount_rate
        real discount_amount
        real price_reduction_rate
        real stock_quantity
        text market_price_parse_status
        text promotion_price_parse_status
        text discount_consistency_flag
        int recommendation_missing_flag
        text data_quality_flag
        int source_row_number
    }
```

## 表关系说明

| 事实表外键 | 关联维度表 | 关系类型 | 说明 |
|-----------|-----------|----------|------|
| product_key | dim_product | 多对一 | 多个促销记录可关联同一商品 |
| category_key | dim_category | 多对一 | 多个商品属于同一品类 |
| merchant_key | dim_merchant | 多对一 | 多个商品来自同一商家 |
| source_key | dim_source | 多对一 | 多个商品来自同一来源Sheet |
| price_level_key | dim_price_level | 多对一 | 多个商品属于同一价格区间 |
| stock_status_key | dim_stock_status | 多对一 | 多个商品具有相同库存状态 |
| discount_type_key | dim_discount_type | 多对一 | 多个商品具有相同折扣类型 |

## 维度表记录数

| 表名 | 预计记录数 | 说明 |
|------|-----------|------|
| dim_product | 8,296 + 1 | 去重后唯一商品 + 未知成员 |
| dim_category | 17 + 1 | 17个品类 + 未知成员 |
| dim_merchant | 约2,200 + 1 | 去重后商家 + 未知成员 |
| dim_source | 17 + 1 | 17个Sheet + 未知成员 |
| dim_price_level | 7 + 1 | 7个价格区间 + 未知成员 |
| dim_stock_status | 4 + 1 | 4种状态 + 未知成员 |
| dim_discount_type | 4 + 1 | 4种类型 + 未知成员 |
| fact_product_promotion | 8,891 | 与清洗后数据行数一致 |

## 分析宽表字段

宽表 `product_analysis_wide_table` 通过 LEFT JOIN 将事实表与所有维度表关联，包含以下23个字段：

```
promotion_fact_key        -- 事实键
product_name              -- 商品名称（来自 dim_product）
category_name             -- 品类名称（来自 dim_category）
merchant_name             -- 商家名称（来自 dim_merchant）
source_sheet              -- 来源工作表（来自 dim_source）
price_level_name          -- 价格水平名称（来自 dim_price_level）
stock_status              -- 库存状态（来自 dim_stock_status）
discount_type             -- 折扣类型（来自 dim_discount_type）
market_price              -- 市场价
promotion_price           -- 促销价
source_discount_rate      -- 原始折扣率
calculated_discount_rate  -- 计算折扣率
discount_amount           -- 折扣金额
price_reduction_rate      -- 降价幅度
stock_quantity            -- 库存数量
market_price_parse_status -- 市场价解析状态
promotion_price_parse_status -- 促销价解析状态
discount_consistency_flag -- 折扣一致性标记
recommendation_missing_flag -- 推荐理由缺失标记
data_quality_flag         -- 数据质量标记
product_short_url         -- 商品短链接
source_row_number         -- 来源行号
```
