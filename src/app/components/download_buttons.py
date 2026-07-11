"""
下载按钮组件
提供 CSV 和 Excel 格式的数据下载功能。
"""

from io import BytesIO, StringIO
from typing import Optional, List

import pandas as pd
import streamlit as st


def _to_csv_bytes(df: pd.DataFrame, encoding: str = 'utf-8-sig') -> bytes:
    """DataFrame 转 CSV 字节"""
    buf = StringIO()
    df.to_csv(buf, index=False, encoding=encoding)
    return buf.getvalue().encode(encoding)


def _to_excel_bytes(df: pd.DataFrame) -> bytes:
    """DataFrame 转 Excel 字节"""
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sheet1')
    return buf.getvalue()


def render_download_buttons(
    df: pd.DataFrame,
    filename_prefix: str = 'data',
    show_excel: bool = True,
    show_csv: bool = True,
) -> None:
    """
    渲染 CSV 和 Excel 下载按钮。

    Args:
        df: 要导出的 DataFrame
        filename_prefix: 文件名前缀
        show_excel: 是否显示 Excel 下载按钮
        show_csv: 是否显示 CSV 下载按钮
    """
    if df is None or df.empty:
        return

    cols = st.columns([1, 1, 4])
    with cols[0]:
        if show_csv:
            csv_data = _to_csv_bytes(df)
            st.download_button(
                label="📥 下载 CSV",
                data=csv_data,
                file_name=f"{filename_prefix}.csv",
                mime="text/csv",
                use_container_width=True,
            )
    with cols[1]:
        if show_excel:
            excel_data = _to_excel_bytes(df)
            st.download_button(
                label="📥 下载 Excel",
                data=excel_data,
                file_name=f"{filename_prefix}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
