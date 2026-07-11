"""
Web应用路径配置模块
使用 pathlib 定义所有项目路径，统一管理。
"""

from pathlib import Path
from typing import Dict, Optional


def get_project_root() -> Path:
    """获取项目根目录"""
    return Path(__file__).resolve().parents[2]


# ──────────────────────────────────────────
# 基础路径
# ──────────────────────────────────────────
ROOT = get_project_root()

# 数据路径
DATA_DIR = ROOT / 'data'
RAW_DIR = DATA_DIR / 'raw'
INTERIM_DIR = DATA_DIR / 'interim'
PROCESSED_DIR = DATA_DIR / 'processed'
WAREHOUSE_DIR = DATA_DIR / 'warehouse'
DIMS_DIR = WAREHOUSE_DIR / 'dimensions'
FACTS_DIR = WAREHOUSE_DIR / 'facts'
MARTS_DIR = WAREHOUSE_DIR / 'marts'
DB_DIR = WAREHOUSE_DIR / 'database'

# 挖掘路径
MINING_DIR = DATA_DIR / 'mining'
MINING_MODELS_DIR = MINING_DIR / 'models'
MINING_CLUSTERING_DIR = MINING_DIR / 'clustering'
MINING_CLASSIFICATION_DIR = MINING_DIR / 'classification'
MINING_ASSOCIATION_DIR = MINING_DIR / 'association'

# 报告路径
REPORTS_DIR = ROOT / 'reports'
FIGURES_DIR = REPORTS_DIR / 'figures'
MINING_FIGURES_DIR = FIGURES_DIR / 'mining'
CLEANING_LOGS_DIR = REPORTS_DIR / 'cleaning_logs'
DATA_QUALITY_DIR = REPORTS_DIR / 'data_quality'
MINING_REPORT_DIR = REPORTS_DIR / 'mining'

# 日志路径
LOGS_DIR = ROOT / 'logs'

# ──────────────────────────────────────────
# 文件路径
# ──────────────────────────────────────────
WIDE_TABLE_PATH = MARTS_DIR / 'product_analysis_wide_table.csv'
DATABASE_PATH = DB_DIR / 'product_warehouse.db'

# 聚类结果
CLUSTER_SUMMARY_PATH = MINING_CLUSTERING_DIR / 'product_clusters.csv'
CLUSTER_SUMMARY_FIG_PATH = MINING_FIGURES_DIR / 'cluster_summary.csv'

# 分类可行性
CLASSIFICATION_FEASIBILITY_PATH = MINING_CLASSIFICATION_DIR / 'classification_predictions.csv'
CLASSIFICATION_FEASIBILITY_FIG_PATH = MINING_FIGURES_DIR / 'classification_feasibility.csv'

# 关联规则
ASSOCIATION_RULES_PATH = MINING_ASSOCIATION_DIR / 'association_rules.csv'
ASSOCIATION_RULES_FIG_PATH = MINING_FIGURES_DIR / 'association_rules.csv'
INTERPRETED_RULES_PATH = MINING_FIGURES_DIR / 'interpreted_rules.csv'
FREQUENT_ITEMSETS_PATH = MINING_ASSOCIATION_DIR / 'frequent_itemsets.csv'

# 模型元数据
MODEL_METADATA_PATH = MINING_MODELS_DIR / 'model_metadata.json'
MODEL_METADATA_FIG_PATH = MINING_FIGURES_DIR / 'model_metadata.json'

# 清洗日志
CLEANING_LOG_PATH = CLEANING_LOGS_DIR / '数据清洗日志.csv'
FIELD_MAPPING_PATH = DATA_QUALITY_DIR / '字段名称映射.csv'

# 图片
CLUSTER_PCA_PATH = MINING_FIGURES_DIR / 'cluster_pca.png'
CLUSTER_ELBOW_PATH = MINING_FIGURES_DIR / 'cluster_elbow.png'
CLUSTER_SILHOUETTE_PATH = MINING_FIGURES_DIR / 'cluster_silhouette.png'
CLUSTER_SIZE_PATH = MINING_FIGURES_DIR / 'cluster_size.png'
CLUSTER_PROFILE_PATH = MINING_FIGURES_DIR / 'cluster_profile.png'
CONFUSION_MATRIX_PATH = MINING_FIGURES_DIR / 'confusion_matrix.png'
ROC_CURVE_PATH = MINING_FIGURES_DIR / 'roc_curve.png'
FEATURE_IMPORTANCE_PATH = MINING_FIGURES_DIR / 'feature_importance.png'
MODEL_COMPARISON_PATH = MINING_FIGURES_DIR / 'model_comparison.png'
ASSOCIATION_RULES_PNG_PATH = MINING_FIGURES_DIR / 'association_rules.png'


def ensure_dirs() -> None:
    """确保所有输出目录存在"""
    for d in [LOGS_DIR]:
        d.mkdir(parents=True, exist_ok=True)


ensure_dirs()
