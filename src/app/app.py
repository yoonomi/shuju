"""
双11商品数据仓库与数据挖掘分析系统 - Streamlit Web 应用主入口

运行方式:
    streamlit run src/app/app.py

默认访问: http://localhost:8501
"""

import sys
from importlib import import_module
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


# ──────────────────────────────────────────
# 动态页面路由
# ──────────────────────────────────────────

PAGE_MODULES = {
    "系统概览": "src.app.pages.系统概览",
    "数据质量": "src.app.pages.数据质量",
    "商品分析": "src.app.pages.商品分析",
    "商家与品类": "src.app.pages.商家与品类",
    "数据仓库": "src.app.pages.数据仓库",
    "聚类分析": "src.app.pages.聚类分析",
    "分类分析": "src.app.pages.分类分析",
    "关联规则": "src.app.pages.关联规则",
    "数据明细": "src.app.pages.数据明细",
}


def render_page(page_name: str) -> None:
    """动态导入并渲染指定页面"""
    module_path = PAGE_MODULES.get(page_name)
    if module_path is None:
        st.error(f"未知页面：{page_name}")
        return
    try:
        module = import_module(module_path)
        render = getattr(module, "render", None)
        if not callable(render):
            st.error(f"页面模块缺少render函数：{module_path}")
            return
        render()
    except Exception as exc:
        st.error(f"页面加载失败：{page_name}")
        st.caption("请检查页面模块、依赖文件和数据路径。")


def render_sidebar():
    """渲染侧边栏导航"""
    with st.sidebar:
        st.markdown("# 📊 数据分析系统")
        st.markdown("---")

        # 导航菜单
        st.markdown("### 📂 导航菜单")
        page_key = st.radio(
            "选择页面",
            options=list(PAGE_MODULES.keys()),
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

        st.caption("数据源：2014年天猫双11共17个商品会场")
        st.caption("课程设计项目 | Python · SQLite · Streamlit")

    return page_key





def main():
    """主入口"""
    # 应用自定义 CSS
    apply_custom_css()

    # 侧边栏导航
    page_key = render_sidebar()

    # 动态页面路由（所有页面统一通过 import_module 加载）
    render_page(page_key)


if __name__ == '__main__':
    main()
