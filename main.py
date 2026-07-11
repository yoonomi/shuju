"""
天猫双11运动户外商品数据仓库构建与销售潜力挖掘分析系统
项目主入口
"""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description='天猫双11运动户外商品数据仓库构建与销售潜力挖掘分析系统'
    )
    parser.add_argument('--mode', type=str, default='etl',
                        choices=['etl', 'app', 'notebook'],
                        help='运行模式: etl=执行ETL, app=启动Web应用, notebook=提示使用Notebook')
    args = parser.parse_args()

    if args.mode == 'etl':
        from src.etl.pipeline import run_etl_pipeline
        project_root = Path(__file__).parent
        raw_path = str(project_root / 'data' / 'raw' / 'pconlinebest20141111list.xls')
        db_path = str(project_root / 'data' / 'warehouse' / 'database' / 'product_warehouse.db')
        output_dir = str(project_root / 'data' / 'interim')
        run_etl_pipeline(raw_path, db_path, output_dir)

    elif args.mode == 'app':
        print("启动Web应用...")
        print("请使用: python src/app/app.py")

    elif args.mode == 'notebook':
        print("请打开 notebooks/ 目录下的Jupyter Notebook按顺序执行:")
        print("  01_原始数据探索与质量评估.ipynb")
        print("  02_数据清洗与治理.ipynb")
        print("  03_数据仓库设计与建模.ipynb")
        print("  04_ETL流程实现.ipynb")
        print("  05_数据挖掘建模.ipynb")
        print("  06_可视化与结果分析.ipynb")


if __name__ == '__main__':
    main()
