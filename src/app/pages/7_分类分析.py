"""
分类分析页面
展示分类可行性评估结果、模型对比、泄露警告。
必须包含泄露免责声明。
"""

import streamlit as st
import pandas as pd
import numpy as np

from src.app.services.data_loader import load_wide_table
from src.app.services.mining_service import get_classification_metrics
from src.app.components.metric_cards import render_metric_row
from src.app.components.charts import render_bar_chart, render_pie_chart
from src.app.components.data_tables import render_simple_table, render_data_table
from src.app.components.download_buttons import render_download_buttons

from src.app.config import (
    CONFUSION_MATRIX_PATH, ROC_CURVE_PATH, FEATURE_IMPORTANCE_PATH,
    MODEL_COMPARISON_PATH,
)


def render():
    st.title("🤖 分类分析")
    st.markdown("---")

    # ⚠️ 泄露免责声明
    st.error("""
    ### ⚠️ 重要声明：潜在数据泄露风险

    本分类分析结果仅供学习参考，**不宜直接用于实际业务决策**。原因如下：

    1. **数据泄露风险**：部分目标变量（如 `is_high_discount`、`is_high_price`）的
       特征集中包含与目标高度相关的泄露特征（如折扣率、价格本身），导致模型 F1 分数达到 1.0，
       这在实际场景中**不可复现**。
    2. **非真实销售数据**：本数据为商品促销页面数据，**不包含真实销量、用户行为等关键业务指标**，
       无法进行真正意义上的"潜力预测"。
    3. **过度简化**：分类目标（高折扣/高价格）基于中位数切分，业务含义有限。

    **建议**：在引入真实订单数据后，重新设计销售预测模型，并严格遵守特征工程中的
    数据泄露防范原则。
    """)

    st.markdown("---")

    # 加载数据
    wide = load_wide_table()
    class_metrics = get_classification_metrics()

    # ── 核心指标 ──
    st.subheader("📊 分类分析指标")

    metrics = [
        ("候选目标数", str(class_metrics.get('total_targets', 0)), "待评估的分类目标变量数量"),
        ("可行性目标", str(class_metrics.get('feasible_targets', 0)), "评估为可行的目标变量数量"),
        ("最佳模型", class_metrics.get('best_model', 'N/A'), "经多模型比较后的最优分类器"),
    ]
    best_f1 = class_metrics.get('best_f1')
    if best_f1 is not None:
        metrics.append(("最佳 F1 分数", f"{best_f1:.3f}", "最优模型在测试集上的加权 F1 分数"))
    render_metric_row(metrics, columns_count=4)

    # 泄露警告
    if class_metrics.get('leak_warning'):
        st.warning(f"⚠️ 检测到潜在数据泄露！涉及的泄露特征：{', '.join(class_metrics.get('leak_features', []))}")

    st.markdown("---")

    # ── 分类可行性评估 ──
    st.subheader("📋 分类可行性评估")

    targets = class_metrics.get('target_details', [])
    if targets:
        target_df = pd.DataFrame(targets)
        target_df['正例占比'] = target_df['pos_ratio'].apply(lambda x: f"{x*100:.1f}%")
        target_df['不平衡度'] = target_df['imbalance'].apply(lambda x: f"{x:.4f}")
        target_df['泄露特征'] = target_df['leak_features'].apply(
            lambda x: ', '.join(x) if x else '无'
        )
        display_df = target_df[['name', 'description', 'feasible', 'reason',
                                 'positive', 'negative', '正例占比', '不平衡度',
                                 '泄露特征']]
        display_df.columns = ['目标变量', '描述', '可行性', '原因',
                              '正例数', '负例数', '正例占比', '不平衡度',
                              '泄露特征']
        render_simple_table(display_df, max_rows=20)

        # 各目标详解
        st.subheader("🔍 各目标详情")
        for t in targets:
            with st.expander(f"{t['description']} ({t['name']})"):
                st.markdown(f"""
                - **可行性**: {t['feasible']}
                - **正例数**: {t['positive']:,} | **负例数**: {t['negative']:,}
                - **正例占比**: {t['pos_ratio']*100:.1f}% | **不平衡度**: {t['imbalance']:.4f}
                - **泄露特征**: {', '.join(t['leak_features']) if t['leak_features'] else '无'}
                - **原因**: {t['reason'] if t['reason'] else '无'}
                """)
    else:
        st.info("暂无分类可行性评估数据")

    st.markdown("---")

    # ── 分类可视化 ──
    st.subheader("🖼️ 分类模型可视化")

    img_cols = st.columns(2)
    img_paths = [
        (CONFUSION_MATRIX_PATH, "混淆矩阵"),
        (ROC_CURVE_PATH, "ROC 曲线"),
        (FEATURE_IMPORTANCE_PATH, "特征重要性"),
        (MODEL_COMPARISON_PATH, "模型性能对比"),
    ]

    for i, (path, title) in enumerate(img_paths):
        col_idx = i % 2
        with img_cols[col_idx]:
            if path.exists():
                st.image(str(path), caption=title, use_container_width=True)
            else:
                st.caption(f"📷 {title} (图片未生成)")

    # ── 数据验证 ──
    st.markdown("---")
    st.subheader("📊 数据分布验证")

    if wide is not None and not wide.empty:
        col1, col2 = st.columns(2)

        with col1:
            # 高折扣商品比例
            if 'price_reduction_rate' in wide.columns:
                median_discount = wide['price_reduction_rate'].median()
                high_discount_pct = (wide['price_reduction_rate'] > median_discount).mean() * 100
                st.metric("高折扣商品比例", f"{high_discount_pct:.1f}%",
                          help=f"基于折扣率中位数 {median_discount:.3f} 划分")

        with col2:
            # 高价格商品比例
            if 'promotion_price' in wide.columns:
                median_price = wide['promotion_price'].median()
                high_price_pct = (wide['promotion_price'] > median_price).mean() * 100
                st.metric("高价格商品比例", f"{high_price_pct:.1f}%",
                          help=f"基于促销价中位数 ¥{median_price:.1f} 划分")

        # 质量问题分布
        if 'data_quality_flag' in wide.columns:
            st.subheader("质量问题分布")
            qf = wide['data_quality_flag'].fillna('无质量问题')
            qf_counts = qf.value_counts().reset_index()
            qf_counts.columns = ['数据质量', '数量']
            render_bar_chart(qf_counts, x='数据质量', y='数量', title='数据质量标记分布')
