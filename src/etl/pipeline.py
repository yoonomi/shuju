"""
ETL主流程编排模块
- 串联 Extract -> Transform -> Load 全过程
"""

from pathlib import Path
from .extract import extract_data
from .transform import transform_data
from .load import load_to_warehouse
from .cleaning_logger import CleaningLogger


def run_etl_pipeline(raw_path: str, db_path: str = None, output_dir: str = None):
    """执行完整ETL流程"""
    logger = CleaningLogger()
    print("=" * 60)
    print("开始执行ETL流程...")
    print("=" * 60)

    # Step 1: Extract
    print("\n[Step 1/3] 数据抽取...")
    raw_df = extract_data(raw_path)
    logger.log('extract', '加载原始数据', 0, len(raw_df), f'从{raw_path}加载')
    print(f"  加载 {len(raw_df)} 条记录")

    # Step 2: Transform
    print("\n[Step 2/3] 数据转换...")
    dims, fact = transform_data(raw_df, logger)

    # 保存中间数据
    if output_dir:
        interim_path = Path(output_dir) / 'merged_raw_data.csv'
        raw_df.to_csv(interim_path, index=False, encoding='utf-8-sig')
        print(f"  中间数据已保存: {interim_path}")

    # Step 3: Load
    print("\n[Step 3/3] 数据加载...")
    load_to_warehouse(dims, fact, db_path, logger)

    logger.save()
    print("\n" + "=" * 60)
    print("ETL流程执行完成！")
    print("=" * 60)

    return dims, fact


if __name__ == '__main__':
    project_root = Path(__file__).parents[2]
    raw_path = str(project_root / 'data' / 'raw' / 'pconlinebest20141111list.xls')
    db_path = str(project_root / 'data' / 'warehouse' / 'database' / 'product_warehouse.db')
    output_dir = str(project_root / 'data' / 'interim')
    run_etl_pipeline(raw_path, db_path, output_dir)
