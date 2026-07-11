"""
双11商品数据仓库与数据挖掘分析系统 - Streamlit Web 应用主入口

运行方式:
    streamlit run src/app/app.py

默认访问: http://localhost:8501
"""

import sys
from pathlib import Path

# 确保项目根目录在路径中
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

# 必须在任何其他 streamlit 命令之前设置页面配置
st.set_page_config(
    page_title="双11商品数据仓库与数据挖掘分析系统",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.app.styles import apply_custom_css
from src.app.services.data_loader import load_wide_table
from src.app.services.mining_service import get_analysis_overview
from src.app.components.metric_cards import render_metric_row


# ──────────────────────────────────────────
# 页面路由
# ──────────────────────────────────────────

PAGES = {
    "系统概览": "1_系统概览",
    "数据质量": "2_数据质量",
    "商品分析": "3_商品分析",
    "商家与品类": "4_商家与品类",
    "数据仓库": "5_数据仓库",
    "聚类分析": "6_聚类分析",
    "分类分析": "7_分类分析",
    "关联规则": "8_关联规则",
    "数据明细": "9_数据明细",
}


def render_sidebar():
    """渲染侧边栏导航"""
    with st.sidebar:
        st.markdown("# 📊 数据分析系统")
        st.markdown("---")

        # 导航菜单
        st.markdown("### 📂 导航菜单")
        page_key = st.radio(
            "选择页面",
            options=list(PAGES.keys()),
            key="navigation",
            label_visibility="collapsed",
        )

        st.markdown("---")

        # 系统信息
        st.markdown("### ℹ️ 系统信息")
        wide = load_wide_table()
        if wide is not None:
            st.caption(f"数据记录: {len(wide):,} 条")
        else:
            st.caption("数据未加载")

        st.caption("数据源: 天猫双11运动户外")
        st.caption("v1.0 | Streamlit")

        st.markdown("---")
        st.caption("🔧 开发: GitHub Copilot")

    return page_key


def render_overview():
    """渲染系统概览（首页）"""
    st.markdown('<h1 class="main-header">双11商品数据仓库与数据挖掘分析系统</h1>',
                unsafe_allow_html=True)

    st.markdown("""
    <div class="card">
        基于天猫双11运动户外商品数据，构建完整的数据仓库体系，
        并通过数据挖掘技术分析商品促销规律，最终以可视化仪表板呈现分析结果。
    </div>
    """, unsafe_allow_html=True)

    overview = get_analysis_overview()

    st.subheader("📈 核心指标一览")
    metrics = [
        ("商品记录数", f"{overview.get('total_products', 0):,}", "清洗后的商品促销记录总数"),
        ("商品品类", str(overview.get('total_categories', 0)), "覆盖的细分会场/品类数量"),
        ("商家数量", f"{overview.get('total_merchants', 0):,}", "参与活动的商家总数"),
        ("平均促销价", f"¥{overview.get('avg_price', 0):.1f}", "所有商品的平均促销价格"),
        ("平均折扣率", f"{overview.get('avg_discount', 0)*100:.1f}%", "所有商品的平均降价幅度"),
        ("聚类分组", str(overview.get('n_clusters', 0)), "KMeans 聚类分组数"),
        ("关联规则", str(overview.get('n_rules', 0)), "挖掘出的关联规则数"),
        ("分类目标", str(overview.get('classification_targets', 0)), "分类预测候选目标数"),
    ]
    render_metric_row(metrics, columns_count=4)

    st.markdown("---")

    # 功能介绍
    st.subheader("🔍 功能导航")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("""
        **📊 系统概览** - 项目整体数据概览
        **🔍 数据质量** - 质量评估与清洗日志
        **🏷️ 商品分析** - 价格/折扣/库存分析
        """)

    with col2:
        st.markdown("""
        **🏪 商家与品类** - 商家/品类维度分析
        **🗄️ 数据仓库** - 星型模式 ER 图
        **🧩 聚类分析** - KMeans 商品分组
        """)

    with col3:
        st.markdown("""
        **🤖 分类分析** - 潜力分类预测
        **🔗 关联规则** - 属性关联挖掘
        **📋 数据明细** - 全量数据浏览
        """)

    st.markdown("---")
    st.caption("天猫双11运动户外商品数据仓库与数据挖掘分析系统")
    st.caption("数据来源: 2014年天猫双11运动户外会场商品页面数据")


def main():
    """主入口"""
    # 应用自定义 CSS
    apply_custom_css()

    # 侧边栏导航
    page_key = render_sidebar()

    # 页面路由
    page_module = PAGES.get(page_key)

    if page_module == "1_系统概览":
        from src.app.pages import 系统概览 as page_sys
        page_sys.render()
    elif page_module == "2_数据质量":
        from src.app.pages import 数据质量 as page_quality
        page_quality.render()
    elif page_module == "3_商品分析":
        from src.app.pages import 商品分析 as page_product
        page_product.render()
    elif page_module == "4_商家与品类":
        from src.app.pages import 商家与品类 as page_merchant
        page_merchant.render()
    elif page_module == "5_数据仓库":
        from src.app.pages import 数据仓库 as page_wh
        page_wh.render()
    elif page_module == "6_聚类分析":
        from src.app.pages import 聚类分析 as page_cluster
        page_cluster.render()
    elif page_module == "7_分类分析":
        from src.app.pages import 分类分析 as page_class
        page_class.render()
    elif page_module == "8_关联规则":
        from src.app.pages import 关联规则 as page_ar
        page_ar.render()
    elif page_module == "9_数据明细":
        from src.app.pages import 数据明细 as page_detail
        page_detail.render()
    else:
        render_overview()


if __name__ == '__main__':
    main()
