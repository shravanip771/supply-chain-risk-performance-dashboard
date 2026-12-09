# Power BI Dashboard Blueprint — Supply Chain Risk & Performance

## 1. Data Model Setup (Star Schema)

Import all 5 CSV files from `powerbi/` using **Get Data -> Text/CSV** (UTF-8 encoding):

| Table | Type | Grain / Rows | Primary Key |
|---|---|---|---|
| `fact_supply_chain` | Fact | 1 row per `order_item_id` (180,519 rows) | `order_item_id` |
| `dim_date` | Dimension | 1 row per calendar day `2015-01-01`..`2018-02-06` (1,133 rows) | `date` |
| `dim_product` | Dimension | 1 row per `product_id` (118 rows) | `product_id` |
| `dim_customer` | Dimension | 1 row per `customer_id` (20,652 rows) | `customer_id` |
| `dim_geography` | Dimension | 1 row per destination `geo_id` (3,772 rows) | `geo_id` |

### Relationships (All Many-to-One `*:1`, Single Cross-Filter Direction)

1. `fact_supply_chain[order_date]` -> `dim_date[date]` (**Active**)
2. `fact_supply_chain[shipping_date]` -> `dim_date[date]` (*Inactive*, optional for `USERELATIONSHIP` shipping-date views)
3. `fact_supply_chain[product_id]` -> `dim_product[product_id]` (**Active**)
4. `fact_supply_chain[customer_id]` -> `dim_customer[customer_id]` (**Active**)
5. `fact_supply_chain[geo_id]` -> `dim_geography[geo_id]` (**Active**)

### Model Configuration Steps
1. Mark `dim_date` as a **Date Table** using `dim_date[date]`.
2. Sort `dim_date[month_name]` and `dim_date[month_short]` by `dim_date[month_num]`; sort `dim_date[day_name]` by `dim_date[day_of_week_num]`.
3. Set `dim_geography[market]`, `dim_geography[order_region]`, `dim_geography[order_country]`, `dim_geography[order_state]`, `dim_geography[order_city]` Data Categories appropriately (`Country`, `State or Province`, `City`) for map visuals.
4. Apply theme: **View -> Themes -> Browse for themes -> `powerbi/supply_chain_theme.json`**.
5. Create a `_Measures` table and copy measures from `powerbi/dax_measures.md`.

---

## 2. Page 1 — Executive Overview

**Goal:** Give leadership an immediate snapshot of revenue, profitability, delivery reliability, and where financial exposure from late deliveries is concentrated.

**Canvas:** `16:9` (`1280 x 720`), background `#F8FAFC`.

### Top Header & Global Slicers (Row 1: `y = 0..100`)
- **Title Banner (Left):** `"Supply Chain Risk & Performance — Executive Overview"` (Navy `#0F2744` text, subtitle `"DataCo Global Orders | 2015–2018 (Line-Item Grain)"`).
- **Slicer 1 — Date Range:** `dim_date[date]` (Between / Dropdown)
- **Slicer 2 — Market:** `dim_geography[market]` (Dropdown, Multi-select)
- **Slicer 3 — Shipping Mode:** `fact_supply_chain[shipping_mode]` (Tile / Dropdown)
- **Slicer 4 — Customer Segment:** `dim_customer[customer_segment]` (Dropdown)

### KPI Card Strip (Row 2: `y = 110..205`, 6 equal cards)

| # | Card Label | Measure | Expected Overall Value | Color / Alert Rule |
|---|---|---|---|---|
| 1 | Net Revenue | `[Total Revenue]` | `$33.05M` (`$33,054,402.04`) | Navy `#0F2744` |
| 2 | Total Profit | `[Total Profit]` | `$3.97M` (`$3,966,902.97`) | Teal `#0D9488` |
| 3 | Profit Margin % | `[Profit Margin %]` | `12.00%` | Teal `#0D9488` |
| 4 | Unique Orders | `[Order Count]` | `65,752` | Navy `#0F2744` |
| 5 | Late Delivery Rate | `[Late Delivery Rate]` | `54.83%` | Coral `#E11D48` if `> 50%` |
| 6 | On-Time / Early % | `[On-Time Delivery %]` | `40.88%` | Amber `#F59E0B` |

