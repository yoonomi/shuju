"""
关联规则分析模块
- 使用 mlxtend Apriori 算法挖掘商品属性间的关联规则
- 规则筛选、解读与可视化
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Optional, Dict, Any, List
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder

from src.utils.logger import get_logger
from src.utils.path_utils import get_figures_dir, ensure_dir

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

logger = get_logger()

# 默认用于关联规则的类别列
DEFAULT_CATEGORY_COLS = [
    'category_name',
    'price_level_name',
    'discount_type',
    'stock_status',
    'discount_consistency_flag',
]


def prepare_transaction_data(
    df: pd.DataFrame,
    cat_cols: Optional[List[str]] = None
) -> pd.DataFrame:
    """将类别属性转换为事务格式（One-Hot 编码）

    将指定的类别列格式化为 "ATTR=value" 格式，
    使用 TransactionEncoder 转换为布尔型 DataFrame。

    Args:
        df: 输入 DataFrame
        cat_cols: 用于关联规则的类别列名列表，为 None 时使用默认列表

    Returns:
        布尔型 DataFrame，每列对应一个属性值
    """
    if cat_cols is None:
        cat_cols = DEFAULT_CATEGORY_COLS

    available_cols = [c for c in cat_cols if c in df.columns]
    if not available_cols:
        logger.warning("没有可用的类别列用于关联规则")
        return pd.DataFrame()

    logger.info(f"准备事务数据，类别列: {available_cols}")

    # 构建事务列表
    transactions = []
    for _, row in df.iterrows():
        transaction = []
        for col in available_cols:
            val = row[col]
            if pd.notna(val) and val != '':
                transaction.append(f"{col}={val}")
        transactions.append(transaction)

    # 使用 TransactionEncoder 编码
    te = TransactionEncoder()
    te_array = te.fit_transform(transactions)
    encoded_df = pd.DataFrame(te_array, columns=te.columns_)

    n_items = encoded_df.shape[1]
    n_trans = encoded_df.shape[0]
    avg_items = encoded_df.sum(axis=1).mean()
    logger.info(f"事务编码完成: {n_trans} 个事务, {n_items} 个商品, "
                 f"平均每事务 {avg_items:.2f} 项")

    return encoded_df


def find_frequent_itemsets(
    encoded_df: pd.DataFrame,
    min_support: float = 0.02
) -> pd.DataFrame:
    """发现频繁项集

    使用 mlxtend 的 apriori 算法。

    Args:
        encoded_df: 布尔型事务 DataFrame
        min_support: 最小支持度阈值

    Returns:
        频繁项集 DataFrame，包含 'support' 和 'itemsets' 列
    """
    if encoded_df.empty:
        return pd.DataFrame()

    logger.info(f"挖掘频繁项集 (min_support={min_support})...")

    frequent_itemsets = apriori(
        encoded_df, min_support=min_support, use_colnames=True
    )

    n_itemsets = len(frequent_itemsets)
    max_len = frequent_itemsets['itemsets'].apply(len).max() if n_itemsets > 0 else 0

    logger.info(f"发现 {n_itemsets} 个频繁项集 (最大长度={max_len})")

    if n_itemsets > 0:
        # 按支持度排序
        frequent_itemsets = frequent_itemsets.sort_values('support', ascending=False)
        logger.info(f"最高支持度: {frequent_itemsets['support'].max():.4f}")

    return frequent_itemsets


def generate_rules(
    frequent_itemsets: pd.DataFrame,
    min_confidence: float = 0.5,
    min_lift: float = 1.0
) -> pd.DataFrame:
    """从频繁项集生成关联规则

    使用 mlxtend 的 association_rules 函数。

    Args:
        frequent_itemsets: 频繁项集 DataFrame
        min_confidence: 最小置信度阈值
        min_lift: 最小提升度阈值

    Returns:
        关联规则 DataFrame
    """
    if frequent_itemsets.empty:
        return pd.DataFrame()

    logger.info(f"生成关联规则 (min_confidence={min_confidence}, min_lift={min_lift})...")

    rules = association_rules(
        frequent_itemsets, metric='confidence',
        min_threshold=min_confidence
    )

    if rules.empty:
        logger.warning("没有满足置信度阈值的规则")
        return rules

    # 过滤 lift
    rules = rules[rules['lift'] >= min_lift].copy()

    # 按提升度降序排序
    rules = rules.sort_values('lift', ascending=False).reset_index(drop=True)

    n_rules = len(rules)
    logger.info(f"生成 {n_rules} 条规则 (min_lift={min_lift})")

    return rules


def filter_rules(
    rules: pd.DataFrame,
    max_len: int = 4
) -> pd.DataFrame:
    """筛选和精简关联规则

    移除冗余规则、提升度 <=1 的规则、超过最大长度的规则，
    标记潜在平凡规则。

    Args:
        rules: 关联规则 DataFrame
        max_len: 规则最大项数（前件+后件）

    Returns:
        筛选后的规则 DataFrame
    """
    if rules.empty:
        return rules

    df = rules.copy()

    # 计算规则长度
    df['antecedent_len'] = df['antecedents'].apply(len)
    df['consequent_len'] = df['consequents'].apply(len)
    df['total_len'] = df['antecedent_len'] + df['consequent_len']

    # 过滤长度
    before = len(df)
    df = df[df['total_len'] <= max_len]
    logger.info(f"长度过滤: {before} -> {len(df)} (max_len={max_len})")

    # 过滤 lift <= 1
    before = len(df)
    df = df[df['lift'] > 1.0]
    logger.info(f"Lift 过滤: {before} -> {len(df)}")

    # 标记潜在平凡规则（前件和后件有重叠属性类别）
    def _is_trivial(row):
        ant_cats = {str(item).split('=')[0] for item in row['antecedents']}
        con_cats = {str(item).split('=')[0] for item in row['consequents']}
        return len(ant_cats & con_cats) > 0

    df['is_trivial'] = df.apply(_is_trivial, axis=1)

    # 格式化规则字符串
    df['rule'] = df.apply(
        lambda r: f"{' & '.join(sorted([str(x) for x in r['antecedents']]))} -> "
                  f"{' & '.join(sorted([str(x) for x in r['consequents']]))}",
        axis=1
    )

    df = df.reset_index(drop=True)
    logger.info(f"筛选后剩余 {len(df)} 条规则 ({df['is_trivial'].sum()} 条平凡规则)")

    return df


def interpret_rules(
    rules: pd.DataFrame,
    top_n: int = 20
) -> pd.DataFrame:
    """为规则添加中文解读

    Args:
        rules: 筛选后的规则 DataFrame
        top_n: 返回前 N 条规则

    Returns:
        带解读的规则 DataFrame
    """
    if rules.empty:
        return rules

    df = rules.head(top_n).copy()

    interpretations = []
    for _, row in df.iterrows():
        ant = ' 且 '.join(sorted([str(x) for x in row['antecedents']]))
        con = ' 且 '.join(sorted([str(x) for x in row['consequents']]))

        sup = row['support']
        conf = row['confidence']
        lift = row['lift']

        interp = (
            f"当商品满足 [{ant}] 时，"
            f"有 {conf:.1%} 的概率也满足 [{con}] "
            f"(支持度={sup:.1%}, 提升度={lift:.2f})"
        )
        interpretations.append(interp)

    df['chinese_interpretation'] = interpretations
    df['support'] = df['support'].round(4)
    df['confidence'] = df['confidence'].round(4)
    df['lift'] = df['lift'].round(4)

    return df


def plot_rules(
    rules: pd.DataFrame,
    output_path: str
) -> None:
    """绘制关联规则可视化

    包含两张子图:
    1. 支持度 vs 置信度散点图（颜色编码提升度）
    2. 提升度前 15 条规则的水平条形图

    Args:
        rules: 关联规则 DataFrame
        output_path: 图片保存路径（不含扩展名）
    """
    if rules.empty:
        logger.warning("没有规则可供可视化")
        return

    output_path = Path(str(output_path))
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 图1: 支持度 vs 置信度散点图
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))

    scatter = axes[0].scatter(
        rules['support'], rules['confidence'],
        c=rules['lift'], cmap='viridis', alpha=0.6, s=30
    )
    axes[0].set_xlabel('支持度 (Support)', fontsize=12)
    axes[0].set_ylabel('置信度 (Confidence)', fontsize=12)
    axes[0].set_title('关联规则: 支持度 vs 置信度', fontsize=14)
    plt.colorbar(scatter, ax=axes[0], label='提升度 (Lift)')
    axes[0].grid(True, alpha=0.3)

    # 图2: 提升度 Top 15 水平条形图
    top_rules = rules.nlargest(min(15, len(rules)), 'lift')
    labels = top_rules['rule'].apply(lambda x: x[:50] + '...' if len(x) > 50 else x)

    colors = plt.cm.viridis(top_rules['lift'] / top_rules['lift'].max())
    bars = axes[1].barh(range(len(top_rules)), top_rules['lift'], color=colors)
    axes[1].set_yticks(range(len(top_rules)))
    axes[1].set_yticklabels(labels, fontsize=8)
    axes[1].set_xlabel('提升度 (Lift)', fontsize=12)
    axes[1].set_title('关联规则 Top 15 (按提升度)', fontsize=14)
    axes[1].invert_yaxis()
    axes[1].grid(True, alpha=0.3, axis='x')

    plt.tight_layout()
    plt.savefig(str(output_path), dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"关联规则图已保存: {output_path}")


def run_association_rules(
    df: pd.DataFrame,
    cat_cols: Optional[List[str]] = None,
    min_support: float = 0.02,
    min_confidence: float = 0.5,
    min_lift: float = 1.0,
    output_dir: Optional[str] = None
) -> Dict[str, Any]:
    """运行完整关联规则分析流程

    Args:
        df: 输入 DataFrame
        cat_cols: 类别列名列表
        min_support: 最小支持度
        min_confidence: 最小置信度
        min_lift: 最小提升度
        output_dir: 输出目录

    Returns:
        关联规则分析结果字典
    """
    if output_dir is None:
        output_dir = str(ensure_dir(get_figures_dir() / 'mining'))

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    errors = []
    result = {'success': False, 'errors': errors}

    try:
        # Step 1: 准备事务数据
        encoded_df = prepare_transaction_data(df, cat_cols)
        if encoded_df.empty:
            errors.append("事务数据为空")
            return result

        # Step 2: 发现频繁项集
        frequent_itemsets = find_frequent_itemsets(encoded_df, min_support)
        if frequent_itemsets.empty:
            errors.append(f"未发现频繁项集 (min_support={min_support})")
            result['frequent_itemsets'] = frequent_itemsets
            result['success'] = True
            return result

        # 保存频繁项集
        fi_path = output_path / 'frequent_itemsets.csv'
        fi_export = frequent_itemsets.copy()
        fi_export['itemsets'] = fi_export['itemsets'].apply(lambda x: ', '.join(sorted(x)))
        fi_export.to_csv(str(fi_path), index=False, encoding='utf-8-sig')

        # Step 3: 生成规则
        rules = generate_rules(frequent_itemsets, min_confidence, min_lift)
        if rules.empty:
            result['frequent_itemsets'] = frequent_itemsets
            result['success'] = True
            result['message'] = '没有满足条件的规则'
            return result

        # Step 4: 筛选规则
        filtered_rules = filter_rules(rules, max_len=4)

        # 保存原始规则和筛选后规则
        rules_path = output_path / 'association_rules.csv'
        # 格式化 itemsets 为字符串
        rules_export = rules.copy()
        rules_export['antecedents'] = rules_export['antecedents'].apply(lambda x: ', '.join(sorted(x)))
        rules_export['consequents'] = rules_export['consequents'].apply(lambda x: ', '.join(sorted(x)))
        rules_export.to_csv(str(rules_path), index=False, encoding='utf-8-sig')

        # Step 5: 规则解读
        interpreted_rules = interpret_rules(filtered_rules, top_n=30)
        interp_path = output_path / 'interpreted_rules.csv'
        interpreted_rules.to_csv(str(interp_path), index=False, encoding='utf-8-sig')

        # Step 6: 可视化
        plot_rules(filtered_rules, str(output_path / 'association_rules.png'))

        result.update({
            'success': True,
            'encoded_df_shape': encoded_df.shape,
            'frequent_itemsets': frequent_itemsets,
            'n_frequent_itemsets': len(frequent_itemsets),
            'rules': rules,
            'n_rules': len(rules),
            'filtered_rules': filtered_rules,
            'n_filtered_rules': len(filtered_rules),
            'interpreted_rules': interpreted_rules,
            'output_dir': str(output_path),
            'params': {
                'min_support': min_support,
                'min_confidence': min_confidence,
                'min_lift': min_lift,
            },
        })

        logger.info(f"关联规则分析完成: {len(rules)} 条规则, "
                     f"筛选后 {len(filtered_rules)} 条")

    except Exception as e:
        errors.append(str(e))
        logger.error(f"关联规则分析失败: {e}", exc_info=True)

    return result
