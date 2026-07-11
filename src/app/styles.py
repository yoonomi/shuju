"""
Streamlit 自定义样式
"""

import streamlit as st


def apply_custom_css() -> None:
    """应用自定义 CSS 样式"""
    st.markdown("""
    <style>
        /* 主标题样式 */
        .main-header {
            font-size: 2rem;
            font-weight: 700;
            color: #1E88E5;
            padding-bottom: 1rem;
        }

        /* 卡片样式 */
        .card {
            padding: 1.5rem;
            border-radius: 0.5rem;
            background-color: #f8f9fa;
            border: 1px solid #e9ecef;
            margin-bottom: 1rem;
        }

        /* 指标卡片 */
        .metric-card {
            text-align: center;
            padding: 1rem;
            border-radius: 0.5rem;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }

        /* 侧边栏导航 */
        .sidebar-nav {
            padding: 0.5rem 0;
        }

        /* 数据表格容器 */
        .data-table-container {
            margin: 1rem 0;
        }

        /* 页脚 */
        .footer {
            text-align: center;
            color: #6c757d;
            font-size: 0.8rem;
            padding: 2rem 0;
        }

        /* 警告框 */
        .stAlert {
            border-radius: 0.5rem;
        }

        /* 自定义标题 */
        h1, h2, h3 {
            color: #1E293B;
        }

        /* 指标数值 */
        [data-testid="stMetricValue"] {
            font-size: 1.8rem !important;
            font-weight: 700 !important;
        }

        /* 指标标签 */
        [data-testid="stMetricLabel"] {
            font-size: 0.9rem !important;
            color: #64748B !important;
        }

        /* 隐藏 Streamlit 默认元素 */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}

        /* Tabs 样式 */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 4px 4px 0px 0px;
            padding: 8px 16px;
            background-color: #f1f5f9;
        }
        .stTabs [aria-selected="true"] {
            background-color: #1E88E5 !important;
            color: white !important;
        }
    </style>
    """, unsafe_allow_html=True)
