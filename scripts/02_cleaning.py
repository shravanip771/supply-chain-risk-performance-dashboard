"""
=============================================================================
Supply Chain Risk & Performance Analytics Dashboard
Stage 2 — Script 02: Data Cleaning & Validation
=============================================================================
Purpose : Clean and validate the raw DataCoSupplyChainDataset.csv.
          Save the analytical-ready dataset to data/processed/.
          Save a documented cleaning report to reports/.
Inputs  : data/raw/DataCoSupplyChainDataset.csv
Outputs : data/processed/supply_chain_cleaned.csv
          reports/data_cleaning_report.txt
Read-only: The source CSV is never modified, overwritten, or deleted.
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
#    Resolved from this file's own location so the script works correctly
#    regardless of which directory it is launched from.
# ---------------------------------------------------------------------------
PROJECT_ROOT   = Path(__file__).resolve().parent.parent
DATA_RAW       = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR    = PROJECT_ROOT / "reports"

MAIN_CSV    = DATA_RAW / "DataCoSupplyChainDataset.csv"
CLEANED_CSV = DATA_PROCESSED / "supply_chain_cleaned.csv"
REPORT_FILE = REPORTS_DIR / "data_cleaning_report.txt"

# ---------------------------------------------------------------------------
# 1. OUTPUT HELPER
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


def decision(label: str, reason: str) -> None:
    """Print and buffer a documented cleaning decision."""
    out(f"  [DECISION] {label}")
    indent = "             "
    for line in textwrap.wrap(reason, width=64):
        out(f"{indent}{line}")


# ---------------------------------------------------------------------------
# 2. SAFE CSV LOADER WITH ENCODING FALLBACK
#    Same encoding chain used in 01_exploration.py for consistency.
# ---------------------------------------------------------------------------
ENCODINGS_TO_TRY = ["utf-8-sig", "cp1252", "latin-1"]


def load_csv_safely(filepath: Path) -> pd.DataFrame:
    """
    Load a CSV trying encodings in order.
    Exits with exit code 1 and a clear message on failure.
    """
    if not filepath.exists():
        print(f"\n[ERROR] Required file not found:\n  {filepath}")
        print(
            "Please ensure the CSV is placed in data/raw/ "
            "before running this script."
        )
        sys.exit(1)

    for enc in ENCODINGS_TO_TRY:
        try:
            df = pd.read_csv(filepath, encoding=enc, low_memory=False)
            out(f"  Loaded  : {filepath.name}")
            out(f"  Encoding: {enc}  \u2713")
            return df
        except UnicodeDecodeError:
            continue

    print(
        f"\n[ERROR] Could not decode '{filepath.name}' "
        f"with any of: {ENCODINGS_TO_TRY}\n"
        "Please inspect the file encoding and update ENCODINGS_TO_TRY if needed."
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# 3. COLUMN DEFINITIONS
#    Explicit lists make every drop decision visible and reviewable.
#    No column is removed without a documented reason.
# ---------------------------------------------------------------------------

# Personal data — excluded from the analytical dataset
PII_COLUMNS = [
    "Customer Fname",    # personal name
    "Customer Lname",    # personal name (8 values missing; dropped as PII)
    "Customer Email",    # email address
    "Customer Password", # security credential — must not be retained
    "Customer Street",   # street address
]

# Columns with structural quality issues — each with a documented reason
QUALITY_DROPS = {
    "Product Description": (
        "100% missing (all 180,519 values are NaN). "
        "No analytical value; dropping unconditionally."
    ),
    "Order Zipcode": (
        "86.24% missing. Only ~13.76% of rows carry a value, making this "
        "column unreliable for any geographic analysis. Order Region, "
        "Order Country, Order City, and Order State cover geographic "
        "segmentation without this gap. Dropped from analytical dataset."
    ),
    "Product Image": (
        "Contains image URLs, not analytical data. "
        "No business metric depends on this field. Dropped."
    ),
}

# Date columns to parse — exact names from the description file
DATE_COLUMNS = [
    "order date (DateOrders)",
    "shipping date (DateOrders)",
]

# Columns where minor missingness is tolerated — documented here
TOLERATED_MISSING = {
    "Customer Zipcode": (
        "3 rows missing (~0.002%). Retained for geographic "
        "segmentation; missing values left as NaN and noted."
    ),
}


# ---------------------------------------------------------------------------
# 4. SNAPSHOT HELPER — before/after comparison
# ---------------------------------------------------------------------------

def snapshot(df: pd.DataFrame, label: str) -> dict:
    """Return a compact profile of a DataFrame for comparison."""
    return {
        "label" : label,
        "rows"  : len(df),
        "cols"  : df.shape[1],
        "missing": int(df.isnull().sum().sum()),
        "dupes" : int(df.duplicated().sum()),
    }


def print_snapshot(snap: dict) -> None:
    out(f"  Stage      : {snap['label']}")
    out(f"  Rows       : {snap['rows']:,}")
    out(f"  Columns    : {snap['cols']}")
    out(f"  Total NaN  : {snap['missing']:,}")
    out(f"  Exact dupes: {snap['dupes']:,}")


# ---------------------------------------------------------------------------
# 5. CLEANING STEPS
# ---------------------------------------------------------------------------

def step_validate_required_fields(df: pd.DataFrame) -> None:
    """
    Confirm required key columns exist and contain no null values.
    Exits with a clear error before any cleaning step runs if validation
    fails.

    Three checks are performed in order:
      1. All required column names are present in the dataset.
      2. No required column is entirely null.
      3. 'Order Id' specifically has zero missing values — a missing
         Order Id means the transaction cannot be reliably identified.

    The three derived-column sources ('Days for shipping (real)',
    'Days for shipment (scheduled)', 'Delivery Status') are validated
    here so that step_derive_columns() never silently skips them due
    to a missing column that should have been caught early.
    """
    required = [
        "Order Id",
        "order date (DateOrders)",
        "shipping date (DateOrders)",
        "Days for shipping (real)",
        "Days for shipment (scheduled)",
        "Delivery Status",
    ]

    # Check 1 — all required columns present
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        print("\n[ERROR] Required key column(s) not found in the dataset:")
        for c in missing_cols:
            print(f"  \u2022 {c}")
        sys.exit(1)

    # Check 2 — no required column is entirely null
    for col in required:
        if df[col].isnull().all():
            print(f"\n[ERROR] Required column '{col}' has no non-null values.")
            sys.exit(1)

    # Check 3 — Order Id must have zero missing values
    order_id_nulls = int(df["Order Id"].isnull().sum())
    if order_id_nulls > 0:
        print(
            f"\n[ERROR] 'Order Id' has {order_id_nulls:,} missing value(s).\n"
            "Every row must have a valid Order Id before cleaning can proceed.\n"
            "Inspect the source CSV and resolve missing Order Ids, then re-run."
        )
        sys.exit(1)

    out("  Required key columns present with no missing values.  \u2713")
    out(f"  'Order Id' \u2014 {df['Order Id'].nunique():,} unique values, "
        "0 missing.  \u2713")


def step_drop_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Drop PII and low-quality columns with a documented decision for each."""
    section("STEP 2 \u2014 COLUMN DROPS")

    all_drops: dict[str, str] = {}

    for col in PII_COLUMNS:
        all_drops[col] = "PII \u2014 personal data excluded from analytical dataset."

    for col, reason in QUALITY_DROPS.items():
        all_drops[col] = reason

    actually_dropped: list[str] = []
    not_found: list[str] = []

    for col, reason in all_drops.items():
        if col in df.columns:
            decision(f"DROP '{col}'", reason)
            actually_dropped.append(col)
        else:
            not_found.append(col)

    if not_found:
        out()
        out("  The following planned drops were NOT found in the dataset")
        out("  (column may not exist under this name \u2014 review column list):")
        for col in not_found:
            out(f"    \u2022 {col}")

    df = df.drop(columns=actually_dropped)
    out()
    out(f"  Columns dropped   : {len(actually_dropped)}")
    out(f"  Columns remaining : {df.shape[1]}")
    return df