*(Optional tooltip on Card 5/6: `[Cancellation Rate %]` = `4.30%`, `[Line Item Count]` = `180,519`, `[Total Gross Sales]` = `$36.78M`.)*

### Analytical Visuals (Rows 3–4: `y = 215..710`)

| Visual ID | Visual Type | Title | Axis / Legend / Rows | Values / Measures | Formatting & Notes |
|---|---|---|---|---|---|
| **P1-V1** | Line & Clustered Column Chart | Monthly Net Revenue & Late Delivery Rate | X-Axis: `dim_date[year_month]` | Column: `[Total Revenue]` (Navy `#0F2744`); Line: `[Late Delivery Rate]` (Coral `#E11D48`) | Top-left (`62%` width). Add constant reference line at `54.83%` on secondary Y-axis. |
| **P1-V2** | Donut Chart | Shipment Outcome Split | Legend: `fact_supply_chain[delivery_status]` | Values: `[Line Item Count]` | Top-right (`38%` width). Colors: Late = Coral `#E11D48`, Advance shipping = Teal `#0D9488`, Shipping on time = `#14B8A6`, Shipping canceled = Amber `#F59E0B`. |
| **P1-V3** | Clustered Bar Chart | Late Delivery Rate by Shipping Mode | Y-Axis: `fact_supply_chain[shipping_mode]` | X-Axis: `[Late Delivery Rate]`; Tooltips: `[Line Item Count]`, `[Late Delivery Gross Sales]`, `[High Risk Label]` | Bottom-left (`33%` width). Conditional bar color: Coral `#E11D48` when `[Is High Risk Segment] = 1` (`First Class` `95.32%`, `Second Class` `76.63%`), Teal `#0D9488` otherwise. |
| **P1-V4** | Clustered Column Chart | Net Revenue & Profit by Market | X-Axis: `dim_geography[market]` | Y-Axis: `[Total Revenue]` (Navy `#0F2744`), `[Total Profit]` (Teal `#0D9488`); Tooltip: `[Late Delivery Rate]` | Bottom-center (`34%` width). Sort descending by `[Total Revenue]`. |
| **P1-V5** | Table | High-Risk Segments (`>= 100` Rows & `> +5 pp`) | Columns: `fact_supply_chain[shipping_mode]` or `dim_product[category_name]` | `[Line Item Count]`, `[Late Delivery Rate]`, `[Late Rate Variance vs Overall (pp)]`, `[Late Delivery Gross Sales]`, `[High Risk Label]` | Bottom-right (`33%` width). Visual-level filter: `[Is High Risk Segment] = 1`. Highlights First Class, Second Class, and `Fitness \| Lacrosse`. |

---

## 3. Page 2 — Logistics & Fulfillment Performance

**Goal:** Diagnose root operational drivers of delivery delays across shipping modes, regions, departments, product categories, and order statuses. *(Note: DataCo tracks fulfillment by shipping mode, department/category, and destination geography; no upstream supplier ID column exists in the dataset.)*

**Canvas:** `16:9` (`1280 x 720`), background `#F8FAFC`.

### Top Header & Page Slicers (Row 1: `y = 0..100`)
- **Title Banner (Left):** `"Logistics & Fulfillment Risk Diagnostics"`
- **Slicer 1 — Year / Month:** `dim_date[year]`, `dim_date[month_short]`
- **Slicer 2 — Department:** `dim_product[department_name]`
- **Slicer 3 — Order Region:** `dim_geography[order_region]`
- **Slicer 4 — Order Status:** `fact_supply_chain[order_status]`

### KPI Card Strip (Row 2: `y = 110..205`, 6 equal cards)

| # | Card Label | Measure | Expected Overall Value | Color / Alert Rule |
|---|---|---|---|---|
| 1 | Avg Actual Shipping Days | `[Avg Actual Shipping Days]` | `3.50 days` | Navy `#0F2744` |
| 2 | Avg Scheduled Days | `[Avg Scheduled Shipping Days]` | `2.93 days` | Slate `#64748B` |
| 3 | Avg Delivery Delay | `[Avg Delivery Delay (Days)]` | `+0.57 days` | Amber `#F59E0B` |
| 4 | Avg Delay (Late Only) | `[Avg Delay on Late Shipments (Days)]` | `+1.62 days` | Coral `#E11D48` |
| 5 | Cancellation Rate | `[Cancellation Rate %]` | `4.30%` | Amber `#F59E0B` |
| 6 | Gross Sales on Late Rows | `[Late Delivery Gross Sales]` | `$20.13M` (`54.71%`) | Coral `#E11D48` |

