"""
预检脚本
检查 Web 应用运行所需的所有文件和数据一致性。
退出码 1 表示严重问题。
"""

import sys
from pathlib import Path
from typing import List, Tuple

# 添加项目根目录到路径
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.app.config import (
    WIDE_TABLE_PATH, DATABASE_PATH,
    CLUSTER_SUMMARY_PATH, CLASSIFICATION_FEASIBILITY_PATH,
    ASSOCIATION_RULES_PATH, MODEL_METADATA_PATH,
    CLEANING_LOG_PATH,
    MINING_FIGURES_DIR, MINING_MODELS_DIR,
    MINING_CLUSTERING_DIR, MINING_CLASSIFICATION_DIR, MINING_ASSOCIATION_DIR,
    MINING_DIR,
)


def check_file(path: Path, label: str, critical: bool = True) -> Tuple[bool, str]:
    """检查文件是否存在"""
    exists = path.exists()
    status = "[PASS]" if exists else ("[FAIL] [严重]" if critical else "[WARN] [警告]")
    if exists:
        size = path.stat().st_size / 1024
        return True, f"{status} {label}: {path.name} ({size:.1f} KB)"
    else:
        level = "严重" if critical else "警告"
        return not critical, f"{status} {label}: {path.name} 不存在 ({level})"


def check_directory(path: Path, label: str, critical: bool = True) -> Tuple[bool, str]:
    """检查目录是否存在"""
    exists = path.exists() and path.is_dir()
    status = "[PASS]" if exists else ("[FAIL] [严重]" if critical else "[WARN] [警告]")
    level = "严重" if critical else "警告"
    return (True if exists else not critical), f"{status} {label}: {'存在' if exists else f'不存在 ({level})'}"


def run_checks() -> List[str]:
    """运行所有预检检查"""
    results = []
    all_pass = True

    print("=" * 60)
    print("  天猫双11数据仓库与挖掘系统 - Web 预检")
    print("=" * 60)
    print()

    # 1. 数据文件检查
    print("[1/4] 数据文件检查")
    print("-" * 40)

    checks = [
        (WIDE_TABLE_PATH, "分析宽表"),
        (DATABASE_PATH, "SQLite 数据库"),
        (CLEANING_LOG_PATH, "清洗日志"),
    ]
    for path, label in checks:
        ok, msg = check_file(path, label)
        results.append(msg)
        if not ok:
            all_pass = False

    print()

    # 2. 挖掘结果检查
    print("[2/4] 数据挖掘结果检查")
    print("-" * 40)

    mining_checks = [
        (CLUSTER_SUMMARY_PATH, "聚类结果摘要"),
        (CLASSIFICATION_FEASIBILITY_PATH, "分类可行性评估"),
        (ASSOCIATION_RULES_PATH, "关联规则"),
        (MODEL_METADATA_PATH, "模型元数据"),
    ]
    for path, label in mining_checks:
        ok, msg = check_file(path, label)
        results.append(msg)
        if not ok:
            all_pass = False

    print()

    # 3. 模型文件检查
    print("[3/4] 模型文件检查")
    print("-" * 40)

    model_checks = [
        (MINING_MODELS_DIR / 'kmeans_model.joblib', "KMeans 聚类模型"),
        (MINING_MODELS_DIR / 'clustering_scaler.joblib', "聚类标准化器"),
        (MINING_MODELS_DIR / 'pca_model.joblib', "PCA 降维模型"),
        (MINING_MODELS_DIR / 'best_classifier.joblib', "最佳分类器"),
        (MINING_MODELS_DIR / 'model_metadata.json', "模型元数据"),
    ]
    for path, label in model_checks:
        ok, msg = check_file(path, label)
        results.append(msg)
        if not ok:
            all_pass = False

    print()

    # 4. 目录结构检查
    print("[4/4] 目录结构检查")
    print("-" * 40)

    dir_checks = [
        (MINING_DIR, "数据挖掘目录"),
        (MINING_MODELS_DIR, "模型存储目录"),
        (MINING_CLUSTERING_DIR, "聚类结果目录"),
        (MINING_CLASSIFICATION_DIR, "分类结果目录"),
        (MINING_ASSOCIATION_DIR, "关联规则目录"),
        (MINING_FIGURES_DIR, "挖掘图表目录"),
    ]
    for path, label in dir_checks:
        ok, msg = check_directory(path, label)
        results.append(msg)
        if not ok:
            all_pass = False

    print()
    print("=" * 60)

    if all_pass:
        print("  预检结果: [PASS] 全部通过")
        print(f"  {sum(1 for r in results if '[PASS]' in r)}/{len(results)} 项检查通过")
    else:
        print("  预检结果: [FAIL] 存在严重问题")
        for r in results:
            if '[FAIL]' in r:
                print(f"    {r}")
        print(f"  {sum(1 for r in results if '[PASS]' in r)}/{len(results)} 项检查通过")

    print("=" * 60)
    return results, all_pass


def main():
    _, all_pass = run_checks()
    sys.exit(0 if all_pass else 1)


if __name__ == '__main__':
    main()