def step_convert_dates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convert date columns to datetime64.

    Uses errors='coerce' so unparseable strings become NaT rather than
    raising an exception.

    HARD STOP: If any value that was non-null before conversion becomes
    NaT after conversion (i.e. a real date string failed to parse), the
    script exits with exit code 1 before saving anything. This prevents
    silently corrupting every date-based KPI calculation downstream.
    """
    section("STEP 3 \u2014 DATE COLUMN CONVERSION")
    conversion_failures: dict[str, int] = {}

    for col in DATE_COLUMNS:
        if col not in df.columns:
            out(f"  [SKIP] Column not found: '{col}'")
            continue

        # Count non-null values before conversion
        non_null_before = int(df[col].notna().sum())

        # Convert — unparseable strings become NaT
        df[col] = pd.to_datetime(df[col], errors="coerce", dayfirst=False)

        # Count non-null values after conversion
        non_null_after = int(df[col].notna().sum())

        # Newly introduced NaTs = values present before that failed to parse
        new_failures = non_null_before - non_null_after

        out(f"  '{col}'")
        out(f"    Non-null before conversion : {non_null_before:,}")
        out(f"    Non-null after  conversion : {non_null_after:,}")
        out(f"    Newly unparseable \u2192 NaT    : {new_failures:,}")

        if new_failures == 0:
            out("    Result: All values parsed successfully.  \u2713")
        else:
            out(
                f"    [ERROR] {new_failures:,} value(s) that were non-null before "
                "conversion could not be parsed."
            )
            conversion_failures[col] = new_failures

    # Hard stop — do not proceed if any real date value was lost
    if conversion_failures:
        print("\n" + "=" * 70)
        print("[HARD STOP] Date conversion produced unexpected NaT values.")
        print("The cleaned dataset has NOT been saved.")
        print()
        print("Affected columns:")
        for col, n in conversion_failures.items():
            print(f"  \u2022 '{col}': {n:,} newly unparseable value(s)")
        print()
        print("Next steps:")
        print("  1. Inspect the raw CSV for non-standard date formats in these columns.")
        print("  2. Update the pd.to_datetime() call with the correct 'format=' argument.")
        print("  3. Re-run this script.")
        sys.exit(1)

    return df


def step_derive_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add derived columns used in downstream KPI calculations.
    No existing column values are altered.

    delivery_delay_days : actual minus scheduled shipping days.
                          Positive = late, zero = on time, negative = early.
    is_late             : 1 only when Delivery Status is exactly
                          'Late delivery'. Cancelled shipments are reported
                          separately and are NOT counted as late deliveries.
    """
    section("STEP 4 \u2014 DERIVED COLUMNS")

    # -- delivery_delay_days -------------------------------------------------
    real_col      = "Days for shipping (real)"
    scheduled_col = "Days for shipment (scheduled)"

    if real_col in df.columns and scheduled_col in df.columns:
        df["delivery_delay_days"] = df[real_col] - df[scheduled_col]
        out(f"  'delivery_delay_days' = '{real_col}' \u2212 '{scheduled_col}'")
        out("  Positive \u2192 late | Zero \u2192 on time | Negative \u2192 early")
        out(
            f"  Range: {df['delivery_delay_days'].min():.0f} to "
            f"{df['delivery_delay_days'].max():.0f} days"
        )
    else:
        out(
            "  [SKIP] 'delivery_delay_days' not derived \u2014 "
            "one or both source columns not found."
        )

    # -- is_late -------------------------------------------------------------
    status_col = "Delivery Status"

    if status_col in df.columns:
        out()

        # Report all observed status values before flagging
        observed = df[status_col].value_counts(dropna=False)
        subsection(f"'{status_col}' \u2014 all observed values")
        total = len(df)
        out(f"  {'Status Value':<35}  {'Count':>8}  {'%':>7}")
        out(f"  {'-'*35}  {'-'*8}  {'-'*7}")
        for val, count in observed.items():
            out(f"  {str(val):<35}  {count:>8,}  {count / total * 100:>6.2f}%")

        # is_late = 1 only for the exact string "Late delivery"
        df["is_late"] = (df[status_col] == "Late delivery").astype(int)

        n_late           = int(df["is_late"].sum())
        n_cancelled      = int((df[status_col] == "Shipping canceled").sum())
        n_other_statuses = int(total - n_late - n_cancelled)

        subsection("'is_late' flag \u2014 derivation summary")
        out(
            "  Definition: is_late = 1 when Delivery Status == "
            "'Late delivery' exactly."
        )
        out(
            "  Cancelled shipments are NOT counted as late; "
            "reported separately below."
        )
        out()
        out(f"  {'Category':<35}  {'Count':>8}  {'%':>7}")
        out(f"  {'-'*35}  {'-'*8}  {'-'*7}")
        out(
            f"  {'Late delivery (is_late = 1)':<35}  {n_late:>8,}  "
            f"{n_late / total * 100:>6.2f}%"
        )
        out(
            f"  {'Shipping canceled (separate)':<35}  {n_cancelled:>8,}  "
            f"{n_cancelled / total * 100:>6.2f}%"
        )
        out(
            f"  {'Other statuses (not late/cancelled)':<35}  "
            f"{n_other_statuses:>8,}  "
            f"{n_other_statuses / total * 100:>6.2f}%"
        )
        out()
        out("  Note: 'Shipping canceled' is flagged here for awareness.")
        out(
            "  It will be analysed as a distinct segment "
            "in scripts/03_risk_analysis.py."
        )

    else:
        out(
            f"  [SKIP] 'is_late' not derived \u2014 "
            f"'{status_col}' column not found."
        )

    return df


