# Power BI DAX Measures — Supply Chain Risk & Performance

Copy-paste-ready DAX measures tailored to the star-schema tables in `powerbi/`:
- `fact_supply_chain` (180,519 order line items; 65,752 unique orders; `2015-01-01` to `2018-01-31` order dates)
- `dim_date` (continuous calendar `2015-01-01` to `2018-02-06`, 1,133 rows, marked as Date Table on `dim_date[date]`)
- `dim_product` (118 products across 50 categories and 11 departments)
- `dim_customer` (20,652 customers)
- `dim_geography` (3,772 destination market/region/country/state/city combinations)

> **Important Grain & Dataset Notes (Verified in Python Stage 3):**
> - Every financial and delivery metric below is evaluated at **order line-item grain (`fact_supply_chain`)**. In DataCo, `gross_sales` and `order_profit` vary across line items within `45,190` and `45,902` multi-item `order_id`s respectively, so order-level deduplicated sums are intentionally excluded.
> - **Net vs. Gross Revenue:** `fact_supply_chain[gross_sales]` maps to `Sales` (`$36,784,734.31` total) before discounts, while `fact_supply_chain[net_sales]` maps to `Order Item Total` (`$33,054,402.04` total) after `discount_amount` (`$3,730,378.40`).
> - **Implied Cost:** DataCo does not include an explicit unit cost column; `implied_cost` is derived as `net_sales - order_profit` (`$29,087,499.07`).
> - **Inventory Turnover / Stockout:** DataCo has no warehouse stock-on-hand balance table, and `dim_product[product_status]` equals `0` (available) on 100% of rows (`0` stockouts). `Stockout Rate %` is included using `product_status = 1`, alongside `Cancellation Rate %` (`4.30%`) as an operational fulfillment disruption indicator.

Create a dedicated measure table (e.g., **Home -> Enter Data -> `_Measures`**) and place these measures inside clean display folders.

---

## 1. Core Financial KPIs

```dax
Total Gross Sales =
SUM ( fact_supply_chain[gross_sales] )
```

```dax
Total Discount =
SUM ( fact_supply_chain[discount_amount] )
```

```dax
Total Revenue =
SUM ( fact_supply_chain[net_sales] )
```

```dax
Total Cost =
SUM ( fact_supply_chain[implied_cost] )
```

```dax
Total Profit =
SUM ( fact_supply_chain[order_profit] )
```

```dax
Profit Margin % =
DIVIDE ( [Total Profit], [Total Revenue], 0 )
```

```dax
Gross Profit Margin % =
DIVIDE ( [Total Profit], [Total Gross Sales], 0 )
```

```dax
Avg Discount Rate % =
DIVIDE ( [Total Discount], [Total Gross Sales], 0 )
```

```dax
Avg Order Value (Net) =
DIVIDE ( [Total Revenue], [Order Count], 0 )
```

---

## 2. Order & Volume Metrics

```dax
Order Count =
DISTINCTCOUNT ( fact_supply_chain[order_id] )
```

```dax
Line Item Count =
COUNTROWS ( fact_supply_chain )
```

```dax
Total Units Sold =
SUM ( fact_supply_chain[order_item_quantity] )
```

```dax
Avg Items per Order =
DIVIDE ( [Line Item Count], [Order Count], 0 )
```

---

## 3. Delivery Performance & Risk KPIs

> **Note:** `On-Time Delivery %` (`40.88%`) and `Late Delivery Rate` (`54.83%`) do **not** sum to `100%` because `Shipping canceled` (`4.30%`) is tracked separately rather than conflated with on-time or late shipments.

```dax
Late Shipments =
SUM ( fact_supply_chain[is_late] )
```

```dax
On-Time / Early Shipments =
SUM ( fact_supply_chain[is_on_time_or_early] )
```

```dax
Canceled Shipments =
SUM ( fact_supply_chain[is_canceled] )
```

```dax
Late Delivery Rate =
DIVIDE ( [Late Shipments], [Line Item Count], 0 )
```

```dax
On-Time Delivery % =
DIVIDE ( [On-Time / Early Shipments], [Line Item Count], 0 )
```

```dax
On-Time Delivery % (Excl. Canceled) =
DIVIDE (
    [On-Time / Early Shipments],
    [On-Time / Early Shipments] + [Late Shipments],
    0
)
```

```dax
Cancellation Rate % =
DIVIDE ( [Canceled Shipments], [Line Item Count], 0 )
```

---

## 4. Lead Time & Delay Metrics

```dax
Avg Actual Shipping Days =
AVERAGE ( fact_supply_chain[days_shipping_actual] )
```

```dax
Avg Scheduled Shipping Days =
AVERAGE ( fact_supply_chain[days_shipping_scheduled] )
```

