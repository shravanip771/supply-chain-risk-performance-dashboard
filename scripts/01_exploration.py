"""
=============================================================================
Supply Chain Risk & Performance Analytics Dashboard
Stage 2 — Script 01: Data Exploration & Profiling
=============================================================================
Purpose : Load and profile the raw DataCo Supply Chain datasets.
          Produce a readable terminal summary and save a text report.
Inputs  : data/raw/DataCoSupplyChainDataset.csv
          data/raw/DescriptionDataCoSupplyChain.csv
Outputs : reports/data_exploration_summary.txt  (written when script runs)
Read-only: Both source CSVs are never modified, overwritten, or deleted.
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
#    Resolve the project root from this file's own location so the script
#    works correctly regardless of which directory it is launched from.
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW     = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR  = PROJECT_ROOT / "reports"

MAIN_CSV = DATA_RAW / "DataCoSupplyChainDataset.csv"
DESC_CSV = DATA_RAW / "DescriptionDataCoSupplyChain.csv"

# ---------------------------------------------------------------------------
# 1. OUTPUT HELPER
#    All output goes through out() so the terminal and the saved report
#    always contain identical content.
# ---------------------------------------------------------------------------
_report_lines: list[str] = []


def out(text: str = "") -> None:
    print(text)
    _report_lines.append(text)


def section(title: str) -> None:
    bar = "=" * 70
    out()
    out(bar)
    out(f"  {title}")
    out(bar)


def subsection(title: str) -> None:
    out()
    out(f"--- {title} ---")


# ---------------------------------------------------------------------------
# 2. SAFE CSV LOADER WITH ENCODING FALLBACK
#    Try utf-8-sig first (handles UTF-8 files with BOM), then cp1252
#    (common Windows encoding), then latin-1 (broad byte-level fallback).
#    Exits with a clear, actionable message if the file is missing or if
#    no encoding succeeds.
# ---------------------------------------------------------------------------
ENCODINGS_TO_TRY = ["utf-8-sig", "cp1252", "latin-1"]


def load_csv_safely(filepath: Path, label: str) -> pd.DataFrame:
    """
    Load a CSV file, trying encodings in order until one succeeds.
    Exits with exit code 1 and a clear message on failure.
    """
    if not filepath.exists():
        print(f"\n[ERROR] Required file not found:\n  {filepath}")
        print(
            "Please ensure both CSV files are placed in data/raw/ "
            "before running this script."
        )
        sys.exit(1)

    for enc in ENCODINGS_TO_TRY:
        try:
            df = pd.read_csv(filepath, encoding=enc, low_memory=False)
            out(f"  Loaded  : {label}")
            out(f"  Encoding: {enc}  \u2713")
            return df
        except UnicodeDecodeError:
            continue

    print(
        f"\n[ERROR] Could not decode '{label}' with any of: {ENCODINGS_TO_TRY}\n"
        "Please inspect the file encoding and update ENCODINGS_TO_TRY if needed."
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# 3. CATEGORICAL COLUMNS OF INTEREST
#    Detected by actual column name — any name absent from the loaded
#    DataFrame is silently skipped, so no assumption is made about the schema.
# ---------------------------------------------------------------------------
CATEGORICAL_CANDIDATES = [
    # Shipping & delivery
    "Type",
    "Delivery Status",
    "Shipping Mode",
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    # Order
    "Order Status",
    # Product & department
    "Category Name",
    "Department Name",
    "Product Name",
    # Geography & customer
    "Market",
    "Order Region",
    "Order Country",
    "Order City",
    "Order State",
    "Customer Segment",
    "Customer City",
    "Customer Country",
    "Customer State",
]


# ---------------------------------------------------------------------------
# 4. EXPLORATION FUNCTIONS
#    These are only called after main() has verified total_rows > 0,
#    so all percentage calculations inside are unconditionally safe.
# ---------------------------------------------------------------------------

def explore_main_dataset(df: pd.DataFrame) -> None:
    total_rows = len(df)  # guaranteed > 0 by the check in main()

    # -- A. Basic dimensions -------------------------------------------------
    section("SECTION A — BASIC DIMENSIONS")
    out(f"  Rows    : {total_rows:,}")
    out(f"  Columns : {df.shape[1]}")

    subsection("All column names")
    for i, col in enumerate(df.columns, 1):
        out(f"  {i:>3}. {col}")

    # -- B. Data types -------------------------------------------------------
    section("SECTION B — COLUMN DATA TYPES")
    out(f"  {'Column':<45}  {'dtype'}")
    out(f"  {'-'*45}  {'-'*15}")
    for col, dtype in df.dtypes.items():
        out(f"  {col:<45}  {dtype}")

    # -- C. Missing values ---------------------------------------------------
    section("SECTION C — MISSING VALUES")
    missing     = df.isnull().sum()
    missing_pct = (missing / total_rows * 100).round(2)
    missing_df  = (
        pd.DataFrame({"Missing Count": missing, "Missing %": missing_pct})
        .query("`Missing Count` > 0")
        .sort_values("Missing %", ascending=False)
    )

    if missing_df.empty:
        out("  No missing values found in any column.")
    else:
        out(f"  {len(missing_df)} column(s) have missing values:\n")
        out(f"  {'Column':<45}  {'Missing Count':>13}  {'Missing %':>10}")
        out(f"  {'-'*45}  {'-'*13}  {'-'*10}")
        for col, row in missing_df.iterrows():
            out(
                f"  {col:<45}  "
                f"{int(row['Missing Count']):>13,}  "
                f"{row['Missing %']:>9.2f}%"
            )

    # -- D. Duplicate rows ---------------------------------------------------
    section("SECTION D — DUPLICATE ROWS")
    n_dupes = int(df.duplicated().sum())
    out(f"  Exact duplicate rows : {n_dupes:,}")
    if n_dupes > 0:
        # Safe: total_rows guaranteed > 0
        out(f"  As percentage        : {n_dupes / total_rows * 100:.2f}%")
    else:
        out("  No exact duplicates detected.")

    # -- E. Numerical summary ------------------------------------------------
    section("SECTION E — NUMERICAL COLUMN SUMMARY")
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    out(f"  {len(num_cols)} numerical column(s) detected.")

    if num_cols:
        summary = df[num_cols].describe().round(4)
        out()
        out(
            f"  {'Column':<45} {'count':>8} {'mean':>12} "
            f"{'std':>12} {'min':>10} {'50%':>10} {'max':>10}"
        )
        out(f"  {'-'*109}")
        for col in num_cols:
            s = summary[col]
            out(
                f"  {col:<45} {s['count']:>8.0f} {s['mean']:>12.4f} "
                f"{s['std']:>12.4f} {s['min']:>10.4f} "
                f"{s['50%']:>10.4f} {s['max']:>10.4f}"
            )

    # -- F. Categorical distributions ----------------------------------------
    section("SECTION F — CATEGORICAL COLUMN DISTRIBUTIONS")
    out("  Columns present in the dataset and listed as candidates are shown.")
    out("  Top 10 values shown per column.")

    found_any = False
    for col in CATEGORICAL_CANDIDATES:
        if col not in df.columns:
            continue
        found_any = True
        subsection(f'"{col}"')
        vc = df[col].value_counts(dropna=False).head(10)
        out(f"  {'Value':<40}  {'Count':>8}  {'%':>7}")
        out(f"  {'-'*40}  {'-'*8}  {'-'*7}")
        for val, count in vc.items():
            pct = count / total_rows * 100
            out(f"  {str(val):<40}  {count:>8,}  {pct:>6.2f}%")

    if not found_any:
        out()
        out("  None of the candidate categorical columns were found.")
        out("  Review SECTION A (column names) to identify categorical fields.")


def explore_description_dataset(df_desc: pd.DataFrame) -> None:
    """
    Print each row of the description file as labelled key-value pairs
    with text wrapping so long field definitions remain fully readable.
    """
    section("SECTION G — DESCRIPTION FILE STRUCTURE")
    out(f"  Rows    : {df_desc.shape[0]}")
    out(f"  Columns : {df_desc.shape[1]}")

    subsection("Column names in the description file")
    for col in df_desc.columns:
        out(f"  \u2022 {col}")

    subsection("Field definitions (each entry shown as key \u2192 value pairs)")
    wrap_width = 66  # usable characters within a 70-char terminal line

    for i, row in df_desc.iterrows():
        out()
        out(f"  {chr(9472) * 66}")
        out(f"  Entry {i + 1}")
        for col in df_desc.columns:
            raw_val = str(row[col]) if pd.notna(row[col]) else "(empty)"
            label   = f"  {col}: "
            indent  = " " * len(label)
            wrapped = textwrap.fill(
                raw_val,
                width=wrap_width,
                initial_indent=label,
                subsequent_indent=indent,
            )
            out(wrapped)


# ---------------------------------------------------------------------------
# 5. REPORT SAVER
# ---------------------------------------------------------------------------

def save_report() -> None:
    """Write the buffered output to reports/data_exploration_summary.txt."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_DIR / "data_exploration_summary.txt"
    report_path.write_text("\n".join(_report_lines), encoding="utf-8")
    print()
    print(f"  Report saved \u2192 {report_path}")


