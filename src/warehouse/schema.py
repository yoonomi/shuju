"""
数据仓库星型模式定义
=========================================
中心事实表: fact_product_promotion
维度表: dim_product, dim_category, dim_merchant, dim_source,
        dim_price_level, dim_stock_status, dim_discount_type
存储引擎: SQLite
"""

# ============================================================
# 维度表: 商品
# ============================================================
CREATE_DIM_PRODUCT = """
CREATE TABLE IF NOT EXISTS dim_product (
    product_key               INTEGER PRIMARY KEY,       -- 代理键, 0=未知
    product_natural_key       TEXT NOT NULL UNIQUE,       -- SHA-256 自然键
    product_name              TEXT NOT NULL,              -- 商品名称
    product_merchant_name     TEXT,                       -- 商品对应商家名称
    product_short_url         TEXT,                       -- 短链接 (Unnamed:_9)
    purchase_button_text      TEXT,                       -- 购买按钮文本 (商品链接)
    recommendation_reason     TEXT,                       -- 推荐理由
    recommendation_missing_flag INTEGER DEFAULT 0,        -- 推荐理由缺失标记
    etl_timestamp             TEXT                        -- ETL时间戳
);
"""

# ============================================================
# 维度表: 品类
# ============================================================
CREATE_DIM_CATEGORY = """
CREATE TABLE IF NOT EXISTS dim_category (
    category_key        INTEGER PRIMARY KEY,      -- 代理键, 0=未知
    category_name       TEXT NOT NULL UNIQUE,      -- 品类名称
    category_source     TEXT,                      -- 来源信息
    category_description TEXT                     -- 品类描述
);
"""

# ============================================================
# 维度表: 商家
# ============================================================
CREATE_DIM_MERCHANT = """
CREATE TABLE IF NOT EXISTS dim_merchant (
    merchant_key          INTEGER PRIMARY KEY,   -- 代理键, 0=未知
    merchant_name         TEXT NOT NULL UNIQUE,   -- 商家名称
    merchant_missing_flag INTEGER DEFAULT 0       -- 商家名称缺失标记
);
"""

# ============================================================
# 维度表: 来源
# ============================================================
CREATE_DIM_SOURCE = """
CREATE TABLE IF NOT EXISTS dim_source (
    source_key   INTEGER PRIMARY KEY,    -- 代理键, 0=未知
    source_sheet TEXT NOT NULL UNIQUE,    -- 来源工作表名称
    source_file  TEXT,                    -- 源文件名
    source_type  TEXT                     -- 来源类型, 固定为 'Excel Sheet'
);
"""

# ============================================================
# 维度表: 价格水平
# ============================================================
CREATE_DIM_PRICE_LEVEL = """
CREATE TABLE IF NOT EXISTS dim_price_level (
    price_level_key   INTEGER PRIMARY KEY,   -- 代理键, 0=未知
    price_level_name  TEXT NOT NULL,          -- 价格等级名称
    min_price         REAL,                   -- 区间下限
    max_price         REAL,                   -- 区间上限
    lower_inclusive   INTEGER DEFAULT 1,      -- 下限是否包含(=1包含)
    upper_inclusive   INTEGER DEFAULT 1,      -- 上限是否包含(=1包含)
    sort_order        INTEGER                 -- 排序序号
);
"""

# ============================================================
# 维度表: 库存状态
# ============================================================
CREATE_DIM_STOCK_STATUS = """
CREATE TABLE IF NOT EXISTS dim_stock_status (
    stock_status_key  INTEGER PRIMARY KEY,   -- 代理键, 0=未知
    stock_status      TEXT NOT NULL UNIQUE,   -- 库存状态代码
    status_description TEXT,                  -- 状态描述
    is_available      INTEGER DEFAULT 0       -- 是否有货(=1有货)
);
"""

# ============================================================
# 维度表: 折扣类型
# ============================================================
CREATE_DIM_DISCOUNT_TYPE = """
CREATE TABLE IF NOT EXISTS dim_discount_type (
    discount_type_key   INTEGER PRIMARY KEY,  -- 代理键, 0=未知
    discount_type       TEXT NOT NULL UNIQUE,  -- 折扣类型
    discount_description TEXT,                 -- 折扣描述
    is_numeric_discount INTEGER DEFAULT 0      -- 是否为数值折扣(=1是)
);
"""

