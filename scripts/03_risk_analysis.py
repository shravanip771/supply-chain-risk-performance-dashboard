"""
=============================================================================
Supply Chain Risk & Performance Analytics Dashboard
Stage 3 — Script 03: Risk Analysis & KPI Calculation
=============================================================================
Purpose : Calculate delivery performance KPIs, identify high-risk segments,
          and export tables for Power BI and SQL analysis.
Input   : data/processed/supply_chain_cleaned.csv
Outputs : data/exports/kpi_summary.csv
          data/exports/risk_by_shipping_mode.csv
          data/exports/risk_by_region.csv
          data/exports/risk_by_department.csv
          data/exports/risk_by_category.csv
          data/exports/financial_exposure.csv
          data/exports/high_risk_segments.csv  (only if segments qualify)
          reports/risk_analysis_report.txt
Read-only: The cleaned CSV is never modified, overwritten, or deleted.
=============================================================================
"""

import sys
import textwrap
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# 0. PATH ANCHORING
# ---------------------------------------------------------------------------
PROJECT_ROOT   = Path(__file__).resolve().parent.parent
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
DATA_EXPORTS   = PROJECT_ROOT / "data" / "exports"
REPORTS_DIR    = PROJECT_ROOT / "reports"

CLEANED_CSV = DATA_PROCESSED / "supply_chain_cleaned.csv"
REPORT_FILE = REPORTS_DIR / "risk_analysis_report.txt"

# ---------------------------------------------------------------------------
# 1. DOCUMENTED THRESHOLDS
#    Written as named constants so any reviewer can audit them without
#    reading through calculation code.
# ---------------------------------------------------------------------------

MIN_SEGMENT_ROWS    = 100
# Minimum number of rows a segment must contain before it can be flagged
# as high-risk.  Segments below this threshold are reported but not flagged.

HIGH_RISK_THRESHOLD = 5.0
# A segment's late-delivery rate must exceed the overall dataset late rate
# by more than this many percentage points to be flagged as high-risk.

# Delivery Status values expected in the cleaned dataset.
# If any row carries a status outside this set, the script stops before
# producing any KPI export.
EXPECTED_STATUSES = {
    "Late delivery",
    "Advance shipping",
    "Shipping on time",
    "Shipping canceled",
}

ONTIME_EARLY_STATUSES = {"Advance shipping", "Shipping on time"}
CANCELLED_STATUS      = "Shipping canceled"

# ---------------------------------------------------------------------------
# 2. REQUIRED COLUMNS — validated before any calculation runs
# ---------------------------------------------------------------------------
REQUIRED_COLUMNS = [
    "Order Id",
    "Delivery Status",
    "is_late",
    "delivery_delay_days",
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Shipping Mode",
    "Market",
    "Order Region",
    "Department Name",
    "Category Name",
    "Sales",
    "Order Profit Per Order",
]

# ---------------------------------------------------------------------------
# 3. OUTPUT HELPER
#    All output passes through out() so the terminal and saved report
#    always contain identical content.
# ---------------------------------------------------------------------------
_report_lines: list[str] = []


def out(text: str = "") -> None:
    print(text)
    _report_lines.append(text)


def section(title: str) -> None:
    bar = "=" * 70
    out(); out(bar); out(f"  {title}"); out(bar)


def subsection(title: str) -> None:
    out(); out(f"--- {title} ---")


# ---------------------------------------------------------------------------
# 4. UTILITY FUNCTIONS
# ---------------------------------------------------------------------------

def safe_rate(numerator: float, denominator: float) -> float:
    """
    Return (numerator / denominator * 100) as a percentage.
    Returns float('nan') if denominator is zero or NaN.
    All rate calculations in this script use this function.
    """
    if denominator and not np.isnan(denominator) and denominator > 0:
        return (numerator / denominator) * 100
    return float("nan")


def fmt_rate(value: float, decimals: int = 2) -> str:
    """Format a rate value for terminal output; shows 'N/A' for NaN."""
    if np.isnan(value):
        return "N/A"
    return f"{value:.{decimals}f}%"


def fmt_num(value: float, decimals: int = 2) -> str:
    """Format a numeric value; shows 'N/A' for NaN."""
    if np.isnan(value):
        return "N/A"
    return f"{value:,.{decimals}f}"


# ---------------------------------------------------------------------------
# 5. LOAD & VALIDATE
# ---------------------------------------------------------------------------

