<div align="center">

# 📊 CSV Data Analyst

### 一套面向 WorkBuddy 的通用、多场景 CSV 数据分析 Skill

**简体中文** · [English](README_EN.md)

[![Release](https://img.shields.io/badge/release-v1.0.0-4F46E5?style=flat-square)](https://github.com/Errriclin/csv-data-analyst/releases)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![WorkBuddy](https://img.shields.io/badge/WorkBuddy-Skill-00A8E8?style=flat-square)](https://github.com/Errriclin/csv-data-analyst)
[![License](https://img.shields.io/badge/license-MIT-16A34A?style=flat-square)](LICENSE)

[仓库主页](https://github.com/Errriclin/csv-data-analyst) · [安装](#安装) · [能力地图](#能力地图) · [使用方式](#使用方式)

</div>

---

> [!TIP]
> CSV Data Analyst 是一个独立开发的数据分析 Skill。上传 CSV 后，用自然语言描述目标，即可获得结构化分析结果、图表与可审计元数据。

## ✨ 能做什么

| 场景            | 你可以这样提问                           | 主要结果                                        |
| :-------------- | :--------------------------------------- | :---------------------------------------------- |
| 🔎 通用分析     | “这份巡检数据有什么异常和趋势？”       | 数据质量、字段画像、统计摘要、分布与趋势图      |
| 📈 业务分析     | “帮我做月度经营复盘”                   | KPI、趋势、维度拆解、贡献分析、管理报告         |
| 📣 营销分析     | “活动和渠道的漏斗表现怎么样？”         | 漏斗、活动/渠道表现、A/B 观察、营销报告         |
| 🧠 建模挖掘     | “以流失标签预测未来 30 天流失”         | 泄漏审阅、评估指标、特征重要性、OOF 证据        |
| 🗂️ 大数据分析 | “这 50 万行数据必须全量扫描，不能抽样” | 资源预检、分块扫描、全量聚合、趋势汇总          |
| 🔮 趋势预测     | “按日期预测未来 3 个月用电量”          | 固定 OLS 外推、时间顺序验证、滚动验证、风险提示 |

## 🗺️ 能力地图

```mermaid
flowchart TB
    S([CSV Data Analyst])

    S --> G[🔎 通用 CSV 分析]
    G --> G1[数据质量与字段画像]
    G --> G2[统计摘要、分布、相关性]
    G --> G3[日期趋势与异常候选]

    S --> B[📈 业务数据分析师]
    B --> B1[KPI 与经营规则]
    B --> B2[趋势、维度拆解、贡献分析]
    B --> M[📣 营销分析子模式]
    M --> M1[漏斗与活动/渠道表现]
    M --> M2[A/B 观察与边界说明]

    S --> D[🧠 建模数据挖掘师]
    D --> D1[目标确认与泄漏排除]
    D --> D2[二元分类与留出集评估]
    D --> D3[特征重要性与 OOF 验证]

    S --> L[🗂️ 大数据分析师]
    L --> L1[资源预检与分块全量扫描]
    L --> L2[受控聚合与趋势汇总]
    L --> F[🔮 大数据趋势预测]
    F --> F1[固定 OLS 与时间顺序验证]
    F --> F2[滚动验证与风险提示]

    classDef core fill:#EEF2FF,stroke:#4F46E5,color:#1E1B4B;
    classDef business fill:#ECFDF5,stroke:#16A34A,color:#14532D;
    classDef model fill:#FFF7ED,stroke:#EA580C,color:#7C2D12;
    classDef large fill:#EFF6FF,stroke:#0284C7,color:#0C4A6E;
    class S,G,G1,G2,G3 core;
    class B,B1,B2,M,M1,M2 business;
    class D,D1,D2,D3 model;
    class L,L1,L2,F,F1,F2 large;
```

## 🚀 安装

### 给 Agent 的安装指令

将下面整段发送给支持安装 Skill 的 Agent：

```text
请从 GitHub 仓库安装并启用 csv-data-analyst Skill：
https://github.com/Errriclin/csv-data-analyst.git

安装后请确认 Skill 名称为 csv-data-analyst，公开版本为 v1.0.0。随后用资源目录中的设备巡检样例执行一次通用 CSV 分析，并确认生成的输出目录通过产物清单校验。
```

### 在 WorkBuddy 中安装

<details open>
<summary><b>方式一：从 GitHub Release 导入</b></summary>

1. 打开 [Releases 页面](https://github.com/Errriclin/csv-data-analyst/releases)并下载最新 ZIP；
2. 在 WorkBuddy 的技能管理页面选择导入本地 Skill 或上传 ZIP；
3. 选择 `csv-data-analyst-v1.0.0.zip` 并启用 Skill；
4. 新建对话、上传 CSV，用自然语言说明想完成的工作。

</details>

<details>
<summary><b>方式二：从 GitHub 克隆到本地目录</b></summary>

```bash
git clone https://github.com/Errriclin/csv-data-analyst.git
cp -R csv-data-analyst ~/.workbuddy/skills/csv-data-analyst
```

完成后重启 WorkBuddy 或刷新技能列表。

</details>

### 本地 Python 环境

需要 Python 3.9 或更高版本：

```bash
git clone https://github.com/Errriclin/csv-data-analyst.git
cd csv-data-analyst
python3 -m pip install -r requirements.txt
```

## 💬 使用方式

上传 CSV 后，直接描述业务目标；不需要记忆命令或模式名称。

| 目标     | 自然语言示例                                                                           |
| :------- | :------------------------------------------------------------------------------------- |
| 设备巡检 | “请分析全部巡检记录，告诉我哪些设备和指标需要优先关注，并区分数据事实与现场核查项。” |
| 经营复盘 | “请按月梳理销售和利润表现，找出值得关注的地区、渠道和品类。”                         |
| 营销复盘 | “请分析活动、渠道和实验组的漏斗表现；没有充分证据时不要写因果结论。”                 |
| 客户流失 | “我想评估客户流失风险。目标字段是流失标签，1 表示未来 30 天流失。”                   |
| 大文件   | “请以每次 50000 行处理全部记录，不能抽样，给出月度运行概览。”                        |
| 预测     | “按抄表日期汇总用电量，估计未来 3 个月趋势，并保留时间顺序评估结果。”                |

<details>
<summary><b>查看命令行示例</b></summary>

```bash
# 通用分析
python3 scripts/analyze.py examples/equipment_inspection_sample.csv --output-dir ./output/general
python3 scripts/verify_output_manifest.py --output-dir ./output/general --expected-mode general

# 业务分析
python3 scripts/analyze.py examples/showcase_financial_pl_data.csv \
  --output-dir ./output/business \
  --business \
  --intent "请完成月度经营复盘，识别收入、成本和利润变化"
python3 scripts/verify_output_manifest.py --output-dir ./output/business --expected-mode business

# 二元分类建模
python3 scripts/analyze.py /path/to/churn.csv \
  --output-dir ./output/modeling \
  --modeling \
  --target-field "流失标签"
python3 scripts/verify_output_manifest.py --output-dir ./output/modeling --expected-mode modeling

# 大数据趋势预测
python3 scripts/analyze.py /path/to/energy.csv \
  --output-dir ./output/forecast \
  --bigdata \
  --forecast \
  --date-field "抄表日期" \
  --forecast-field "用电量_kWh" \
  --forecast-horizon 3 \
  --forecast-holdout-periods 6 \
  --chunk-size 50000
python3 scripts/verify_output_manifest.py --output-dir ./output/forecast --expected-mode forecast
```

</details>

## 📦 输出可信度

每次分析都在指定输出目录中生成报告、表格、图表和机器可读元数据。运行后使用清单校验器检查实际文件、版本、模式和元数据是否一致：

```bash
python3 scripts/verify_output_manifest.py \
  --output-dir /path/to/output \
  --expected-mode general
```

> [!IMPORTANT]
> 重要任务请保留 `summary.json`、`run_metadata.json` 和模式专属元数据，用于后续复核。

## 🧭 使用边界

- 经营、营销和预测结果用于辅助分析与人工决策，不直接等同于因果结论；
- 预测使用固定 OLS 统计外推，不进行自动选模；
- 建模只支持已确认目标字段的二元分类，应重点审阅泄漏、样本量和验证状态；
- 不输出自动挽留、投放、调度或其他生产行动指令；
- 请勿将个人信息、商业机密或未经授权的数据提交到公开环境。

## 🧩 项目结构

```text
csv-data-analyst/
├── SKILL.md                          # WorkBuddy Skill 指令
├── VERSION                           # 公开版本号
├── agents/openai.yaml                # WorkBuddy 展示与触发配置
├── scripts/analyze.py                # 核心分析引擎
├── scripts/verify_output_manifest.py # 产物清单校验器
├── resources/sample.csv              # 业务分析样例
├── examples/equipment_inspection_sample.csv
├── examples/showcase_financial_pl_data.csv
├── README.md
├── README_EN.md
└── LICENSE
```

## 🤝 参与改进

欢迎提交 Issue 和 Pull Request。提交前请运行样例分析与清单校验，且不要提交真实业务数据、生成产物或本地缓存。

## 📄 开源协议

本项目采用 [MIT License](LICENSE)。

<div align="center">

**如果这个 Skill 对你有帮助，欢迎点亮 ⭐ 并分享你的使用场景。**

</div>
