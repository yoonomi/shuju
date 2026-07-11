"""
清洗日志记录模块
- 记录每个清洗步骤的详细操作
- 同时输出 CSV 和 XLSX 格式日志
"""

import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Optional


class CleaningLogger:
    """
    清洗日志记录器。
    
    记录每个清洗步骤的：
    - step_id: 步骤编号
    - step_name: 步骤名称
    - field_name: 操作字段
    - operation: 操作类型
    - before_count: 操作前记录数
    - after_count: 操作后记录数
    - affected_count: 影响记录数
    - missing_before: 操作前缺失值数
    - missing_after: 操作后缺失值数
    - rule_description: 规则说明
    - execution_time: 执行耗时(秒)
    - timestamp: 时间戳
    """
    
    def __init__(self, csv_path: Optional[str] = None, xlsx_path: Optional[str] = None):
        base_dir = Path(__file__).parents[2] / 'reports' / 'cleaning_logs'
        self.csv_path = csv_path or str(base_dir / '数据清洗日志.csv')
        self.xlsx_path = xlsx_path or str(base_dir / '数据清洗日志.xlsx')
        self.entries: list = []
        self._step_counter = 0

    def log(self, step_name: str, field_name: str, operation: str,
            before_count: int = 0, after_count: int = 0,
            affected_count: int = 0, missing_before: int = 0,
            missing_after: int = 0, rule_description: str = '',
            execution_time: float = 0.0):
        """记录一个清洗步骤"""
        self._step_counter += 1
        self.entries.append({
            'step_id': self._step_counter,
            'step_name': step_name,
            'field_name': field_name,
            'operation': operation,
            'before_count': before_count,
            'after_count': after_count,
            'affected_count': affected_count if affected_count > 0 else before_count - after_count,
            'missing_before': missing_before,
            'missing_after': missing_after,
            'rule_description': rule_description,
            'execution_time': round(execution_time, 3),
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        })

    def save(self):
        """保存日志为 CSV 和 XLSX"""
        if not self.entries:
            return
        
        df = pd.DataFrame(self.entries)
        log_dir = Path(self.csv_path).parent
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # CSV
        df.to_csv(self.csv_path, index=False, encoding='utf-8-sig')
        
        # XLSX
        with pd.ExcelWriter(self.xlsx_path, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='cleaning_log', index=False)
        
        print(f"  清洗日志已保存: CSV={self.csv_path}, XLSX={self.xlsx_path}")
    
    def get_summary(self) -> pd.DataFrame:
        """获取日志摘要"""
        if not self.entries:
            return pd.DataFrame()
        return pd.DataFrame(self.entries)
