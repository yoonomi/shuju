"""挖掘输出文件测试"""
import pytest
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).parent.parent))

PROJECT_ROOT = Path(__file__).parent.parent

class TestMiningOutputs:
    def test_modeling_report_exists(self):
        assert (PROJECT_ROOT / 'reports' / 'data_quality' / 'modeling_data_report.xlsx').exists()
    
    def test_mining_summary_exists(self):
        assert (PROJECT_ROOT / 'reports' / 'mining' / '数据挖掘结果总结.md').exists()
    
    def test_model_metadata_exists(self):
        assert (PROJECT_ROOT / 'data' / 'mining' / 'models' / 'model_metadata.json').exists()
    
    def test_cluster_figures_exist(self):
        fig_dir = PROJECT_ROOT / 'reports' / 'figures' / 'mining'
        expected = ['cluster_elbow.png', 'cluster_silhouette.png', 'cluster_pca.png', 'cluster_size.png', 'cluster_profile.png']
        for f in expected:
            assert (fig_dir / f).exists(), f"缺少图表: {f}"
