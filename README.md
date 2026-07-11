# 天猫双11运动户外商品数据仓库构建与销售潜力挖掘分析系统

## 项目简介
本项目基于天猫双11运动户外会场商品数据，构建完整的数据仓库体系，并通过数据挖掘技术分析商品的销售潜力，最终以可视化系统和Web应用呈现分析结果。

## 项目结构

```
keshe/
├── config/                          # 配置文件
│   ├── paths.yaml                   # 路径配置
│   ├── cleaning_rules.yaml          # 清洗规则
│   ├── field_mapping.yaml           # 字段映射
│   └── warehouse_config.yaml        # 仓库配置
├── data/
│   ├── raw/                         # 原始数据
│   ├── interim/                     # 中间数据
│   ├── processed/                   # 处理后数据
│   └── warehouse/                   # 数据仓库
│       ├── dimensions/              # 维度表CSV
│       ├── facts/                   # 事实表CSV
│       ├── marts/                   # 分析宽表
│       └── database/                # SQLite数据库
├── notebooks/                       # Jupyter Notebooks
│   ├── 01_原始数据探索与质量评估.ipynb
│   ├── 02_数据清洗与治理.ipynb
│   ├── 03_数据仓库设计与建模.ipynb
│   ├── 04_ETL流程实现.ipynb
│   ├── 05_数据挖掘建模.ipynb
│   └── 06_可视化与结果分析.ipynb
├── src/                             # 源代码
│   ├── data_preprocessing/          # 数据预处理
│   │   ├── data_profiling.py        # 数据探索分析
│   │   ├── missing_value.py         # 缺失值处理
│   │   ├── duplicate_handler.py     # 重复值处理
│   │   ├── format_standardization.py# 格式标准化
│   │   └── outlier_handler.py       # 异常值处理
│   ├── etl/                         # ETL过程
│   │   ├── extract.py               # 数据抽取
│   │   ├── transform.py             # 数据转换
│   │   ├── load.py                  # 数据加载
│   │   ├── cleaning_logger.py       # 清洗日志
│   │   └── pipeline.py              # 流程编排
│   ├── warehouse/                   # 数据仓库
│   │   ├── schema.py                # 模式定义
│   │   ├── dimension_builder.py     # 维度表构建
│   │   ├── fact_builder.py          # 事实表构建
│   │   └── wide_table_builder.py    # 宽表构建
│   ├── mining/                      # 数据挖掘
│   │   ├── clustering.py            # 聚类分析
│   │   ├── classification.py        # 分类/潜力预测
│   │   ├── association_rules.py     # 关联规则
│   │   └── evaluation.py            # 模型评估
│   ├── visualization/               # 可视化
│   │   ├── quality_charts.py        # 质量图表
│   │   ├── mining_charts.py         # 挖掘图表
│   │   └── dashboard_charts.py      # 仪表板图表
│   └── app/                         # Web应用
│       ├── app.py                   # 应用入口
│       ├── pages/                   # 页面
│       └── components/              # 组件
├── reports/                         # 报告输出
│   ├── data_quality/                # 数据质量报告
│   ├── cleaning_logs/               # 清洗日志
│   └── figures/                     # 图表输出
├── tests/                           # 测试
│   ├── test_preprocessing.py
│   ├── test_etl.py
│   └── test_warehouse.py
├── docs/                            # 文档
│   ├── 项目计划.md
│   ├── 数据字典.md
│   ├── 数据治理规则.md
│   └── 系统设计说明.md
├── main.py                          # 项目主入口
├── requirements.txt                 # Python依赖
├── Dockerfile                       # Docker镜像
├── docker-compose.yml               # Docker编排
├── .gitignore
└── README.md                        # 项目说明
```

## 快速开始

### 环境要求
- Python 3.10+
- Docker (可选)

### 安装依赖
```bash
pip install -r requirements.txt
```

### 运行方式
1. **完整ETL流程**: `python main.py --mode etl`
2. **Jupyter Notebook**: 按编号顺序依次执行 notebooks/ 中的 notebook
3. **Web应用**: `python src/app/app.py` (待实现)
4. **Docker**: `docker-compose up`

## 数据集说明
- 来源：天猫双11运动户外会场
- 记录数：608条商品数据
- 字段：品类、商品名称、市场价、双11价、折扣力度、商品链接、库存、商家名称、推荐理由

## 项目阶段
1. 原始数据探索与质量评估
2. 数据清洗与治理
3. 数据仓库设计与建模
4. ETL流程实现
5. 数据挖掘建模
6. 可视化与结果分析
