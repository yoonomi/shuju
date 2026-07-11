# 数据挖掘分析报告

生成时间: 2026-07-12 00:12:43

---

## 一、聚类分析

- 聚类数: 5
- 使用特征: ['market_price', 'promotion_price', 'source_discount_rate', 'calculated_discount_rate', 'discount_amount', 'price_reduction_rate']

### 各 K 值评估

- K=2: inertia=33735.00, silhouette=0.9792, CH=5167.40
- K=3: inertia=18493.07, silhouette=0.4838, CH=8375.48
- K=4: inertia=11827.95, silhouette=0.5260, CH=10398.27
- K=5: inertia=9740.92, silhouette=0.5387, CH=9944.51
- K=6: inertia=8081.29, silhouette=0.4673, CH=9953.30
- K=7: inertia=6624.32, silhouette=0.4702, CH=10443.45
- K=8: inertia=5407.23, silhouette=0.4702, CH=11250.54
- K=9: inertia=4438.82, silhouette=0.4785, CH=12232.83
- K=10: inertia=3844.75, silhouette=0.4397, CH=12704.81

### 聚类摘要

|   簇编号 |   样本数 | 占比   |   market_price_均值 |   promotion_price_均值 |   source_discount_rate_均值 |   calculated_discount_rate_均值 |   discount_amount_均值 |   price_reduction_rate_均值 |   market_price_中心 |   promotion_price_中心 |   source_discount_rate_中心 |   calculated_discount_rate_中心 |   discount_amount_中心 |   price_reduction_rate_中心 |
|---------:|---------:|:-------|--------------------:|-----------------------:|----------------------------:|--------------------------------:|-----------------------:|----------------------------:|--------------------:|-----------------------:|----------------------------:|--------------------------------:|-----------------------:|----------------------------:|
|        0 |      930 | 10.5%  |           1118.8605 |               853.8067 |                      0.7398 |                          0.7440 |               265.0537 |                      0.2560 |             -0.0557 |                 0.0711 |                      2.0913 |                          2.1022 |                -0.1236 |                     -2.1022 |
|        1 |     3473 | 39.1%  |           1416.9604 |               330.1217 |                      0.2512 |                          0.2486 |              1086.8386 |                      0.7514 |             -0.0207 |                -0.1003 |                     -0.9001 |                         -0.9019 |                 0.0193 |                      0.9019 |
|        2 |     4403 | 49.5%  |           1188.0674 |               542.3437 |                      0.4426 |                          0.4428 |               659.0974 |                      0.5572 |             -0.0501 |                -0.0311 |                      0.2622 |                          0.2619 |                -0.0571 |                     -0.2619 |
|        3 |        2 | 0.0%   |         507279.0000 |            153000.0000 |                      0.2950 |                          0.2959 |            354279.0000 |                      0.7041 |             59.4573 |                49.8909 |                     -0.6388 |                         -0.6152 |                61.4643 |                      0.6152 |
|        4 |       83 | 0.9%   |          25582.4125 |             12400.3373 |                      0.4607 |                          0.4550 |             13651.8125 |                      0.5450 |              2.7147 |                 3.8520 |                      0.3667 |                          0.3350 |                 2.1219 |                     -0.3350 |

---

## 二、分类分析

### 可行性评估

| 目标变量            | 描述                                              | 可行性   | 原因                             |   正例数 |   负例数 |   正例占比 |   不平衡度 | 泄露特征                                       |   可用特征数 |
|:--------------------|:--------------------------------------------------|:---------|:---------------------------------|---------:|---------:|-----------:|-----------:|:-----------------------------------------------|-------------:|
| is_high_discount    | 高折扣商品（折扣率高于中位数）                    | 可行     |                                  |     4323 |     4568 |     0.4862 |     0.9464 | source_discount_rate, calculated_discount_rate |           13 |
| is_high_price       | 高价格商品（市场价高于中位数）                    | 可行     |                                  |     4351 |     4540 |     0.4894 |     0.9584 | market_price, promotion_price                  |           13 |
| has_quality_issue   | 存在质量问题（data_quality_flag非空）             | 可行     |                                  |     7502 |     1389 |     0.8438 |     0.1852 |                                                |           15 |
| discount_consistent | 折扣一致（discount_consistency_flag为consistent） | 困难     | 类别极度不平衡（正例占比=97.1%） |     8634 |      257 |     0.9711 |     0.0298 |                                                |           15 |


### 模型对比

|                    |   accuracy |   precision |   recall |     f1 |   roc_auc |
|:-------------------|-----------:|------------:|---------:|-------:|----------:|
| LogisticRegression |     0.9919 |      1.0000 |   0.9868 | 0.9933 |    0.9999 |
| DecisionTree       |     1.0000 |      1.0000 |   1.0000 | 1.0000 |    1.0000 |
| RandomForest       |     1.0000 |      1.0000 |   1.0000 | 1.0000 |    1.0000 |

### 最佳模型

- 模型: DecisionTree
- Accuracy: 1.0000
- F1: 1.0000
- ROC AUC: 1.0000

---

## 三、关联规则分析

- 频繁项集数: 277
- 规则数（筛选后）: 477
- 参数: {'min_support': 0.02, 'min_confidence': 0.5, 'min_lift': 1.0}

### 规则解读（Top 10）

1. 当商品满足 [discount_consistency_flag=missing_price 且 stock_status=missing] 时，有 94.2% 的概率也满足 [discount_type=missing] (支持度=2.0%, 提升度=46.79)
2. 当商品满足 [discount_type=missing] 时，有 100.0% 的概率也满足 [discount_consistency_flag=missing_price 且 stock_status=missing] (支持度=2.0%, 提升度=46.79)
3. 当商品满足 [discount_type=missing] 时，有 100.0% 的概率也满足 [discount_consistency_flag=missing_price] (支持度=2.0%, 提升度=46.55)
4. 当商品满足 [discount_consistency_flag=missing_price] 时，有 93.7% 的概率也满足 [discount_type=missing] (支持度=2.0%, 提升度=46.55)
5. 当商品满足 [discount_type=missing 且 stock_status=missing] 时，有 100.0% 的概率也满足 [discount_consistency_flag=missing_price] (支持度=2.0%, 提升度=46.55)
6. 当商品满足 [discount_consistency_flag=missing_price] 时，有 93.7% 的概率也满足 [discount_type=missing 且 stock_status=missing] (支持度=2.0%, 提升度=46.55)
7. 当商品满足 [category_name=女装 且 discount_type=percentage] 时，有 100.0% 的概率也满足 [discount_consistency_flag=consistent 且 stock_status=plain_numeric] (支持度=2.1%, 提升度=7.29)
8. 当商品满足 [category_name=女装 且 discount_consistency_flag=consistent 且 discount_type=percentage] 时，有 100.0% 的概率也满足 [stock_status=plain_numeric] (支持度=2.1%, 提升度=7.15)
9. 当商品满足 [category_name=女装 且 discount_type=percentage] 时，有 100.0% 的概率也满足 [stock_status=plain_numeric] (支持度=2.1%, 提升度=7.15)
10. 当商品满足 [discount_type=percentage 且 price_level_name=中低价] 时，有 96.0% 的概率也满足 [discount_consistency_flag=consistent 且 stock_status=plain_numeric] (支持度=3.0%, 提升度=7.00)

---

*报告由系统自动生成*