# ---------------------------------------------------------------------------
# 6. ENTRY POINT
# ---------------------------------------------------------------------------

def main() -> None:
    run_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    out("=" * 70)
    out("  Supply Chain Risk & Performance Analytics Dashboard")
    out("  Stage 2 \u2014 Script 01: Data Exploration & Profiling")
    out(f"  Run timestamp : {run_timestamp}")
    out(f"  Project root  : {PROJECT_ROOT}")
    out("=" * 70)

    section("LOADING DATASETS")
    df_main = load_csv_safely(MAIN_CSV, "DataCoSupplyChainDataset.csv")
    df_desc = load_csv_safely(DESC_CSV, "DescriptionDataCoSupplyChain.csv")

    # ------------------------------------------------------------------
    # Empty-dataset guard — checked here in main() so that:
    #   • explore_main_dataset() is never called on an empty frame
    #   • "EXPLORATION COMPLETE" is never printed
    #   • No report is saved for a meaningless empty-data run
    # ------------------------------------------------------------------
    if len(df_main) == 0:
        print(
            "\n[ERROR] The main dataset loaded with 0 rows.\n"
            f"  File : {MAIN_CSV}\n"
            "Please verify that the CSV file is not empty or corrupt "
            "and re-run this script."
        )
        sys.exit(1)

    explore_main_dataset(df_main)
    explore_description_dataset(df_desc)

    section("EXPLORATION COMPLETE")
    out("  Next step : Review the output above carefully.")
    out("  Then proceed to scripts/02_cleaning.py for data cleaning.")

    save_report()


if __name__ == "__main__":
    main()
