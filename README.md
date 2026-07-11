# 天猫双11商品数据仓库、数据治理与数据挖掘分析系统

## 项目简介

本项目基于**天猫双11**（2014年）商品页面数据（17张工作表，8907条原始记录），构建完整的数据仓库体系，实施数据治理与清洗，并通过数据挖掘技术分析商品促销规律，最终以可视化仪表板呈现分析结果。

- **数据量**：17张工作表，8907条原始记录 → 清洗后 8891 条有效记录，16 条被标记拒绝
- **技术栈**：Python, Pandas, SQLite, Scikit-learn, Streamlit, Plotly
- **项目目标**：教学实践性质的数据工程全流程演示

## 项目架构

```
keshe/
├── config/                          # 配置文件
├── data/                            # 数据分层
│   ├── raw/                         # 原始数据（Excel）
│   ├── interim/                     # 中间数据
│   ├── processed/                   # 清洗后数据
│   ├── warehouse/                   # 数据仓库（维度/事实/宽表/SQLite）
│   └── mining/                      # 挖掘结果（聚类/分类/关联规则/模型）
├── notebooks/                       # Jupyter Notebooks（Stage 1-5）
├── src/                             # 源代码
│   ├── data_preprocessing/          # Stage 2: 数据预处理与清洗
│   ├── warehouse/                   # Stage 3: 数据仓库建模
│   ├── etl/                         # Stage 4: ETL 流程
│   ├── mining/                      # Stage 5: 数据挖掘
│   ├── visualization/               # 可视化图表
│   └── app/                         # Stage 6: Streamlit Web 应用
├── reports/                         # 报告与日志
├── tests/                           # 单元测试
├── docs/                            # 设计文档
├── main.py                          # 项目主入口
└── docker-compose.yml               # Docker 部署
```

## 项目阶段

| 阶段 | 内容 | 运行方式 |
|------|------|----------|
| Stage 1 | 原始数据探索与质量评估 | `notebooks/01_原始数据探索与质量评估.ipynb` |
| Stage 2 | 数据清洗与治理 | `python -m src.data_preprocessing.data_cleaning` |
| Stage 3 | 数据仓库设计与建模 | `python -m src.warehouse.build_warehouse` |
| Stage 4 | ETL 流程实现 | `python main.py --mode etl` |
| Stage 5 | 数据挖掘建模 | `python -m src.mining.run_mining` |
| Stage 6 | Web 可视化系统 | `streamlit run src/app/app.py` |

## 快速开始

### 环境要求
- Python 3.10+
- Docker（可选）

### 安装依赖
```bash
pip install -r requirements.txt
```

### 运行各阶段
```bash
# Stage 2: 数据清洗
python -m src.data_preprocessing.data_cleaning

# Stage 3: 数据仓库构建（含验证）
python -m src.warehouse.build_warehouse --validate

# Stage 4: ETL 全流程
python main.py --mode etl

# Stage 5: 数据挖掘
python -m src.mining.run_mining

# Stage 6: 启动 Web 应用
streamlit run src/app/app.py

# 预检检查
python -m src.app.preflight_check
```

### Docker 部署
```bash
docker compose up
```
访问 http://localhost:8501

### 运行测试
```bash
pytest tests/ -v
```

## Web 可视化系统

本项目使用 **Streamlit** 构建数据可视化仪表板，提供 9 个功能页面：

| 页面 | 功能 |
|------|------|
| 📊 系统概览 | 项目整体数据概览、核心指标、品类/价格分布 |
| 🔍 数据质量 | 质量评估指标、清洗日志、解析状态、字段映射 |
| 🏷️ 商品分析 | 价格/折扣/库存多维分析，支持交互筛选 |
| 🏪 商家与品类 | 商家/品类维度分析、来源会场分析 |
| 🗄️ 数据仓库 | 星型模式 ER 图、SQLite 表结构浏览 |
| 🧩 聚类分析 | KMeans 聚类结果（使用3个特征）、簇特征对比 |
| 🤖 分类分析 | 分类可行性评估、模型性能、数据泄露声明 |
| 🔗 关联规则 | Apriori 属性关联规则（非购物篮分析） |
| 📋 数据明细 | 全量数据浏览、多条件筛选、搜索、导出 |

## 重要说明

- **数据来源**：2014年天猫双11会场商品页面数据，非订单数据，无实际销售量信息
- **数据量**：8907条原始记录，清洗后8891条，16条被标记为拒绝记录
- **分类分析**：教学型商品分类实验，基于促销属性进行商品分类预测演示，非真实销售潜力预测
- **关联规则**：属性关联挖掘（品类/折扣/库存等属性间的关系），非购物篮分析（无订单数据）
- **时间范围**：数据采集于2014年双11期间，不代表当前市场状况