def load_cleaned_csv() -> pd.DataFrame:
    if not CLEANED_CSV.exists():
        print(
            f"\n[ERROR] Cleaned dataset not found:\n  {CLEANED_CSV}\n"
            "Please run scripts/02_cleaning.py first."
        )
        sys.exit(1)
    df = pd.read_csv(CLEANED_CSV, low_memory=False)
    out(f"  Loaded  : {CLEANED_CSV.name}")
    out(f"  Shape   : {df.shape[0]:,} rows \u00d7 {df.shape[1]} columns")
    return df


def validate_required_columns(df: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        print("\n[ERROR] Required column(s) not found in cleaned dataset:")
        for c in missing:
            print(f"  \u2022 {c}")
        print(
            "Ensure scripts/02_cleaning.py completed successfully "
            "and produced all expected derived columns."
        )
        sys.exit(1)
    out(f"  All {len(REQUIRED_COLUMNS)} required columns present.  \u2713")


def validate_delivery_statuses(df: pd.DataFrame) -> None:
    """
    Confirm that every value in 'Delivery Status' is non-null and belongs
    to EXPECTED_STATUSES.

    HARD STOP: If any null or unexpected status is found, print exact counts
    and exit with code 1. No KPI table or CSV export is produced until
    this validation passes.
    """
    subsection("Delivery Status — observed vs expected")
    observed    = set(df["Delivery Status"].dropna().unique())
    unexpected  = observed - EXPECTED_STATUSES
    null_count  = int(df["Delivery Status"].isnull().sum())

    out(f"  Expected   : {sorted(EXPECTED_STATUSES)}")
    out(f"  Observed   : {sorted(observed)}")
    out(f"  Null count : {null_count:,}")

    if null_count > 0 or unexpected:
        print("\n[HARD STOP] Delivery Status validation failed.")
        print(
            "No KPI tables or CSV exports will be produced "
            "until this is resolved.\n"
        )
        if null_count > 0:
            print(f"  Null 'Delivery Status' count: {null_count:,} row(s)")
        if unexpected:
            print("  Unexpected value(s) and their row counts:")
            for val in sorted(unexpected):
                n = int((df["Delivery Status"] == val).sum())
                print(f"    '{val}': {n:,} rows")
        print()
        print(
            "Action required: inspect the cleaned dataset and either\n"
            "  (a) update EXPECTED_STATUSES if this is a valid business category,\n"
            "  (b) fix the source data in scripts/02_cleaning.py and re-run."
        )
        sys.exit(1)

    out("  All observed values are within the expected set with 0 nulls.  \u2713")


def validate_is_late(df: pd.DataFrame) -> None:
    """
    Validate the 'is_late' flag consistency against 'Delivery Status':
      - Must be numeric and contain only 0 and 1, with no nulls.
      - 'Late delivery' must correspond to is_late == 1.
      - All other expected delivery statuses must correspond to is_late == 0.

    HARD STOP: If any non-numeric type, nulls, invalid values, or status
    mismatches exist, print exact counts and exit with code 1 before any
    KPI calculations or exports.
    """
    subsection("'is_late' flag validation")
    null_count    = int(df["is_late"].isnull().sum())
    is_numeric    = pd.api.types.is_numeric_dtype(df["is_late"]) and not pd.api.types.is_bool_dtype(df["is_late"])
    observed_vals = set(df["is_late"].dropna().unique())
    invalid_vals  = observed_vals - {0, 1}

    # Consistency checks against Delivery Status
    late_not_one   = int(
        ((df["Delivery Status"] == "Late delivery") & (df["is_late"] != 1)).sum()
    )
    other_not_zero = int(
        ((df["Delivery Status"] != "Late delivery") & (df["is_late"] != 0)).sum()
    )
    total_mismatches = late_not_one + other_not_zero

    out(f"  Observed 'is_late' values : {sorted(observed_vals)}")
    out(f"  Null count                : {null_count:,}")
    out(f"  Status-flag mismatches    : {total_mismatches:,}")

    if null_count > 0 or not is_numeric or invalid_vals or total_mismatches > 0:
        print("\n[HARD STOP] 'is_late' validation failed.")
        print(
            "No KPI tables or CSV exports will be produced "
            "until this is resolved.\n"
        )
        if not is_numeric:
            print(f"  'is_late' must be numeric, but has dtype '{df['is_late'].dtype}'.")
        if null_count > 0:
            print(f"  Null 'is_late' count: {null_count:,} row(s)")
        if invalid_vals:
            print(f"  Unexpected 'is_late' value(s): {sorted(invalid_vals)}")
            for val in sorted(invalid_vals):
                n = int((df["is_late"] == val).sum())
                print(f"    Value '{val}': {n:,} rows")
        if total_mismatches > 0:
            print(f"  Total status-flag mismatches: {total_mismatches:,} row(s)")
            if late_not_one > 0:
                print(
                    f"    'Late delivery' with is_late != 1: {late_not_one:,} row(s)"
                )
            if other_not_zero > 0:
                print(
                    f"    Other delivery status with is_late != 0: {other_not_zero:,} row(s)"
                )
        print()
        print(
            "Action required: inspect scripts/02_cleaning.py to ensure 'is_late'\n"
            "is derived consistently as numeric 0/1 from 'Delivery Status' and re-run."
        )
        sys.exit(1)

    out("  'is_late' values and status alignments are valid.  \u2713")


# ---------------------------------------------------------------------------
# 6. SECTION A — FINANCIAL AGGREGATION GRAIN INSPECTION
#    Must run before the KPI scorecard so the order-level sums (or their
#    unavailability) can be included in the scorecard output.
# ---------------------------------------------------------------------------

def inspect_financial_grain(df: pd.DataFrame) -> dict:
    """
    For each financial field ('Sales', 'Order Profit Per Order'), check:
      1. Missing values (nulls).
      2. Consistency across rows sharing an Order Id.

    If any value is missing or varies across rows of the same order:
      - The order-level sum is marked UNAVAILABLE.
      - Deduplication via first() is never used to bypass inconsistencies.
      - The row-level sum is used instead, with an explicit caveat label.
    If and only if there are NO missing values and values are consistent across ALL orders:
      - Deduplication to one row per Order Id is valid.
      - The order-level sum is computed and reported as an order-level candidate (not a confirmed business total).

    Returns a dict consumed by calc_overall_kpis().
    """
    section("SECTION A \u2014 FINANCIAL AGGREGATION GRAIN INSPECTION")
    out(
        "  Checking whether 'Sales' and 'Order Profit Per Order' have missing values\n"
        "  and are consistent within each Order Id before computing financial totals."
    )

    result: dict = {
        "sales_order_level_available" : False,
        "profit_order_level_available": False,
        "sales_order_level_sum"       : None,
        "profit_order_level_sum"      : None,
    }

    for field in ["Sales", "Order Profit Per Order"]:
        is_sales = (field == "Sales")
        key_avail = "sales_order_level_available"  if is_sales else "profit_order_level_available"
        key_sum   = "sales_order_level_sum"        if is_sales else "profit_order_level_sum"

        subsection(f"'{field}'")

        missing_count      = int(df[field].isnull().sum())
        nunique_per_order  = df.groupby("Order Id")[field].nunique()
        total_orders       = int(nunique_per_order.shape[0])
        orders_consistent  = int((nunique_per_order == 1).sum())
        orders_varying     = int((nunique_per_order >  1).sum())

        out(f"  Missing values in '{field}'                   : {missing_count:,}")
        out(f"  Unique Order IDs inspected                    : {total_orders:,}")
        out(f"  Orders where '{field}' is the same on all rows: {orders_consistent:,}")
        out(f"  Orders where '{field}' varies across rows      : {orders_varying:,}")

        if missing_count > 0:
            result[key_avail] = False
            result[key_sum]   = None
            out(
                f"  [WARNING] '{field}' contains {missing_count:,} missing value(s).\n"
                "  Decision: order-level sum is UNAVAILABLE due to missing values.\n"
                "  Using row-level sum instead (labelled explicitly in outputs)."
            )
            if orders_varying > 0:
                out(
                    f"  [NOTE] '{field}' also varies within {orders_varying:,} "
                    "Order Id(s)."
                )
        elif orders_varying > 0:
            # Unsafe: some orders have different values across rows
            result[key_avail] = False
            result[key_sum]   = None
            out(
                f"  [WARNING] '{field}' varies within {orders_varying:,} "
                f"Order Id(s).\n"
                "  Decision: order-level sum is UNAVAILABLE.\n"
                "  Using row-level sum instead (labelled explicitly in outputs)."
            )
        else:
            # Safe: no missing values and all orders have one consistent value — deduplicate by Order Id
            deduped_sum = (
                df.drop_duplicates(subset="Order Id", keep="first")[field].sum()
            )
            result[key_avail] = True
            result[key_sum]   = deduped_sum
            out(
                f"  Decision: '{field}' is consistent across every Order Id with no missing values.\n"
                f"  Order-level candidate sum (one row kept per Order Id): "
                f"{deduped_sum:,.2f}  \u2713\n"
                "  (Note: Order-level candidate only, not a confirmed business total.)"
            )

    return result


# ---------------------------------------------------------------------------
# 7. SECTION B — OVERALL KPI SCORECARD
# ---------------------------------------------------------------------------

def calc_overall_kpis(df: pd.DataFrame, fin: dict) -> tuple[pd.DataFrame, float]:
    """
    Calculate the dataset-wide KPI scorecard.
    Returns (kpi_df, overall_late_rate_pct) for use downstream.
    """
    section("SECTION B \u2014 OVERALL KPI SCORECARD")

    total_rows         = len(df)
    unique_orders      = df["Order Id"].nunique()
    late_rows          = int(df["is_late"].sum())
    ontime_early_rows  = int(df["Delivery Status"].isin(ONTIME_EARLY_STATUSES).sum())
    cancelled_rows     = int((df["Delivery Status"] == CANCELLED_STATUS).sum())
    other_rows         = total_rows - late_rows - ontime_early_rows - cancelled_rows

    late_rate          = safe_rate(late_rows,         total_rows)
    ontime_early_rate  = safe_rate(ontime_early_rows, total_rows)
    cancelled_rate     = safe_rate(cancelled_rows,    total_rows)
    other_rate         = safe_rate(other_rows,        total_rows)
    coverage_check     = sum(
        r for r in [late_rate, ontime_early_rate, cancelled_rate, other_rate]
        if not np.isnan(r)
    )

    avg_delay_all      = df["delivery_delay_days"].mean()
    avg_delay_late     = (
        df.loc[df["is_late"] == 1, "delivery_delay_days"].mean()
        if late_rows > 0 else float("nan")
    )

    sales_row          = df["Sales"].sum()
    profit_row         = df["Order Profit Per Order"].sum()
    sales_late         = df.loc[df["is_late"] == 1, "Sales"].sum()
    profit_late        = df.loc[df["is_late"] == 1, "Order Profit Per Order"].sum()
    sales_late_pct     = safe_rate(sales_late, sales_row)

    # Helpers for optional order-level values
    def order_val(available: bool, val) -> object:
        return round(val, 2) if available and val is not None else "UNAVAILABLE"

    rows = [
        (
            "total_rows",
            total_rows,
            "rows", "row",
            "One row = one order line item in the dataset",
        ),
        (
            "unique_order_count",
            unique_orders,
            "orders", "order",
            "Distinct Order Id values — not necessarily completed or delivered orders",
        ),
        (
            "late_rows",
            late_rows,
            "rows", "row",
            "Rows where Delivery Status == 'Late delivery'",
        ),
        (
            "late_rate_pct",
            round(late_rate, 4),
            "%", "row",
            "late_rows / total_rows \u00d7 100",
        ),
        (
            "ontime_early_rows",
            ontime_early_rows,
            "rows", "row",
            "Rows where status is 'Advance shipping' or 'Shipping on time'",
        ),
        (
            "ontime_early_rate_pct",
            round(ontime_early_rate, 4),
            "%", "row",
            "ontime_early_rows / total_rows \u00d7 100 "
            "(NOT calculated as 1 \u2212 late_rate)",
        ),
        (
            "cancelled_rows",
            cancelled_rows,
            "rows", "row",
            "Rows where Delivery Status == 'Shipping canceled'",
        ),
        (
            "cancelled_rate_pct",
            round(cancelled_rate, 4),
            "%", "row",
            "cancelled_rows / total_rows \u00d7 100",
        ),
        (
            "other_status_rows",
            other_rows,
            "rows", "row",
            "Rows with a status outside the four expected values (should be 0)",
        ),
        (
            "coverage_check_pct",
            round(coverage_check, 4),
            "%", "row",
            "Sum of all four rate columns — should equal 100.0",
        ),
        (
            "avg_delay_all_rows_days",
            round(avg_delay_all, 4),
            "days", "row",
            "Mean delivery_delay_days across all rows (includes negatives for early)",
        ),
        (
            "avg_delay_late_rows_days",
            round(avg_delay_late, 4) if not np.isnan(avg_delay_late) else "N/A",
            "days", "row",
            "Mean delivery_delay_days for late rows only",
        ),
        (
            "sales_row_level_sum",
            round(sales_row, 2),
            "currency", "row",
            "sum(Sales) at row level — may include repeated values across line items",
        ),
        (
            "sales_order_level_sum",
            order_val(fin["sales_order_level_available"], fin["sales_order_level_sum"]),
            "currency", "order",
            "Order-level candidate (deduplicated by Order Id) — not a confirmed business total",
        ),
        (
            "profit_row_level_sum",
            round(profit_row, 2),
            "currency", "row",
            "sum(Order Profit Per Order) at row level",
        ),
        (
            "profit_order_level_sum",
            order_val(fin["profit_order_level_available"], fin["profit_order_level_sum"]),
            "currency", "order",
            "Order-level candidate (deduplicated by Order Id) — not a confirmed business total",
        ),
        (
            "sales_on_late_rows",
            round(sales_late, 2),
            "currency", "row",
            "Sales associated with late rows (row-level sum) — NOT lost revenue",
        ),
        (
            "profit_on_late_rows",
            round(profit_late, 2),
            "currency", "row",
            "Order Profit Per Order associated with late rows — row-level sum",
        ),
        (
            "sales_on_late_rows_pct",
            round(sales_late_pct, 4) if not np.isnan(sales_late_pct) else "N/A",
            "%", "row",
            "sales_on_late_rows / sales_row_level_sum \u00d7 100",
        ),
    ]

    kpi_df = pd.DataFrame(
        rows, columns=["metric_name", "value", "unit", "grain", "note"]
    )

    out(f"\n  {'Metric':<35}  {'Value':>15}  {'Unit':<10}  {'Grain'}")
    out(f"  {'-'*35}  {'-'*15}  {'-'*10}  {'-'*10}")
    for _, row in kpi_df.iterrows():
        out(
            f"  {row['metric_name']:<35}  {str(row['value']):>15}  "
            f"{row['unit']:<10}  {row['grain']}"
        )

    if abs(coverage_check - 100.0) > 0.01:
        out()
        out(
            f"  [WARNING] Coverage check = {coverage_check:.4f}% "
            "(does not sum to 100%)."
        )
        out("  Investigate: some rows may carry unexpected Delivery Status values.")

    return kpi_df, late_rate


# ---------------------------------------------------------------------------
# 8. SEGMENT AGGREGATION — shared function used by all breakdowns
# ---------------------------------------------------------------------------

def aggregate_segment(
    df: pd.DataFrame,
    group_cols: list[str],
    overall_late_rate: float,
) -> pd.DataFrame:
    """
    Aggregate delivery performance and financial metrics grouped by
    one or more columns.

    High-risk flagging requires BOTH:
      (a) row_count >= MIN_SEGMENT_ROWS
      (b) late_rate_pct > overall_late_rate + HIGH_RISK_THRESHOLD

    All rate calculations use safe_rate() — no division by zero.
    NaN rates are stored as float('nan') and visible in the CSV.
    """
    records = []

    for keys, grp in df.groupby(group_cols, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)

        row_count          = len(grp)
        late_rows          = int(grp["is_late"].sum())
        ontime_early_rows  = int(grp["Delivery Status"].isin(ONTIME_EARLY_STATUSES).sum())
        cancelled_rows     = int((grp["Delivery Status"] == CANCELLED_STATUS).sum())

        late_rate          = safe_rate(late_rows,         row_count)
        ontime_early_rate  = safe_rate(ontime_early_rows, row_count)
        cancelled_rate     = safe_rate(cancelled_rows,    row_count)

        avg_delay_all      = grp["delivery_delay_days"].mean()
        late_mask          = grp["is_late"] == 1
        avg_delay_late     = (
            grp.loc[late_mask, "delivery_delay_days"].mean()
            if late_mask.any() else float("nan")
        )

        sales_all          = grp["Sales"].sum()
        sales_late         = grp.loc[late_mask, "Sales"].sum()
        profit_all         = grp["Order Profit Per Order"].sum()
        profit_late        = grp.loc[late_mask, "Order Profit Per Order"].sum()

        meets_volume       = row_count >= MIN_SEGMENT_ROWS
        above_threshold    = (
            (late_rate - overall_late_rate) > HIGH_RISK_THRESHOLD
            if not np.isnan(late_rate) else False
        )
        is_high_risk       = meets_volume and above_threshold

        record = dict(zip(group_cols, keys))
        record.update({
            "row_count"               : row_count,
            "late_rows"               : late_rows,
            "late_rate_pct"           : round(late_rate, 4),
            "ontime_early_rows"       : ontime_early_rows,
            "ontime_early_rate_pct"   : round(ontime_early_rate, 4),
            "cancelled_rows"          : cancelled_rows,
            "cancelled_rate_pct"      : round(cancelled_rate, 4),
            "avg_delay_all_rows_days" : round(avg_delay_all, 4),
            "avg_delay_late_rows_days": round(float(avg_delay_late), 4)
                                        if not np.isnan(avg_delay_late)
                                        else float("nan"),
            "sales_on_all_rows"       : round(sales_all, 2),
            "sales_on_late_rows"      : round(sales_late, 2),
            "profit_on_all_rows"      : round(profit_all, 2),
            "profit_on_late_rows"     : round(profit_late, 2),
            "meets_volume_threshold"  : meets_volume,
            "late_rate_above_threshold": above_threshold,
            "is_high_risk"            : is_high_risk,
        })
        records.append(record)

    result_df = (
        pd.DataFrame(records)
        .sort_values("late_rate_pct", ascending=False)
        .reset_index(drop=True)
    )
    return result_df


def print_segment_table(
    seg_df: pd.DataFrame,
    group_cols: list[str],
    max_label_width: int = 38,
) -> None:
    """Print a compact terminal summary of a segment aggregation."""
    out()
    out(
        f"  {'Segment':<{max_label_width}}  {'Rows':>7}  {'Late%':>6}  "
        f"{'OTE%':>6}  {'Cxl%':>6}  {'HighRisk':>8}"
    )
    out(
        f"  {'-'*max_label_width}  {'-'*7}  {'-'*6}  "
        f"{'-'*6}  {'-'*6}  {'-'*8}"
    )
    for _, row in seg_df.iterrows():
        label = " | ".join(str(row[c]) for c in group_cols)
        if len(label) > max_label_width:
            label = label[: max_label_width - 1] + "\u2026"
        out(
            f"  {label:<{max_label_width}}  "
            f"{row['row_count']:>7,}  "
            f"{fmt_rate(row['late_rate_pct'], 1):>6}  "
            f"{fmt_rate(row['ontime_early_rate_pct'], 1):>6}  "
            f"{fmt_rate(row['cancelled_rate_pct'], 1):>6}  "
            f"{'YES' if row['is_high_risk'] else 'no':>8}"
        )
    out(f"  (OTE% = on-time + early rate; Cxl% = cancellation rate)")


# ---------------------------------------------------------------------------
# 9. SECTION H — HIGH-RISK SEGMENT CONSOLIDATION
# ---------------------------------------------------------------------------

def consolidate_high_risk(
    seg_dfs: dict[str, pd.DataFrame],
    group_col_map: dict[str, list[str]],
    overall_late_rate: float,
) -> pd.DataFrame:
    """
    Collect all segments flagged is_high_risk = True across every breakdown.
    Generate a templated, value-driven recommendation for each.
    Recommendations describe a data-observed association, not a causal claim.
    """
    section("SECTION H \u2014 HIGH-RISK SEGMENT CONSOLIDATION")
    out(
        f"  Flagging criteria: row_count \u2265 {MIN_SEGMENT_ROWS} AND "
        f"late_rate_pct > {overall_late_rate:.2f}% + {HIGH_RISK_THRESHOLD} pp"
    )

    records = []
    for seg_type, seg_df in seg_dfs.items():
        cols     = group_col_map[seg_type]
        flagged  = seg_df[seg_df["is_high_risk"]]
        for _, row in flagged.iterrows():
            seg_value  = " | ".join(str(row[c]) for c in cols)
            excess     = round(row["late_rate_pct"] - overall_late_rate, 2)
            rec = (
                f"{seg_type} '{seg_value}' has a row-level late rate of "
                f"{row['late_rate_pct']:.2f}% against an overall rate of "
                f"{overall_late_rate:.2f}% \u2014 an excess of {excess:.2f} "
                f"percentage points. This segment accounts for "
                f"{row['row_count']:,} rows. "
                f"Sales associated with late rows total "
                f"{row['sales_on_late_rows']:,.2f} (row-level sum, not lost "
                f"revenue). This is a data-observed association, not an "
                "established cause."
            )
            records.append({
                "segment_type"            : seg_type,
                "segment_value"           : seg_value,
                "row_count"               : row["row_count"],
                "late_rate_pct"           : row["late_rate_pct"],
                "overall_late_rate_pct"   : round(overall_late_rate, 4),
                "excess_above_overall_pp" : excess,
                "sales_on_late_rows"      : row["sales_on_late_rows"],
                "meets_volume_threshold"  : row["meets_volume_threshold"],
                "recommendation_basis"    : rec,
            })

    if not records:
        out()
        out("  No segments meet both the volume and rate thresholds.")
        out("  Review individual breakdown tables above for context.")
        return pd.DataFrame()

    consol_df = (
        pd.DataFrame(records)
        .sort_values("excess_above_overall_pp", ascending=False)
        .reset_index(drop=True)
    )

    out(f"\n  {len(consol_df)} high-risk segment(s) identified:\n")
    for _, row in consol_df.iterrows():
        out(f"  [{row['segment_type']}] {row['segment_value']}")
        for line in textwrap.wrap(row["recommendation_basis"], width=66):
            out(f"    {line}")
        out()

    return consol_df


# ---------------------------------------------------------------------------
# 10. SECTION I — CANCELLATION ANALYSIS
#     Reported separately from late-delivery analysis throughout.
# ---------------------------------------------------------------------------

def cancellation_analysis(df: pd.DataFrame) -> None:
    """
    Report cancellation rates at the overall level and broken down by
    Shipping Mode, Market, and Department Name.
    Cancellations are never conflated with late-delivery rows.
    """
    section("SECTION I \u2014 CANCELLATION ANALYSIS")
    out("  Reported separately from late-delivery analysis.")

    total_rows   = len(df)
    cxl_mask     = df["Delivery Status"] == CANCELLED_STATUS
    total_cxl    = int(cxl_mask.sum())
    overall_rate = safe_rate(total_cxl, total_rows)

    out(
        f"\n  Overall cancellation rate: "
        f"{total_cxl:,} / {total_rows:,} rows = "
        f"{fmt_rate(overall_rate)}"
    )

    for dim in ["Shipping Mode", "Market", "Department Name"]:
        if dim not in df.columns:
            out(f"\n  [SKIP] '{dim}' not found in cleaned dataset.")
            continue
        subsection(f"Cancellation rate by '{dim}'")
        out(
            f"  {dim:<35}  {'Total Rows':>10}  "
            f"{'Cancelled':>10}  {'Cxl%':>7}"
        )
        out(f"  {'-'*35}  {'-'*10}  {'-'*10}  {'-'*7}")
        for name, grp in df.groupby(dim, dropna=False):
            n_cxl = int((grp["Delivery Status"] == CANCELLED_STATUS).sum())
            rate  = safe_rate(n_cxl, len(grp))
            out(
                f"  {str(name):<35}  {len(grp):>10,}  "
                f"{n_cxl:>10,}  {fmt_rate(rate):>7}"
            )


# ---------------------------------------------------------------------------
# 11. SAVE HELPERS
# ---------------------------------------------------------------------------

def save_csv(df: pd.DataFrame, filename: str) -> None:
    """Save a DataFrame to data/exports/ as UTF-8 CSV, creating dir if needed."""
    DATA_EXPORTS.mkdir(parents=True, exist_ok=True)
    path = DATA_EXPORTS / filename
    df.to_csv(path, index=False, encoding="utf-8")
    out(f"  Saved \u2192 {path.name}  ({len(df):,} rows, {df.shape[1]} columns)")


def save_report() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text("\n".join(_report_lines), encoding="utf-8")
    print()
    print(f"  Risk analysis report saved \u2192 {REPORT_FILE}")


# ---------------------------------------------------------------------------
# 12. ENTRY POINT
# ---------------------------------------------------------------------------

def main() -> None:
    run_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    out("=" * 70)
    out("  Supply Chain Risk & Performance Analytics Dashboard")
    out("  Stage 3 \u2014 Script 03: Risk Analysis & KPI Calculation")
    out(f"  Run timestamp    : {run_timestamp}")
    out(f"  Project root     : {PROJECT_ROOT}")
    out(f"  Min segment rows : {MIN_SEGMENT_ROWS}")
    out(
        f"  High-risk delta  : overall late rate + "
        f"{HIGH_RISK_THRESHOLD} pp"
    )
    out("=" * 70)

    # -------------------------------------------------------------------------
    # STEP 0 — Load, validate columns, validate delivery statuses & is_late flag
    # Delivery-status and is_late validations are hard stops: no export is
    # produced until every row is verified valid and mutually consistent.
    # -------------------------------------------------------------------------
    section("STEP 0 \u2014 LOAD & VALIDATE")
    df = load_cleaned_csv()

    if len(df) == 0:
        print(
            "\n[ERROR] Cleaned dataset has 0 rows.\n"
            "Re-run scripts/02_cleaning.py before proceeding."
        )
        sys.exit(1)

    validate_required_columns(df)
    validate_delivery_statuses(df)
    validate_is_late(df)

    # -------------------------------------------------------------------------
    # SECTION A — Financial grain inspection (must precede KPI scorecard)
    # -------------------------------------------------------------------------
    fin = inspect_financial_grain(df)

    # -------------------------------------------------------------------------
    # SECTION B — Overall KPI scorecard
    # -------------------------------------------------------------------------
    kpi_df, overall_late_rate = calc_overall_kpis(df, fin)

    # -------------------------------------------------------------------------
    # SECTION C — Risk by shipping mode
    # -------------------------------------------------------------------------
    section("SECTION C \u2014 RISK BY SHIPPING MODE")
    mode_df = aggregate_segment(df, ["Shipping Mode"], overall_late_rate)
    print_segment_table(mode_df, ["Shipping Mode"])

    # -------------------------------------------------------------------------
    # SECTION D — Risk by market and region
    # -------------------------------------------------------------------------
    section("SECTION D \u2014 RISK BY MARKET AND REGION")
    subsection("By Market (broadest geographic level)")
    market_df = aggregate_segment(df, ["Market"], overall_late_rate)
    print_segment_table(market_df, ["Market"])

    subsection("By Order Region (within Market)")
    region_df = aggregate_segment(df, ["Market", "Order Region"], overall_late_rate)
    print_segment_table(region_df, ["Market", "Order Region"])

    # -------------------------------------------------------------------------
    # SECTION E — Risk by department
    # -------------------------------------------------------------------------
    section("SECTION E \u2014 RISK BY DEPARTMENT")
    dept_df = aggregate_segment(df, ["Department Name"], overall_late_rate)
    print_segment_table(dept_df, ["Department Name"])

    # -------------------------------------------------------------------------
    # SECTION F — Risk by category
    # -------------------------------------------------------------------------
    section("SECTION F \u2014 RISK BY CATEGORY")
    cat_df = aggregate_segment(
        df, ["Department Name", "Category Name"], overall_late_rate
    )
    print_segment_table(cat_df, ["Department Name", "Category Name"])

    # -------------------------------------------------------------------------
    # SECTION G — Financial exposure breakdown (Shipping Mode × Market)
    # Note: Output is a grouped Shipping Mode × Market breakdown, not a pivot table.
    # It aggregates delivery performance and financial metrics across both dimensions.
    # -------------------------------------------------------------------------
    section("SECTION G \u2014 FINANCIAL EXPOSURE BREAKDOWN (Mode \u00d7 Market)")
    exposure_df = aggregate_segment(
        df, ["Shipping Mode", "Market"], overall_late_rate
    )
    print_segment_table(exposure_df, ["Shipping Mode", "Market"])

    # -------------------------------------------------------------------------
    # SECTION H — High-risk segment consolidation
    # -------------------------------------------------------------------------
    seg_dfs = {
        "Shipping Mode": mode_df,
        "Market"       : market_df,
        "Region"       : region_df,
        "Department"   : dept_df,
        "Category"     : cat_df,
    }
    group_col_map = {
        "Shipping Mode": ["Shipping Mode"],
        "Market"       : ["Market"],
        "Region"       : ["Market", "Order Region"],
        "Department"   : ["Department Name"],
        "Category"     : ["Department Name", "Category Name"],
    }
    consol_df = consolidate_high_risk(seg_dfs, group_col_map, overall_late_rate)

    # -------------------------------------------------------------------------
    # SECTION I — Cancellation analysis (separate from late-delivery)
    # -------------------------------------------------------------------------
    cancellation_analysis(df)

    # -------------------------------------------------------------------------
    # SECTION J — Save all exports
    # Copies are used for the combined region file to avoid mutating
    # market_df and region_df (which are referenced in seg_dfs).
    # -------------------------------------------------------------------------
    section("SECTION J \u2014 SAVING EXPORTS")
    save_csv(kpi_df,  "kpi_summary.csv")
    save_csv(mode_df, "risk_by_shipping_mode.csv")

    market_export = market_df.copy()
    market_export["level"] = "Market"
    region_export = region_df.copy()
    region_export["level"] = "Region"
    region_combined = pd.concat(
        [market_export, region_export], ignore_index=True
    )
    save_csv(region_combined, "risk_by_region.csv")

    save_csv(dept_df,     "risk_by_department.csv")
    save_csv(cat_df,      "risk_by_category.csv")
    save_csv(exposure_df, "financial_exposure.csv")

    if not consol_df.empty:
        save_csv(consol_df, "high_risk_segments.csv")
    else:
        out("  high_risk_segments.csv not written — no segments qualified.")

    save_report()

    section("ANALYSIS COMPLETE")
    out("  All KPI tables and risk exports saved to data/exports/.")
    out("  Report saved to reports/risk_analysis_report.txt.")
    out("  Next step: import CSV exports into Power BI.")


if __name__ == "__main__":
    main()
