<div align="center">

# 📊 CSV Data Analyst

### A general-purpose, multi-scenario CSV data analysis Skill for WorkBuddy

[简体中文](README.md) · **English**

[![Release](https://img.shields.io/badge/release-v1.0.0-4F46E5?style=flat-square)](https://github.com/Errriclin/csv-data-analyst/releases)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![WorkBuddy](https://img.shields.io/badge/WorkBuddy-Skill-00A8E8?style=flat-square)](https://github.com/Errriclin/csv-data-analyst)
[![License](https://img.shields.io/badge/license-MIT-16A34A?style=flat-square)](LICENSE)

[Repository](https://github.com/Errriclin/csv-data-analyst) · [Installation](#installation) · [Capability Map](#capability-map) · [Usage](#usage)

</div>

---

> [!TIP]
> CSV Data Analyst is an independently developed data analysis Skill. Upload a CSV file, describe your objective in natural language, and receive structured analysis results, charts, and auditable metadata.

## ✨ What It Can Do

| Scenario | Example request | Main outputs |
| :--- | :--- | :--- |
| 🔎 General analysis | “What anomalies and trends are present in this inspection dataset?” | Data quality, column profiles, summary statistics, distributions, and trend charts |
| 📈 Business analysis | “Create a monthly business performance review.” | KPIs, trends, dimensional breakdowns, contribution analysis, and management reports |
| 📣 Marketing analysis | “How did the campaign and channel funnels perform?” | Funnels, campaign/channel performance, A/B observations, and marketing reports |
| 🧠 Modeling and data mining | “Use the churn label to predict churn in the next 30 days.” | Leakage review, evaluation metrics, feature importance, and OOF evidence |
| 🗂️ Large-scale data analysis | “Scan all 500,000 rows without sampling.” | Resource preflight, chunked scanning, full-data aggregation, and trend summaries |
| 🔮 Trend forecasting | “Forecast electricity consumption for the next three months by date.” | Fixed OLS extrapolation, time-ordered evaluation, rolling validation, and risk notices |

## 🗺️ Capability Map

```mermaid
flowchart TB
    S([CSV Data Analyst])

    S --> G[🔎 General CSV Analysis]
    G --> G1[Data Quality and Column Profiles]
    G --> G2[Summary Statistics, Distributions, Correlations]
    G --> G3[Date Trends and Anomaly Candidates]

    S --> B[📈 Business Data Analyst]
    B --> B1[KPIs and Business Rules]
    B --> B2[Trends, Dimensional Breakdowns, Contribution Analysis]
    B --> M[📣 Marketing Analysis Sub-mode]
    M --> M1[Funnels and Campaign/Channel Performance]
    M --> M2[A/B Observations and Boundary Statements]

    S --> D[🧠 Modeling and Data Mining Analyst]
    D --> D1[Target Confirmation and Leakage Exclusion]
    D --> D2[Binary Classification and Holdout Evaluation]
    D --> D3[Feature Importance and OOF Validation]

    S --> L[🗂️ Large-scale Data Analyst]
    L --> L1[Resource Preflight and Chunked Full Scan]
    L --> L2[Controlled Aggregation and Trend Summaries]
    L --> F[🔮 Large-scale Trend Forecasting]
    F --> F1[Fixed OLS and Time-ordered Validation]
    F --> F2[Rolling Validation and Risk Notices]

    classDef core fill:#EEF2FF,stroke:#4F46E5,color:#1E1B4B;
    classDef business fill:#ECFDF5,stroke:#16A34A,color:#14532D;
    classDef model fill:#FFF7ED,stroke:#EA580C,color:#7C2D12;
    classDef large fill:#EFF6FF,stroke:#0284C7,color:#0C4A6E;
    class S,G,G1,G2,G3 core;
    class B,B1,B2,M,M1,M2 business;
    class D,D1,D2,D3 model;
    class L,L1,L2,F,F1,F2 large;
```

## 🚀 Installation

### Installation Prompt for an Agent

Send the entire prompt below to an agent that supports Skill installation:

```text
Install and enable the csv-data-analyst Skill from this GitHub repository:
https://github.com/Errriclin/csv-data-analyst.git

After installation, confirm that the Skill name is csv-data-analyst and that the public release version is v1.0.0. Then run a general CSV analysis using the equipment inspection sample in the resources or examples directory, and confirm that the generated output directory passes the output manifest verification.
```

### Install in WorkBuddy

<details open>
<summary><b>Option 1: Import from a GitHub Release</b></summary>

1. Open the [Releases page](https://github.com/Errriclin/csv-data-analyst/releases) and download the latest ZIP file.
2. In WorkBuddy Skill management, choose to import a local Skill or upload a ZIP file.
3. Select `csv-data-analyst-v1.0.0.zip` and enable the Skill.
4. Start a new conversation, upload a CSV file, and describe the task in natural language.

</details>

<details>
<summary><b>Option 2: Clone into the Local Skill Directory</b></summary>

```bash
git clone https://github.com/Errriclin/csv-data-analyst.git
cp -R csv-data-analyst ~/.workbuddy/skills/csv-data-analyst
```

Restart WorkBuddy or refresh the Skill list after copying the directory.

</details>

### Local Python Environment

Python 3.9 or later is required:

```bash
git clone https://github.com/Errriclin/csv-data-analyst.git
cd csv-data-analyst
python3 -m pip install -r requirements.txt
```

## 💬 Usage

Upload a CSV file and describe your business objective directly. You do not need to memorize commands or mode names.

| Objective | Natural-language example |
| :--- | :--- |
| Equipment inspection | “Analyze all inspection records, identify the equipment and metrics that need priority attention, and separate data-backed findings from items requiring on-site verification.” |
| Business review | “Review monthly sales and profit performance, then identify notable regions, channels, and product categories.” |
| Marketing review | “Analyze campaign, channel, and experiment-group funnels. Do not make causal claims without sufficient evidence.” |
| Customer churn | “Assess customer churn risk. The target field is `churn_label`, where 1 means churn within the next 30 days.” |
| Large file | “Process all records in chunks of 50,000 rows without sampling and provide a monthly operating overview.” |
| Forecasting | “Aggregate electricity consumption by meter date, estimate the next three months, and retain time-ordered evaluation results.” |

<details>
<summary><b>View command-line examples</b></summary>

```bash
# General analysis
python3 scripts/analyze.py examples/equipment_inspection_sample.csv --output-dir ./output/general
python3 scripts/verify_output_manifest.py --output-dir ./output/general --expected-mode general

# Business analysis
python3 scripts/analyze.py examples/showcase_financial_pl_data.csv \
  --output-dir ./output/business \
  --business \
  --intent "Create a monthly business review and identify changes in revenue, costs, and profit"
python3 scripts/verify_output_manifest.py --output-dir ./output/business --expected-mode business

# Binary classification modeling
python3 scripts/analyze.py /path/to/churn.csv \
  --output-dir ./output/modeling \
  --modeling \
  --target-field "churn_label"
python3 scripts/verify_output_manifest.py --output-dir ./output/modeling --expected-mode modeling

# Large-scale trend forecasting
python3 scripts/analyze.py /path/to/energy.csv \
  --output-dir ./output/forecast \
  --bigdata \
  --forecast \
  --date-field "meter_date" \
  --forecast-field "energy_kWh" \
  --forecast-horizon 3 \
  --forecast-holdout-periods 6 \
  --chunk-size 50000
python3 scripts/verify_output_manifest.py --output-dir ./output/forecast --expected-mode forecast
```

</details>

## 📦 Output Reliability

Each analysis writes reports, tables, charts, and machine-readable metadata to the specified output directory. After a run, use the manifest verifier to confirm that the actual files, version, mode, and metadata are consistent:

```bash
python3 scripts/verify_output_manifest.py \
  --output-dir /path/to/output \
  --expected-mode general
```

> [!IMPORTANT]
> For important tasks, retain `summary.json`, `run_metadata.json`, and mode-specific metadata for later review.

## 🧭 Usage Boundaries

- Business, marketing, and forecasting outputs support analysis and human decision-making; they are not automatically equivalent to causal conclusions.
- Forecasting uses fixed OLS statistical extrapolation and does not perform automatic model selection.
- Modeling currently supports binary classification with a confirmed target field. Review data leakage, sample size, and validation status carefully.
- The Skill does not issue automated retention, advertising, scheduling, or other production action instructions.
- Do not submit personal information, trade secrets, or unauthorized data to public environments.

## 🧩 Project Structure

```text
csv-data-analyst/
├── SKILL.md                          # WorkBuddy Skill instructions
├── VERSION                           # Public release version
├── agents/openai.yaml                # WorkBuddy display and trigger configuration
├── scripts/analyze.py                # Core analysis engine
├── scripts/verify_output_manifest.py # Output manifest verifier
├── resources/sample.csv              # Business analysis sample
├── examples/equipment_inspection_sample.csv
├── examples/showcase_financial_pl_data.csv
├── README.md
├── README_EN.md
└── LICENSE
```

## 🤝 Contributing

Issues and pull requests are welcome. Before submitting, run the sample analysis and output manifest verification. Do not commit real business data, generated outputs, or local caches.

## 📄 License

This project is licensed under the [MIT License](LICENSE).

<div align="center">

**If this Skill helps you, consider giving it a ⭐ and sharing your use case.**

</div>