# ============================================================
# 事实表: 商品促销
# ============================================================
CREATE_FACT_PRODUCT_PROMOTION = """
CREATE TABLE IF NOT EXISTS fact_product_promotion (
    promotion_fact_key          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_key                 INTEGER NOT NULL,
    category_key                INTEGER NOT NULL,
    merchant_key                INTEGER NOT NULL,
    source_key                  INTEGER NOT NULL,
    price_level_key             INTEGER NOT NULL,
    stock_status_key            INTEGER NOT NULL,
    discount_type_key           INTEGER NOT NULL,
    market_price                REAL,
    promotion_price             REAL,
    source_discount_rate        REAL,
    calculated_discount_rate    REAL,
    discount_amount             REAL,
    discount_rate_difference    REAL,
    price_reduction_rate        REAL,
    stock_quantity              REAL,
    market_price_parse_status   TEXT,
    promotion_price_parse_status TEXT,
    discount_consistency_flag   TEXT,
    recommendation_missing_flag INTEGER DEFAULT 0,
    data_quality_flag           TEXT,
    source_row_number           INTEGER,
    FOREIGN KEY (product_key)      REFERENCES dim_product(product_key),
    FOREIGN KEY (category_key)     REFERENCES dim_category(category_key),
    FOREIGN KEY (merchant_key)     REFERENCES dim_merchant(merchant_key),
    FOREIGN KEY (source_key)       REFERENCES dim_source(source_key),
    FOREIGN KEY (price_level_key)  REFERENCES dim_price_level(price_level_key),
    FOREIGN KEY (stock_status_key) REFERENCES dim_stock_status(stock_status_key),
    FOREIGN KEY (discount_type_key) REFERENCES dim_discount_type(discount_type_key)
);
"""

# ============================================================
# 索引
# ============================================================
CREATE_IDX_FACT_PRODUCT_KEY = (
    "CREATE INDEX IF NOT EXISTS idx_fact_product_key "
    "ON fact_product_promotion(product_key);"
)

CREATE_IDX_FACT_CATEGORY_KEY = (
    "CREATE INDEX IF NOT EXISTS idx_fact_category_key "
    "ON fact_product_promotion(category_key);"
)

CREATE_IDX_FACT_MERCHANT_KEY = (
    "CREATE INDEX IF NOT EXISTS idx_fact_merchant_key "
    "ON fact_product_promotion(merchant_key);"
)

CREATE_IDX_FACT_SOURCE_KEY = (
    "CREATE INDEX IF NOT EXISTS idx_fact_source_key "
    "ON fact_product_promotion(source_key);"
)

CREATE_IDX_FACT_PRICE_LEVEL_KEY = (
    "CREATE INDEX IF NOT EXISTS idx_fact_price_level_key "
    "ON fact_product_promotion(price_level_key);"
)

CREATE_IDX_DIM_PRODUCT_NATURAL_KEY = (
    "CREATE INDEX IF NOT EXISTS idx_dim_product_natural_key "
    "ON dim_product(product_natural_key);"
)

CREATE_IDX_DIM_CATEGORY_NAME = (
    "CREATE INDEX IF NOT EXISTS idx_dim_category_name "
    "ON dim_category(category_name);"
)

CREATE_IDX_DIM_MERCHANT_NAME = (
    "CREATE INDEX IF NOT EXISTS idx_dim_merchant_name "
    "ON dim_merchant(merchant_name);"
)

CREATE_IDX_DIM_SOURCE_SHEET = (
    "CREATE INDEX IF NOT EXISTS idx_dim_source_sheet "
    "ON dim_source(source_sheet);"
)

# ============================================================
# 汇总导出
# ============================================================
ALL_TABLES = {
    'dim_product':        CREATE_DIM_PRODUCT,
    'dim_category':       CREATE_DIM_CATEGORY,
    'dim_merchant':       CREATE_DIM_MERCHANT,
    'dim_source':         CREATE_DIM_SOURCE,
    'dim_price_level':    CREATE_DIM_PRICE_LEVEL,
    'dim_stock_status':   CREATE_DIM_STOCK_STATUS,
    'dim_discount_type':  CREATE_DIM_DISCOUNT_TYPE,
    'fact_product_promotion': CREATE_FACT_PRODUCT_PROMOTION,
}

ALL_INDEXES = [
    CREATE_IDX_FACT_PRODUCT_KEY,
    CREATE_IDX_FACT_CATEGORY_KEY,
    CREATE_IDX_FACT_MERCHANT_KEY,
    CREATE_IDX_FACT_SOURCE_KEY,
    CREATE_IDX_FACT_PRICE_LEVEL_KEY,
    CREATE_IDX_DIM_PRODUCT_NATURAL_KEY,
    CREATE_IDX_DIM_CATEGORY_NAME,
    CREATE_IDX_DIM_MERCHANT_NAME,
    CREATE_IDX_DIM_SOURCE_SHEET,
]