def step_report_tolerated_missing(df: pd.DataFrame) -> None:
    """
    Report columns where minor missing values are retained rather than
    imputed or row-dropped, with documented justifications.
    """
    section("STEP 5 \u2014 TOLERATED MISSING VALUES")
    out("  These columns retain NaN values deliberately.")
    out("  No rows are dropped. Reasons are documented below.")
    out()

    for col, reason in TOLERATED_MISSING.items():
        if col not in df.columns:
            out(
                f"  [NOT FOUND] '{col}' \u2014 "
                "column may have been dropped in an earlier step."
            )
            continue
        n_missing = int(df[col].isnull().sum())
        pct       = n_missing / len(df) * 100 if len(df) > 0 else 0.0
        out(f"  '{col}'")
        out(f"    Missing: {n_missing:,} rows ({pct:.3f}%)")
        indent = "    "
        for line in textwrap.wrap(f"Rationale: {reason}", width=66):
            out(f"{indent}{line}")
        out()


def step_final_validation(df: pd.DataFrame) -> None:
    """
    Post-cleaning summary: remaining missing values in retained columns,
    complete column list, and dtype confirmation.
    """
    section("STEP 6 \u2014 POST-CLEANING VALIDATION")

    subsection("Remaining missing values (retained columns only)")
    missing     = df.isnull().sum()
    missing_pct = (missing / len(df) * 100).round(4) if len(df) > 0 else missing * 0
    has_missing = missing[missing > 0]

    if has_missing.empty:
        out("  No missing values remain in any retained column.")
    else:
        out(f"  {'Column':<45}  {'Missing':>8}  {'%':>8}")
        out(f"  {'-'*45}  {'-'*8}  {'-'*8}")
        for col in has_missing.index:
            out(
                f"  {col:<45}  {int(missing[col]):>8,}  "
                f"{missing_pct[col]:>7.3f}%"
            )

    subsection("Final column list and dtypes")
    out(f"  {'#':<4}  {'Column':<45}  {'dtype'}")
    out(f"  {'-'*4}  {'-'*45}  {'-'*15}")
    for i, (col, dtype) in enumerate(df.dtypes.items(), 1):
        out(f"  {i:<4}  {col:<45}  {dtype}")


