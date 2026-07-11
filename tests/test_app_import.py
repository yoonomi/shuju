"""
测试所有 Streamlit 页面模块可导入并具有 render() 函数
"""

import sys
from pathlib import Path
from importlib import import_module

import pytest

# 添加项目根目录
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 所有页面模块的映射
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


class TestAppImport:
    """验证所有页面模块可导入并具有 render 函数"""

    @pytest.mark.parametrize("page_name,module_path", list(PAGE_MODULES.items()))
    def test_page_module_importable(self, page_name, module_path):
        """每个页面模块应可导入"""
        try:
            module = import_module(module_path)
        except Exception as exc:
            pytest.fail(f"页面 '{page_name}' ({module_path}) 导入失败: {exc}")

        # 检查 render 函数存在且可调用
        assert hasattr(module, "render"), \
            f"页面 '{page_name}' ({module_path}) 缺少 render() 函数"
        assert callable(module.render), \
            f"页面 '{page_name}' ({module_path}) 的 render 属性不可调用"

    def test_all_pages_count(self):
        """应有 9 个页面"""
        assert len(PAGE_MODULES) == 9, f"期望 9 个页面，实际 {len(PAGE_MODULES)}"

    def test_page_files_exist(self):
        """每个页面模块对应的 .py 文件应存在"""
        for page_name, module_path in PAGE_MODULES.items():
            file_path = ROOT / f"{module_path.replace('.', '/')}.py"
            assert file_path.exists(), f"页面文件不存在: {file_path}"

    def test_app_main_importable(self):
        """app.py 主模块应可导入"""
        try:
            from src.app.app import main, render_overview, render_page
            assert callable(main)
            assert callable(render_overview)
            assert callable(render_page)
        except Exception as exc:
            pytest.fail(f"app.py 导入失败: {exc}")
