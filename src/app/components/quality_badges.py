"""
质量标记徽章组件
将质量标记代码翻译为中文，并以彩色徽章形式展示。
"""

from typing import Dict, Optional


# 解析状态映射
PARSE_STATUS_MAP: Dict[str, str] = {
    'success': '✅ 解析成功',
    'clean_float': '✅ 浮点数解析',
    'cleaned_extracted': '✅ 提取后解析',
    'missing': '❌ 缺失',
    'invalid': '❌ 无效值',
    'dash_marker': '⚠️ 占位符',
    'text_only': '⚠️ 纯文本',
    'percentage': '✅ 百分比',
    'decimal': '✅ 小数',
    'plain_numeric': '✅ 数值',
}

# 折扣一致性映射
CONSISTENCY_MAP: Dict[str, str] = {
    'consistent': '✅ 一致',
    'inconsistent': '⚠️ 不一致',
    'missing_price': '❌ 价格缺失',
    'missing_discount': '❌ 折扣缺失',
    'missing_rate': '❌ 折扣率缺失',
    'inconsistent_calculation': '⚠️ 计算不一致',
    'no_source_rate': 'ℹ️ 无原始折扣率',
}

# 数据质量标记映射
QUALITY_FLAG_MAP: Dict[str, str] = {
    'price_anomaly': '💰 价格异常',
    'discount_anomaly': '🏷️ 折扣异常',
    'stock_anomaly': '📦 库存异常',
    'missing_recommendation': '📝 推荐理由缺失',
    'multiple_issues': '🔴 多问题',
}


def translate_parse_status(status: Optional[str]) -> str:
    """将解析状态代码翻译为中文"""
    if status is None or str(status) == 'nan' or status == '':
        return '未知'
    return PARSE_STATUS_MAP.get(str(status), str(status))


def translate_consistency_flag(flag: Optional[str]) -> str:
    """将折扣一致性标记翻译为中文"""
    if flag is None or str(flag) == 'nan' or flag == '':
        return '未知'
    return CONSISTENCY_MAP.get(str(flag), str(flag))


def translate_quality_flag(flag: Optional[str]) -> str:
    """将数据质量标记翻译为中文"""
    if flag is None or str(flag) == 'nan' or flag == '':
        return '✅ 无质量问题'
    return QUALITY_FLAG_MAP.get(str(flag), str(flag))


def badge_html(text: str, color: str = 'blue') -> str:
    """生成彩色徽章 HTML"""
    color_map = {
        'green': '#27ae60',
        'red': '#e74c3c',
        'orange': '#f39c12',
        'blue': '#3498db',
        'gray': '#95a5a6',
    }
    bg = color_map.get(color, color_map['blue'])
    return f'<span style="background:{bg};color:white;padding:2px 8px;border-radius:10px;font-size:0.85em;">{text}</span>'