### Analytical Visuals (Rows 3–4: `y = 215..710`)

| Visual ID | Visual Type | Title | Axis / Rows / Columns | Values / Measures | Formatting & Notes |
|---|---|---|---|---|---|
| **P2-V1** | Clustered Bar Chart | Scheduled vs. Actual Shipping Days by Mode | Y-Axis: `fact_supply_chain[shipping_mode]` | X-Axis: `[Avg Scheduled Shipping Days]` (Slate `#64748B`), `[Avg Actual Shipping Days]` (Coral `#E11D48`); Tooltip: `[Avg Delivery Delay (Days)]` | Top-left (`35%` width). Shows why `First Class` (scheduled 1 day, actual 2 days) and `Second Class` (scheduled 2 days, actual ~4 days) miss SLA. |
| **P2-V2** | Matrix (Heatmap) | Financial Exposure: Shipping Mode × Market | Rows: `fact_supply_chain[shipping_mode]`; Columns: `dim_geography[market]` | Values: `[Late Delivery Rate]`, `[Late Delivery Gross Sales]`, `[Line Item Count]` | Top-center (`35%` width). Apply background color scale on `[Late Delivery Rate]` (`#0D9488` low -> `#F59E0B` mid -> `#E11D48` high). Matches `data/exports/financial_exposure.csv`. |
| **P2-V3** | Filled Map or Horizontal Bar | Late Delivery Rate by Order Region | Location / Y-Axis: `dim_geography[order_region]` | Saturation / X-Axis: `[Late Delivery Rate]`; Tooltips: `[Line Item Count]`, `[Late Delivery Gross Sales]`, `[Cancellation Rate %]` | Top-right (`30%` width). Horizontal bar sorted descending is cleaner for exact comparison across all 23 regions (`Central Africa` `58.0%` down to `Canada` `48.8%`). |
| **P2-V4** | Matrix (Drill-down) | Department -> Category Risk Breakdown | Rows: `dim_product[department_name]` -> `dim_product[category_name]` | Values: `[Line Item Count]`, `[Late Delivery Rate]`, `[On-Time Delivery %]`, `[Cancellation Rate %]`, `[Total Profit]`, `[High Risk Label]` | Bottom-left (`55%` width). Expandable hierarchy; apply icon/badge formatting on `[High Risk Label]`. |
| **P2-V5** | Clustered Bar Chart | Order & Payment Risk Profile | Y-Axis: `fact_supply_chain[order_status]` (or toggle `fact_supply_chain[payment_type]`) | X-Axis: `[Order Count]`; Tooltips: `[Total Revenue]`, `[Late Delivery Rate]`, `[Suspected Fraud Rate %]` | Bottom-right (`45%` width). Tracks `SUSPECTED_FRAUD` (`4,062` rows) and `CANCELED` (`3,692` rows) alongside `COMPLETE` (`59,491` rows). |

---

## 4. Verification Checklist Before Publishing

- [ ] Confirm `dim_date` is marked as the official Date Table (`dim_date[date]`).
- [ ] Verify overall KPI card totals match `fact_supply_chain.csv` (and within 4-decimal float rounding of `data/exports/kpi_summary.csv`):
  - `Line Item Count` = `180,519`
  - `Order Count` = `65,752`
  - `Late Delivery Rate` = `54.83%`
  - `On-Time Delivery %` = `40.88%`
  - `Cancellation Rate %` = `4.30%`
  - `Total Gross Sales` = `$36,784,734.31`
  - `Late Delivery Gross Sales` = `$20,126,394.88` (`54.71%`)
- [ ] Confirm `Late Delivery Gross Sales` carries a clear footnote/tooltip stating it represents sales associated with delayed line items, not lost revenue.
- [ ] Export high-resolution dashboard screenshots to `reports/screenshots/` once visuals are built in Power BI Desktop.