```dax
Avg Delivery Delay (Days) =
AVERAGE ( fact_supply_chain[delivery_delay_days] )
```

```dax
Avg Delay on Late Shipments (Days) =
CALCULATE (
    AVERAGE ( fact_supply_chain[delivery_delay_days] ),
    fact_supply_chain[is_late] = 1
)
```

```dax
Total Delay Days (Late Shipments) =
CALCULATE (
    SUM ( fact_supply_chain[delivery_delay_days] ),
    fact_supply_chain[is_late] = 1
)
```

---

## 5. Financial Exposure & Risk Benchmarking

> **Caveat:** `Late Delivery Gross Sales` (`$20,126,394.88`, or `54.71%` of gross sales) and `Late Delivery Net Revenue` reflect sales on delayed line items — **not** confirmed lost revenue.

```dax
Late Delivery Gross Sales =
CALCULATE (
    [Total Gross Sales],
    fact_supply_chain[is_late] = 1
)
```

```dax
Late Delivery Net Revenue =
CALCULATE (
    [Total Revenue],
    fact_supply_chain[is_late] = 1
)
```

```dax
Late Revenue Share % =
DIVIDE ( [Late Delivery Gross Sales], [Total Gross Sales], 0 )
```

```dax
Late Delivery Profit =
CALCULATE (
    [Total Profit],
    fact_supply_chain[is_late] = 1
)
```

```dax
Overall Late Rate Benchmark =
CALCULATE (
    [Late Delivery Rate],
    ALL ( fact_supply_chain ),
    ALL ( dim_product ),
    ALL ( dim_customer ),
    ALL ( dim_geography )
)
```

```dax
Late Rate Variance vs Overall (pp) =
( [Late Delivery Rate] - [Overall Late Rate Benchmark] ) * 100
```

```dax
Is High Risk Segment =
IF (
    [Line Item Count] >= 100
        && [Late Rate Variance vs Overall (pp)] > 5.0,
    1,
    0
)
```

```dax
High Risk Label =
IF ( [Is High Risk Segment] = 1, "High Risk", "Normal" )
```

---

## 6. Inventory / Stockout & Order Integrity

```dax
Stockout Line Items =
CALCULATE (
    [Line Item Count],
    dim_product[product_status] = 1
)
```

```dax
Stockout Rate % =
-- Note: dim_product[product_status] is 0 across all 180,519 rows in DataCo (evaluates to 0.00%).
-- Inventory Turnover is unavailable because DataCo provides no stock-on-hand / inventory balance data.
DIVIDE ( [Stockout Line Items], [Line Item Count], 0 )
```

```dax
Suspected Fraud Orders =
CALCULATE (
    [Order Count],
    fact_supply_chain[order_status] = "SUSPECTED_FRAUD"
)
```

```dax
Suspected Fraud Rate % =
DIVIDE ( [Suspected Fraud Orders], [Order Count], 0 )
```

---

## 7. Time Intelligence Measures (Requires `dim_date` Marked as Date Table)

```dax
Revenue PM =
CALCULATE (
    [Total Revenue],
    DATEADD ( dim_date[date], -1, MONTH )
)
```

```dax
Revenue MoM % =
DIVIDE ( [Total Revenue] - [Revenue PM], [Revenue PM], BLANK () )
```

```dax
Late Delivery Rate PM =
CALCULATE (
    [Late Delivery Rate],
    DATEADD ( dim_date[date], -1, MONTH )
)
```

```dax
Late Rate MoM Change (pp) =
IF (
    NOT ISBLANK ( [Late Delivery Rate PM] ),
    ( [Late Delivery Rate] - [Late Delivery Rate PM] ) * 100,
    BLANK ()
)
```

---

## Recommended Number Formatting in Power BI

| Measure Group | Format String |
|---|---|
| `Total Gross Sales`, `Total Revenue`, `Total Cost`, `Total Profit`, `Total Discount`, `Avg Order Value (Net)`, `Late Delivery *` | `$#,##0.00` (or `$#,##0` on KPI cards) |
| `Profit Margin %`, `Late Delivery Rate`, `On-Time Delivery %`, `Cancellation Rate %`, `Stockout Rate %`, `Suspected Fraud Rate %`, `* Share %` | `0.00%` |
| `Order Count`, `Line Item Count`, `Total Units Sold`, `Late Shipments`, `On-Time / Early Shipments`, `Canceled Shipments` | `#,##0` |
| `Avg Actual Shipping Days`, `Avg Scheduled Shipping Days`, `Avg Delivery Delay (Days)`, `Avg Delay on Late Shipments (Days)` | `0.00` |
| `Late Rate Variance vs Overall (pp)`, `Late Rate MoM Change (pp)` | `+0.00;-0.00;0.00` |