# ---------------------------------------------------------------------------
# 6. SAVE OUTPUTS
# ---------------------------------------------------------------------------

def save_cleaned_dataset(df: pd.DataFrame) -> None:
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEANED_CSV, index=False, encoding="utf-8")
    size_mb = CLEANED_CSV.stat().st_size / 1_048_576
    out()
    out(f"  Cleaned dataset saved \u2192 {CLEANED_CSV}")
    out(f"  File size : {size_mb:.2f} MB")
    out(f"  Rows      : {len(df):,}")
    out(f"  Columns   : {df.shape[1]}")


def save_report() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text("\n".join(_report_lines), encoding="utf-8")
    print()
    print(f"  Cleaning report saved \u2192 {REPORT_FILE}")


# ---------------------------------------------------------------------------
# 7. ENTRY POINT
# ---------------------------------------------------------------------------

def main() -> None:
    run_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    out("=" * 70)
    out("  Supply Chain Risk & Performance Analytics Dashboard")
    out("  Stage 2 \u2014 Script 02: Data Cleaning & Validation")
    out(f"  Run timestamp : {run_timestamp}")
    out(f"  Project root  : {PROJECT_ROOT}")
    out("=" * 70)

    # -- Load ----------------------------------------------------------------
    section("STEP 1 \u2014 LOAD & VALIDATE RAW DATA")
    df = load_csv_safely(MAIN_CSV)

    if len(df) == 0:
        print(
            f"\n[ERROR] The dataset loaded with 0 rows.\n"
            f"  File: {MAIN_CSV}\n"
            "Please verify the CSV is not empty or corrupt and re-run."
        )
        sys.exit(1)

    step_validate_required_fields(df)

    snap_before = snapshot(df, "Before cleaning")
    out()
    subsection("Dataset profile \u2014 before cleaning")
    print_snapshot(snap_before)

    # -- Clean ---------------------------------------------------------------
    df = step_drop_columns(df)
    df = step_convert_dates(df)
    df = step_derive_columns(df)
    step_report_tolerated_missing(df)
    step_final_validation(df)

    # -- Before / after comparison -------------------------------------------
    section("BEFORE / AFTER COMPARISON")
    subsection("Before cleaning")
    print_snapshot(snap_before)
    subsection("After cleaning")
    print_snapshot(snapshot(df, "After cleaning"))

    # -- Save ----------------------------------------------------------------
    section("SAVING OUTPUTS")

    # Row-count guard — cleaning must never silently drop rows.
    # Column drops, date conversion, and derived columns must not
    # affect the number of rows. Any difference means an unintended
    # drop occurred somewhere in the cleaning pipeline.
    if len(df) != snap_before["rows"]:
        rows_lost = snap_before["rows"] - len(df)
        print(
            "\n[HARD STOP] Row count changed during cleaning.\n"
            f"  Before : {snap_before['rows']:,} rows\n"
            f"  After  : {len(df):,} rows\n"
            f"  Change : {rows_lost:+,} rows\n"
            "The cleaned dataset has NOT been saved.\n"
            "Review the cleaning steps above to identify unintended row drops."
        )
        sys.exit(1)

    save_cleaned_dataset(df)

    section("CLEANING COMPLETE")
    out("  The cleaned dataset is ready for SQL loading and KPI analysis.")
    out("  Next step: scripts/03_risk_analysis.py")

    save_report()


if __name__ == "__main__":
    main()
