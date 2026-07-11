"""
聚类分析页面
展示 KMeans 聚类结果、簇特征分析、可视化图表。
注意：不使用 source_discount_rate 特征。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.data_loader import load_wide_table
from src.app.services.mining_service import (
    get_cluster_metrics, get_cluster_labels, get_cluster_features,
)
from src.app.components.metric_cards import render_metric_row
from src.app.components.charts import render_bar_chart, render_pie_chart
from src.app.components.data_tables import render_data_table, render_simple_table
from src.app.components.download_buttons import render_download_buttons

from src.app.config import (
    CLUSTER_PCA_PATH, CLUSTER_ELBOW_PATH, CLUSTER_SILHOUETTE_PATH,
    CLUSTER_SIZE_PATH, CLUSTER_PROFILE_PATH,
)


def render():
    st.title("🧩 聚类分析")
    st.markdown("---")

    # 加载数据
    wide = load_wide_table()
    cluster_metrics = get_cluster_metrics()
    cluster_details = cluster_metrics.get('cluster_details', [])
    cluster_labels = get_cluster_labels()
    cluster_features = get_cluster_features()

    # ── 核心指标 ──
    st.subheader("📊 聚类核心指标")

    metrics = [
        ("聚类数 K", str(cluster_metrics.get('n_clusters', 0)),
         f"通过肘部法+轮廓系数确定的最优 K={cluster_metrics.get('n_clusters', 0)}"),
        ("特征维度", str(cluster_metrics.get('n_features', 0)),
         f"使用特征: {', '.join(cluster_features)}"),
        ("总聚类样本", f"{cluster_metrics.get('total_clustered', 0):,}",
         "参与聚类的商品记录总数"),
    ]
    render_metric_row(metrics, columns_count=3)

    st.info(f"""
    **聚类特征说明**：本次聚类使用以下 **{len(cluster_features)} 个特征**：
    - **promotion_price**（促销价格）：商品的最终售价
    - **discount_amount**（折扣金额）：市场价与促销价的差值
    - **price_reduction_rate**（降价幅度）：(市场价 - 促销价) / 市场价

    注：`source_discount_rate`（原始折扣率）已被移除，因其与 `price_reduction_rate` 高度相关，
    且原始折扣率存在大量缺失和格式不一致问题。
    """)

    st.markdown("---")

    # ── 簇分布 ──
    st.subheader("📈 簇分布")

    col1, col2 = st.columns(2)

    if cluster_details:
        cluster_df = pd.DataFrame(cluster_details)
        cluster_df['label'] = cluster_df['cluster_id'].map(cluster_labels)

        with col1:
            render_pie_chart(
                cluster_df, values='size', names='label',
                title='各簇样本占比',
            )

        with col2:
            render_bar_chart(
                cluster_df, x='label', y='size',
                title='各簇样本数量',
                color='label',
            )

        # ── 簇特征对比表 ──
        st.subheader("📋 簇特征对比")

        compare_df = cluster_df[['cluster_id', 'label', 'size', 'pct',
                                  'promotion_price_mean', 'discount_amount_mean',
                                  'price_reduction_rate_mean']].copy()
        compare_df.columns = ['簇编号', '簇标签', '样本数', '占比(%)',
                              '平均促销价(元)', '平均折扣金额(元)', '平均降价幅度']
        compare_df['平均促销价(元)'] = compare_df['平均促销价(元)'].round(1)
        compare_df['平均折扣金额(元)'] = compare_df['平均折扣金额(元)'].round(1)
        compare_df['平均降价幅度'] = compare_df['平均降价幅度'].round(4)
        compare_df['占比(%)'] = compare_df['占比(%)'].round(1)
        render_simple_table(compare_df, max_rows=20)
        render_download_buttons(compare_df, filename_prefix='cluster_summary')

        # ── 簇解读 ──
        st.subheader("💡 簇解读")
        for _, row in compare_df.iterrows():
            with st.expander(f"**簇 {row['簇编号']}**: {row['簇标签']} ({row['样本数']}件, {row['占比(%)']}%)"):
                st.markdown(f"""
                - **促销价格**: 平均 ¥{row['平均促销价(元)']:.1f}
                - **折扣金额**: 平均 ¥{row['平均折扣金额(元)']:.1f}
                - **降价幅度**: 平均 {row['平均降价幅度']*100:.1f}%
                """)

    st.markdown("---")

    # ── 聚类可视化图片 ──
    st.subheader("🖼️ 聚类可视化")

    img_cols = st.columns(2)
    img_paths = [
        (CLUSTER_PCA_PATH, "PCA 降维可视化"),
        (CLUSTER_ELBOW_PATH, "肘部法确定 K 值"),
        (CLUSTER_SILHOUETTE_PATH, "轮廓系数图"),
        (CLUSTER_SIZE_PATH, "簇大小分布"),
        (CLUSTER_PROFILE_PATH, "簇特征分布"),
    ]

    for i, (path, title) in enumerate(img_paths):
        col_idx = i % 2
        with img_cols[col_idx]:
            if path.exists():
                st.image(str(path), caption=title, use_container_width=True)
            else:
                st.caption(f"📷 {title} (图片未生成)")

    # ── 宽表中的聚类分布验证 ──
    st.markdown("---")
    st.subheader("📊 价格/折扣与聚类关系")

    if wide is not None and not wide.empty:
        col1, col2 = st.columns(2)
        with col1:
            # 价格区间与平均折扣率
            if 'price_level_name' in wide.columns:
                pl_discount = wide.groupby('price_level_name')['price_reduction_rate'].agg(['mean', 'count']).reset_index()
                pl_discount.columns = ['price_level_name', 'avg_discount', 'count']
                pl_discount = pl_discount[pl_discount['price_level_name'] != '未知价格']
                render_bar_chart(
                    pl_discount, x='price_level_name', y='avg_discount',
                    title='各价格区间平均折扣率',
                    color='count',
                )
        with col2:
            # 折扣类型与平均折扣率
            if 'discount_type' in wide.columns:
                dt_discount = wide.groupby('discount_type')['price_reduction_rate'].agg(['mean', 'count']).reset_index()
                dt_discount.columns = ['discount_type', 'avg_discount', 'count']
                render_bar_chart(
                    dt_discount, x='discount_type', y='avg_discount',
                    title='各折扣类型平均折扣率',
                    color='count',
                )
