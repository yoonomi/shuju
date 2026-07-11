"""
数据仓库页面
展示星型模式 ER 图、SQLite 表结构查看。
"""

import streamlit as st
import pandas as pd

from src.app.services.warehouse_service import list_tables, read_table, get_table_stats
from src.app.components.data_tables import render_simple_table
from src.app.components.download_buttons import render_download_buttons


def render():
    st.title("🗄️ 数据仓库")
    st.markdown("---")

    # ── 星型模式说明 ──
    st.subheader("⭐ 星型模式结构")

    st.markdown("""
    本数据仓库采用 **星型模式（Star Schema）** 设计，以 `fact_product_promotion` 事实表为中心，
    周围环绕 7 个维度表：

    | 维度表 | 说明 |
    |--------|------|
    | `dim_product` | 商品维度：商品名称、推荐理由等 |
    | `dim_category` | 品类维度：17个会场品类 |
    | `dim_merchant` | 商家维度：约 2,200+ 个商家 |
    | `dim_source` | 来源维度：17 个 Excel 工作表 |
    | `dim_price_level` | 价格水平维度：7 个价格区间 |
    | `dim_stock_status` | 库存状态维度：4 种库存状态 |
    | `dim_discount_type` | 折扣类型维度：4 种折扣表示方式 |
    """)

    # ER 图
    st.subheader("📐 ER 关系图")
    er_diagram = """
```mermaid
erDiagram
    fact_product_promotion {
        int promotion_fact_key PK
        int product_key FK
        int category_key FK
        int merchant_key FK
        int source_key FK
        int price_level_key FK
        int stock_status_key FK
        int discount_type_key FK
        float market_price
        float promotion_price
        float discount_amount
        float price_reduction_rate
        int stock_quantity
        string discount_consistency_flag
        string data_quality_flag
    }
    dim_product {
        int product_key PK
        string product_name
        string product_natural_key
        int recommendation_missing_flag
    }
    dim_category {
        int category_key PK
        string category_name
    }
    dim_merchant {
        int merchant_key PK
        string merchant_name
    }
    dim_source {
        int source_key PK
        string source_sheet
    }
    dim_price_level {
        int price_level_key PK
        string price_level_name
        float min_price
        float max_price
    }
    dim_stock_status {
        int stock_status_key PK
        string stock_status
        string is_available
    }
    dim_discount_type {
        int discount_type_key PK
        string discount_type
        string is_numeric_discount
    }
    fact_product_promotion ||--o{ dim_product : product_key
    fact_product_promotion ||--o{ dim_category : category_key
    fact_product_promotion ||--o{ dim_merchant : merchant_key
    fact_product_promotion ||--o{ dim_source : source_key
    fact_product_promotion ||--o{ dim_price_level : price_level_key
    fact_product_promotion ||--o{ dim_stock_status : stock_status_key
    fact_product_promotion ||--o{ dim_discount_type : discount_type_key
```
    """
    st.markdown(er_diagram)

    st.markdown("---")

    # ── 数据库表浏览 ──
    st.subheader("📁 数据库表浏览")

    tables = list_tables()
    if not tables:
        st.error("无法连接到数据仓库数据库")
        return

    # 表选择
    table_names = [t['name'] for t in tables if t['whitelisted']]
    selected_table = st.selectbox("选择要查看的表", table_names)

    # 表信息
    table_info = next((t for t in tables if t['name'] == selected_table), None)
    if table_info:
        col1, col2, col3 = st.columns(3)
        col1.metric("表名", table_info['name'])
        col2.metric("列数", table_info['columns'])
        col3.metric("行数", f"{table_info['rows']:,}")

        # 列详情
        st.subheader(f"📋 {selected_table} 列定义")
        col_df = pd.DataFrame(table_info['column_details'])
        col_df = col_df[['name', 'type', 'notnull', 'pk', 'dflt_value']]
        col_df.columns = ['列名', '类型', '非空', '主键', '默认值']
        st.dataframe(col_df, use_container_width=True, hide_index=True)

        # 数据预览
        st.subheader(f"🔍 {selected_table} 数据预览")
        df = read_table(selected_table, limit=100)
        if df is not None:
            render_simple_table(df, max_rows=100)
        else:
            st.info(f"表 {selected_table} 没有数据")

    # 宽表信息
    st.markdown("---")
    st.subheader("📊 分析宽表")
    st.markdown("""
    **宽表 `product_analysis_wide_table.csv`** 通过一次多表 LEFT JOIN 生成，包含 22 个字段，
    将事实表和所有维度表的属性扁平化到一张表中，供数据挖掘和可视化直接使用。
    """)
    stats = get_table_stats('fact_product_promotion')
    if stats:
        st.info(f"事实表包含 **{stats['row_count']:,}** 条记录，**{stats['column_count']}** 个字段")
