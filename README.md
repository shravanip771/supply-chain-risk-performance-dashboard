# Supply Chain Risk & Performance Analytics Dashboard

An end-to-end supply chain analytics project analyzing the **DataCo SMART Supply Chain** dataset using **Python** and **Power BI** to measure delivery performance, identify high-risk shipping segments, and quantify financial exposure across late shipments.

---

## Business Problem

Delivery delays and shipping mode bottlenecks create operational and financial risk across global markets. This project cleans, validates, and analyzes **180,519 order line items** (**65,752 unique orders**) to:

- Measure overall on-time, late, and cancelled shipment rates without conflating cancellations with late deliveries.
- Identify statistically meaningful high-risk segments (shipping modes, markets, regions, departments, and product categories).
- Quantify row-level sales and profit associated with late deliveries while documenting financial aggregation grain constraints.
- Deliver export-ready summary tables and an interactive Power BI dashboard (`powerbi/Supply_Chain_Performance_Dashboard.pbix`).

---

## Project Structure

```text
Supply Chain Risk & Performance Dashboard/
├── data/
│   ├── raw/                  # Source CSVs (excluded from Git — see Dataset section)
│   ├── processed/            # Cleaned dataset (excluded from Git due to 72.65 MB size)
│   └── exports/              # Power BI-ready & SQL-ready aggregated CSV exports
├── powerbi/
│   └── Supply_Chain_Performance_Dashboard.pbix
├── reports/
│   ├── data_exploration_summary.txt
│   ├── data_cleaning_report.txt
│   ├── risk_analysis_report.txt
│   └── screenshots/          # Dashboard screenshots (add images here)
├── scripts/
│   ├── 01_exploration.py     # Stage 1: Raw data profiling & schema checks
│   ├── 02_cleaning.py        # Stage 2: PII removal, date parsing, feature derivation
│   └── 03_risk_analysis.py   # Stage 3: Validation, KPI scorecard & segment risk exports
├── sql/                      # Optional SQL query scripts
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Dataset

- **Source:** [DataCo SMART Supply Chain Dataset — Mendeley Data](https://data.mendeley.com/datasets/8gx2fvg2k6/5)
- **Raw files (excluded from Git):** `DataCoSupplyChainDataset.csv` (180,519 rows × 53 columns, ~91.5 MB) and `DescriptionDataCoSupplyChain.csv`
- **Citation:** Constante, F.; Silva, F.; Pereira, A. (2019). *DataCo SMART Supply Chain for Big Data Analysis*. Mendeley Data, v5. https://doi.org/10.17632/8gx2fvg2k6.5

> **Privacy & Size Note:** Raw and intermediate full-grain CSVs (`data/raw/` and `data/processed/`) are excluded via `.gitignore` because the raw dataset contains customer PII columns (removed during `02_cleaning.py`) and exceeds GitHub's 50 MB recommended file size. Download the raw CSVs from Mendeley and place them in `data/raw/` to reproduce the full pipeline.

---

## Pipeline & Methodology

1. **Exploration (`scripts/01_exploration.py`):** Profiles raw schema, encoding (`cp1252`), missingness, duplicates, and status distributions into `reports/data_exploration_summary.txt`.
2. **Cleaning & Validation (`scripts/02_cleaning.py`):**
   - Drops 5 customer PII columns (`Customer Fname`, `Customer Lname`, `Customer Email`, `Customer Password`, `Customer Street`) and 3 low-value/sparse columns (`Product Description`, `Order Zipcode`, `Product Image`), reducing 53 columns to 45 before feature engineering (47 total columns output).
   - Parses `order date (DateOrders)` and `shipping date (DateOrders)` with 0 parse failures.
   - Derives `delivery_delay_days` (range `-2` to `4` days) and `is_late` (`1` only when `Delivery Status == 'Late delivery'`).
3. **Risk Analysis & Exports (`scripts/03_risk_analysis.py`):**
   - Hard-stop validation of required columns, `Delivery Status` values (0 nulls, 4 expected categories), and `is_late` alignment.
   - Financial grain inspection: checks whether `Sales` and `Order Profit Per Order` are consistent per `Order Id` (both vary across multi-item orders, so order-level sums are explicitly marked `UNAVAILABLE` and row-level sums are labeled accordingly).
   - Flags high-risk segments meeting both `row_count >= 100` and `late_rate_pct > overall_late_rate + 5.0 pp`.
   - Exports 7 aggregated CSVs to `data/exports/` and saves `reports/risk_analysis_report.txt`.

---

## Key KPIs & Findings

From `data/exports/kpi_summary.csv` and `reports/risk_analysis_report.txt` (row-level grain across **180,519 order line items** / **65,752 unique orders**):

| Metric | Value | Notes |
|---|---|---|
| Overall Late Delivery Rate | **54.83%** (98,977 rows) | `Delivery Status == 'Late delivery'` |
| On-Time / Early Rate | **40.88%** (73,788 rows) | `Advance shipping` + `Shipping on time` |
| Cancellation Rate | **4.30%** (7,754 rows) | Reported separately from late deliveries |
| Avg Delivery Delay (All Rows) | **0.57 days** | Includes early shipments (negative delay) |
| Avg Delivery Delay (Late Rows) | **1.62 days** | Mean delay among late deliveries |
| Row-Level Sales on Late Rows | **20,126,395.27** (54.71% of total) | Row-level sum (36,784,735.01 total) — not lost revenue |

### High-Risk Segments Identified

- **First Class (`Shipping Mode`):** **95.32%** late rate across 27,814 rows (+40.49 pp above overall average).
- **Second Class (`Shipping Mode`):** **76.63%** late rate across 35,216 rows (+21.80 pp above overall average).
- **Fitness | Lacrosse (`Category`):** **60.06%** late rate across 343 rows (+5.23 pp above overall average).

*(By comparison, **Standard Class** [107,752 rows] has a 38.07% late rate and **Same Day** [9,737 rows] has a 45.74% late rate.)*

---

## Power BI Dashboard

> **Status: Work in Progress** — `powerbi/Supply_Chain_Performance_Dashboard.pbix` is currently an initial template / work-in-progress. The final interactive dashboard visuals and screenshots (`reports/screenshots/`) will be updated soon.

To inspect the current workbook locally, open `powerbi/Supply_Chain_Performance_Dashboard.pbix` in **Power BI Desktop** (built on the aggregated CSV outputs in `data/exports/`).

---

## Setup & Reproduction

```bash
# 1. Clone the repository
git clone https://github.com/shravanip771/supply-chain-risk-performance-dashboard.git
cd supply-chain-risk-performance-dashboard

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Place DataCoSupplyChainDataset.csv and DescriptionDataCoSupplyChain.csv in data/raw/
# 5. Run the pipeline
python scripts/01_exploration.py
python scripts/02_cleaning.py
python scripts/03_risk_analysis.py
```

---

## Tech Stack

- **Python:** `pandas`, `numpy`, `matplotlib`, `seaborn`, `openpyxl` (see `requirements.txt`)
- **BI & Visualization:** Power BI Desktop (`.pbix`)
- **Version Control:** Git & GitHub
