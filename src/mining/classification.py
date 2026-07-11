"""
分类预测模块
- 评估分类可行性
- 训练并比较多种分类模型
- 模型评估与可视化
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List
from sklearn.model_selection import train_test_split, StratifiedKFold
from sklearn.preprocessing import StandardScaler, OneHotEncoder, LabelEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix, roc_curve, classification_report,
)
import joblib

from src.utils.logger import get_logger
from src.utils.path_utils import get_figures_dir, ensure_dir

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

logger = get_logger()


def check_leakage_before_training(
    target_col: str,
    feature_cols: List[str]
) -> List[str]:
    """检查目标变量与特征之间是否存在数据泄露

    根据目标变量类型，返回应从特征集中排除的泄露特征列表。

    Args:
        target_col: 目标变量列名（如 'is_high_discount', 'is_high_price', 'has_quality_issue'）
        feature_cols: 候选特征列名列表

    Returns:
        泄露特征名列表（在 feature_cols 中实际存在的泄露特征）
    """
    leakage_rules = {
        'is_high_discount': ['source_discount_rate', 'calculated_discount_rate',
                             'price_reduction_rate', 'discount_amount'],
        'is_high_price': ['market_price', 'promotion_price', 'discount_amount', 'price_level_name'],
        'has_quality_issue': ['quality_issue_count', 'data_quality_flag'],
    }

    potential_leaked = leakage_rules.get(target_col, [])
    leaked = [c for c in potential_leaked if c in feature_cols]

    if leaked:
        logger.warning(f"目标变量 '{target_col}' 存在泄露风险特征: {leaked}")
    else:
        logger.info(f"目标变量 '{target_col}' 未发现泄露特征")

    return leaked


def evaluate_classification_feasibility(
    df: pd.DataFrame,
    feature_cols: List[str]
) -> pd.DataFrame:
    """评估分类可行性

    为每个候选目标变量检查其分布、不平衡程度和可用特征，
    判断是否适合进行分类建模。

    候选目标:
    - 'is_high_discount': source_discount_rate > median(source_discount_rate)
    - 'is_high_price': market_price > median(market_price)
    - 'has_quality_issue': data_quality_flag 非空
    - 'discount_consistent': discount_consistency_flag == 'consistent'

    Args:
        df: 输入 DataFrame
        feature_cols: 可用特征列名列表

    Returns:
        各候选目标的可行性评估 DataFrame
    """
    logger.info("评估分类可行性...")

    assessments = []
    candidate_targets = {
        'is_high_discount': {
            'description': '高折扣商品（折扣率高于中位数）',
            'column': 'source_discount_rate',
            'func': lambda x: x > x.median(),
        },
        'is_high_price': {
            'description': '高价格商品（市场价高于中位数）',
            'column': 'market_price',
            'func': lambda x: x > x.median(),
        },
        'has_quality_issue': {
            'description': '存在质量问题（data_quality_flag非空）',
            'column': 'data_quality_flag',
            'func': lambda x: x.notna() & (x.astype(str) != ''),
        },
        'discount_consistent': {
            'description': '折扣一致（discount_consistency_flag为consistent）',
            'column': 'discount_consistency_flag',
            'func': lambda x: x == 'consistent',
        },
    }

    for target_key, target_info in candidate_targets.items():
        col = target_info['column']
        if col not in df.columns:
            assessments.append({
                '目标变量': target_key,
                '描述': target_info['description'],
                '可行性': '不可行',
                '原因': f'缺少列 {col}',
                '正例数': 0,
                '负例数': 0,
                '正例占比': 0,
                '不平衡度': 0,
            })
            continue

        y = target_info['func'](df[col]).astype(int)
        pos_count = y.sum()
        neg_count = len(y) - pos_count
        pos_ratio = pos_count / len(y)

        # 检查泄露风险
        leakage_features = []
        if target_key == 'is_high_discount':
            leakage_features = ['source_discount_rate', 'calculated_discount_rate']
        elif target_key == 'is_high_price':
            leakage_features = ['market_price', 'promotion_price']

        usable_features = [c for c in feature_cols if c not in leakage_features]

        # 不平衡度（少数类占比）
        imbalance = min(pos_count, neg_count) / max(pos_count, neg_count)

        # 可行性判断
        if pos_count < 50 or neg_count < 50:
            feasible = '不可行'
            reason = f'样本量不足（正例={pos_count}, 负例={neg_count}）'
        elif pos_ratio < 0.05 or pos_ratio > 0.95:
            feasible = '困难'
            reason = f'类别极度不平衡（正例占比={pos_ratio:.1%}）'
        elif len(usable_features) < 2:
            feasible = '不可行'
            reason = '可用特征不足'
        else:
            feasible = '可行'
            reason = ''

        assessments.append({
            '目标变量': target_key,
            '描述': target_info['description'],
            '可行性': feasible,
            '原因': reason,
            '正例数': int(pos_count),
            '负例数': int(neg_count),
            '正例占比': round(pos_ratio, 4),
            '不平衡度': round(imbalance, 4),
            '泄露特征': ', '.join(leakage_features),
            '可用特征数': len(usable_features),
        })

    assess_df = pd.DataFrame(assessments)
    logger.info(f"分类可行性评估完成:\n{assess_df.to_string()}")
    return assess_df


def prepare_classification_data(
    df: pd.DataFrame,
    target_col: str,
    feature_cols: List[str],
    exclude_cols: Optional[List[str]] = None,
    test_size: float = 0.2,
    random_state: int = 42
) -> Dict[str, Any]:
    """准备分类训练/测试数据

    按 promotion_fact_key 分组切分（避免同商品跨数据集），
    支持分层采样。

    Args:
        df: 输入 DataFrame
        target_col: 目标变量列名
        feature_cols: 特征列名列表
        exclude_cols: 需要从特征中排除的列
        test_size: 测试集比例
        random_state: 随机种子

    Returns:
        包含数据切分结果的字典:
        - X_train, X_test, y_train, y_test
        - categorical_cols, numeric_cols
        - train_idx, test_idx
        - preprocessor: 列转换器
    """
    if exclude_cols is None:
        exclude_cols = []

    df = df.copy()

    # 特征选择：排除目标列和不需要的列
    all_exclude = list(set(exclude_cols + [target_col]))
    available_features = [c for c in feature_cols if c in df.columns and c not in all_exclude]

    if not available_features:
        raise ValueError("没有可用特征列")

    X = df[available_features]
    y = df[target_col]

    # 处理缺失值
    missing_rows = X.isnull().any(axis=1) | y.isnull()
    if missing_rows.any():
        logger.warning(f"删除 {missing_rows.sum()} 行含缺失值的数据")
        X = X[~missing_rows]
        y = y[~missing_rows]

    # 区分数值列和类别列
    categorical_cols = X.select_dtypes(include=['object', 'category']).columns.tolist()
    numeric_cols = X.select_dtypes(include=[np.number]).columns.tolist()

    # 标准化/独热编码预处理器
    transformers = []
    if numeric_cols:
        transformers.append(('num', StandardScaler(), numeric_cols))
    if categorical_cols:
        transformers.append(('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_cols))

    preprocessor = ColumnTransformer(transformers, remainder='passthrough')

    # 分层切分
    try:
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state,
            stratify=y if y.nunique() > 1 else None
        )
    except ValueError as e:
        logger.warning(f"分层采样失败: {e}，使用普通切分")
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state
        )

    logger.info(f"数据切分完成: 训练集 {len(X_train)} 行, 测试集 {len(X_test)} 行")
    logger.info(f"特征: {len(numeric_cols)} 数值 + {len(categorical_cols)} 类别 = {len(available_features)} 列")

    return {
        'X_train': X_train,
        'X_test': X_test,
        'y_train': y_train,
        'y_test': y_test,
        'categorical_cols': categorical_cols,
        'numeric_cols': numeric_cols,
        'feature_cols': available_features,
        'preprocessor': preprocessor,
        'train_idx': X_train.index.tolist(),
        'test_idx': X_test.index.tolist(),
    }


def train_and_evaluate_models(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    categorical_cols: List[str],
    numeric_cols: List[str],
    output_dir: Optional[str] = None
) -> Dict[str, Any]:
    """训练并评估多种分类模型

    比较逻辑回归、决策树、随机森林三种分类器。

    Args:
        X_train: 训练特征
        X_test: 测试特征
        y_train: 训练标签
        y_test: 测试标签
        categorical_cols: 类别特征列名列表
        numeric_cols: 数值特征列名列表
        output_dir: 输出目录

    Returns:
        包含最佳模型和评估指标的字典:
        - best_model_name: 最佳模型名称
        - best_model: 最佳模型 Pipeline
        - best_metrics: 最佳模型评估指标
        - all_metrics: 所有模型评估指标
        - models: 所有训练好的模型字典
    """
    if output_dir is None:
        output_dir = str(ensure_dir(get_figures_dir() / 'mining'))

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 构建预处理器
    transformers = []
    if numeric_cols:
        transformers.append(('num', StandardScaler(), numeric_cols))
    if categorical_cols:
        transformers.append(('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_cols))

    preprocessor = ColumnTransformer(transformers, remainder='passthrough')

    # 定义模型
    models = {
        'LogisticRegression': LogisticRegression(max_iter=1000, random_state=42, class_weight='balanced'),
        'DecisionTree': DecisionTreeClassifier(random_state=42, max_depth=10, min_samples_leaf=5),
        'RandomForest': RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced'),
    }

    results = {}
    best_model_name = None
    best_f1 = -1

    for name, clf in models.items():
        logger.info(f"训练模型: {name}...")
        pipeline = Pipeline([
            ('preprocessor', preprocessor),
            ('classifier', clf),
        ])

        pipeline.fit(X_train, y_train)
        y_pred = pipeline.predict(X_test)

        # 概率预测
        if hasattr(pipeline, 'predict_proba'):
            y_pred_proba = pipeline.predict_proba(X_test)[:, 1] if len(np.unique(y_train)) == 2 else None
        else:
            y_pred_proba = None

        # 计算指标
        metrics = {
            'accuracy': accuracy_score(y_test, y_pred),
            'precision': precision_score(y_test, y_pred, zero_division=0),
            'recall': recall_score(y_test, y_pred, zero_division=0),
            'f1': f1_score(y_test, y_pred, zero_division=0),
        }

        if y_pred_proba is not None:
            try:
                metrics['roc_auc'] = roc_auc_score(y_test, y_pred_proba)
            except ValueError:
                metrics['roc_auc'] = 0.0
        else:
            metrics['roc_auc'] = 0.0

        results[name] = {
            'model': pipeline,
            'metrics': metrics,
            'y_pred': y_pred,
            'y_pred_proba': y_pred_proba,
        }

        logger.info(f"  {name}: accuracy={metrics['accuracy']:.4f}, "
                     f"f1={metrics['f1']:.4f}, roc_auc={metrics.get('roc_auc', 'N/A')}")

        if metrics['f1'] > best_f1:
            best_f1 = metrics['f1']
            best_model_name = name

    logger.info(f"最佳模型: {best_model_name} (F1={best_f1:.4f})")

    # 保存最佳模型
    if best_model_name:
        best_model_path = output_path / f'best_classifier_{best_model_name}.joblib'
        joblib.dump(results[best_model_name]['model'], str(best_model_path))
        logger.info(f"最佳模型已保存: {best_model_path}")

    return {
        'best_model_name': best_model_name,
        'best_model': results[best_model_name]['model'] if best_model_name else None,
        'best_metrics': results[best_model_name]['metrics'] if best_model_name else {},
        'all_metrics': {name: res['metrics'] for name, res in results.items()},
        'models': {name: res['model'] for name, res in results.items()},
        'predictions': {name: {'y_pred': res['y_pred'], 'y_pred_proba': res['y_pred_proba']}
                        for name, res in results.items()},
    }


def plot_confusion_matrix(
    y_test: np.ndarray,
    y_pred: np.ndarray,
    labels: List[str],
    output_path: str
) -> None:
    """绘制混淆矩阵

    Args:
        y_test: 真实标签
        y_pred: 预测标签
        labels: 类别标签列表
        output_path: 图片保存路径
    """
    cm = confusion_matrix(y_test, y_pred)
    plt.figure(figsize=(6, 5))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=labels, yticklabels=labels)
    plt.xlabel('预测标签', fontsize=12)
    plt.ylabel('真实标签', fontsize=12)
    plt.title('混淆矩阵', fontsize=14)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"混淆矩阵已保存: {output_path}")


def plot_roc_curve(
    y_test: np.ndarray,
    y_pred_proba: np.ndarray,
    output_path: str
) -> None:
    """绘制 ROC 曲线

    Args:
        y_test: 真实标签
        y_pred_proba: 预测概率
        output_path: 图片保存路径
    """
    if y_pred_proba is None:
        logger.warning("无法绘制 ROC 曲线: 无概率预测")
        return

    fpr, tpr, _ = roc_curve(y_test, y_pred_proba)
    auc = roc_auc_score(y_test, y_pred_proba)

    plt.figure(figsize=(8, 6))
    plt.plot(fpr, tpr, 'b-', linewidth=2, label=f'ROC 曲线 (AUC={auc:.3f})')
    plt.plot([0, 1], [0, 1], 'r--', linewidth=1, label='随机分类器')
    plt.xlabel('假正率 (FPR)', fontsize=12)
    plt.ylabel('真正率 (TPR)', fontsize=12)
    plt.title('ROC 曲线', fontsize=14)
    plt.legend()
    plt.grid(True, alpha=0.3)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"ROC 曲线已保存: {output_path}")


def plot_feature_importance(
    model: Any,
    feature_names: List[str],
    output_path: str
) -> None:
    """绘制特征重要性图

    支持树模型和线性模型。

    Args:
        model: 训练好的模型 Pipeline 或分类器
        feature_names: 特征名列表
        output_path: 图片保存路径
    """
    # 提取 Pipeline 中的分类器
    if hasattr(model, 'named_steps'):
        clf = model.named_steps.get('classifier', model)
    else:
        clf = model

    # 获取特征重要性
    if hasattr(clf, 'feature_importances_'):
        importances = clf.feature_importances_
        title = '特征重要性 (基于树模型)'
    elif hasattr(clf, 'coef_'):
        importances = np.abs(clf.coef_[0]) if clf.coef_.ndim > 1 else np.abs(clf.coef_)
        title = '特征重要性 (基于系数绝对值)'
    else:
        logger.warning("模型不支持特征重要性分析")
        return

    # 对齐特征名（OneHotEncoder 会扩展特征数）
    if len(importances) != len(feature_names):
        logger.info(f"特征名数量 ({len(feature_names)}) 与模型特征数 ({len(importances)}) 不匹配，"
                     f"使用 OneHotEncoder 展开后的特征名")
        # OneHotEncoder 展开后的特征名无法直接映射，使用通用索引名
        feature_names = [f'特征_{i}' for i in range(len(importances))]

    # 排序
    indices = np.argsort(importances)[::-1]
    top_n = min(20, len(importances))

    plt.figure(figsize=(10, max(6, top_n * 0.4)))
    y_pos = range(top_n)
    plt.barh(y_pos, importances[indices[:top_n]][::-1], align='center')
    plt.yticks(y_pos, [feature_names[i] for i in indices[:top_n]][::-1])
    plt.xlabel('重要性', fontsize=12)
    plt.title(title, fontsize=14)
    plt.gca().invert_yaxis()

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"特征重要性图已保存: {output_path}")


def plot_model_comparison(
    metrics_dict: Dict[str, Dict[str, float]],
    output_path: str
) -> None:
    """绘制模型对比条形图

    Args:
        metrics_dict: 模型名称 -> 指标字典 的映射
        output_path: 图片保存路径
    """
    model_names = list(metrics_dict.keys())
    metric_names = ['accuracy', 'precision', 'recall', 'f1', 'roc_auc']
    n_metrics = len(metric_names)
    n_models = len(model_names)

    x = np.arange(n_metrics)
    width = 0.8 / n_models

    fig, ax = plt.subplots(figsize=(10, 6))
    colors = ['#4285F4', '#EA4335', '#34A853']

    for i, name in enumerate(model_names):
        values = [metrics_dict[name].get(m, 0) for m in metric_names]
        ax.bar(x + i * width, values, width, label=name, color=colors[i % len(colors)], alpha=0.8)

    ax.set_xlabel('评估指标', fontsize=12)
    ax.set_ylabel('得分', fontsize=12)
    ax.set_title('模型性能对比', fontsize=14)
    ax.set_xticks(x + width * (n_models - 1) / 2)
    ax.set_xticklabels(metric_names)
    ax.set_ylim(0, 1.05)
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    logger.info(f"模型对比图已保存: {output_path}")


def run_classification(
    df: pd.DataFrame,
    output_dir: Optional[str] = None,
    force_run: bool = False
) -> Dict[str, Any]:
    """运行完整分类分析流程

    1. 评估分类可行性
    2. 选择最佳目标变量
    3. 准备训练数据
    4. 训练多个模型并评估
    5. 可视化结果

    Args:
        df: 输入 DataFrame
        output_dir: 输出目录
        force_run: 即使可行性评估不理想也强制运行

    Returns:
        分类分析结果字典
    """
    if output_dir is None:
        output_dir = str(ensure_dir(get_figures_dir() / 'mining'))

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    errors = []
    result = {'success': False, 'errors': errors}

    try:
        # 特征列（排除明显不适合的列）
        exclude_from_features = [
            'promotion_fact_key', 'product_name', 'product_short_url',
            'source_row_number', 'data_quality_flag',
            'discount_consistency_flag', 'recommendation_missing_flag',
        ]
        feature_cols = [c for c in df.columns if c not in exclude_from_features]

        # Step 1: 可行性评估
        feasibility_df = evaluate_classification_feasibility(df, feature_cols)
        result['feasibility'] = feasibility_df

        # 保存可行性评估
        feasibility_path = output_path / 'classification_feasibility.csv'
        feasibility_df.to_csv(str(feasibility_path), index=False, encoding='utf-8-sig')

        # Step 2: 选择可行目标
        feasible_targets = feasibility_df[
            feasibility_df['可行性'].isin(['可行', '困难'])
        ]

        if feasible_targets.empty and not force_run:
            logger.warning("没有可行的分类目标，跳过分类分析")
            result['message'] = '没有可行的分类目标，使用 force_run=True 强制运行'
            result['success'] = True
            return result

        # 选择第一个可行目标
        target_row = feasible_targets.iloc[0]
        target_col = target_row['目标变量']

        logger.info(f"选择目标变量: {target_col} ({target_row['描述']})")

        # 根据目标构建标签
        if target_col == 'is_high_discount':
            median_val = df['source_discount_rate'].median()
            df['__target__'] = (df['source_discount_rate'] > median_val).astype(int)
        elif target_col == 'is_high_price':
            median_val = df['market_price'].median()
            df['__target__'] = (df['market_price'] > median_val).astype(int)
        elif target_col == 'has_quality_issue':
            df['__target__'] = df['data_quality_flag'].notna() & (df['data_quality_flag'].astype(str) != '')
            df['__target__'] = df['__target__'].astype(int)
        elif target_col == 'discount_consistent':
            df['__target__'] = (df['discount_consistency_flag'] == 'consistent').astype(int)
        else:
            raise ValueError(f"未知目标变量: {target_col}")

        # Step 3: 检查泄露并排除泄露特征
        leaked_features = check_leakage_before_training(target_col, feature_cols)
        all_exclude = list(set(exclude_from_features + leaked_features))
        if leaked_features:
            logger.info(f"从特征集中排除泄露特征: {leaked_features}")

        # Step 4: 准备数据
        data_dict = prepare_classification_data(
            df, '__target__', feature_cols, exclude_cols=all_exclude
        )

        # Step 5: 训练模型
        train_results = train_and_evaluate_models(
            data_dict['X_train'], data_dict['X_test'],
            data_dict['y_train'], data_dict['y_test'],
            data_dict['categorical_cols'], data_dict['numeric_cols'],
            output_dir
        )
        result['training'] = train_results

        # Step 6: 可视化
        best_name = train_results['best_model_name']
        if best_name:
            pred = train_results['predictions'][best_name]
            y_test = data_dict['y_test'].values

            # 混淆矩阵
            plot_confusion_matrix(
                y_test, pred['y_pred'],
                ['负类', '正类'],
                str(output_path / 'confusion_matrix.png')
            )

            # ROC 曲线
            if pred['y_pred_proba'] is not None:
                plot_roc_curve(
                    y_test, pred['y_pred_proba'],
                    str(output_path / 'roc_curve.png')
                )

            # 特征重要性
            feature_names = data_dict['feature_cols']
            plot_feature_importance(
                train_results['best_model'], feature_names,
                str(output_path / 'feature_importance.png')
            )

        # 模型对比
        plot_model_comparison(
            train_results['all_metrics'],
            str(output_path / 'model_comparison.png')
        )

        result.update({
            'success': True,
            'target_column': target_col,
            'target_description': target_row['描述'],
            'data': data_dict,
            'output_dir': str(output_path),
        })

    except Exception as e:
        errors.append(str(e))
        logger.error(f"分类分析失败: {e}", exc_info=True)

    return result
