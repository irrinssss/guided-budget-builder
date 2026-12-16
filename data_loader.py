"""
Guided Budget Builder - Data Ingestion & Schema Validation
===========================================================
This module loads, validates, and fingerprints the budget dataset.

Financial Hygiene Rules:
1. Immutability: The input CSV is read-only.
2. Full Schema Retention: All 85 original columns and IDs are preserved.
3. Blank vs Zero: Blanks are stored as None/empty, never converted to 0.00.
4. Currency Isolation: Currencies are tracked per row, never blindly summed.
5. Fingerprinting: SHA-256 hash ensures review decisions are strictly scoped
   to the exact dataset version.
"""

import hashlib
import os
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any

# Expected canonical column headers (85 columns)
EXPECTED_COLUMNS = [
    "Budget ID", "Budget Year", "Planning Year", "Data As Of",
    "Department", "IT Tower", "Cost Center Code", "Cost Center Name",
    "Budget Owner ID", "Budget Owner", "Budget Owner Role",
    "Country Code", "Country", "Location ID", "Location", "Location Type",
    "Site Status", "Site Closure Date", "Legal Entity Code", "Legal Entity",
    "Planned Legal Entity Code", "Supplier ID", "Supplier",
    "Cost Category Code", "Cost Category", "Cost Subcategory",
    "Description", "OPEX CAPEX", "Spend Type", "Cost Behavior",
    "Service Scope", "Project Code", "Contract ID", "PO Number",
    "Contractor ID", "Contractor Role", "Currency", "Rate Basis",
    "Quantity", "Unit Rate", "Service Start Date", "Service End Date",
    "Contract End Date", "Contract Status", "Auto Renewal",
    "Notice Period Days", "Payment Terms Days", "Months Budgeted 2026",
    "Billable Days 2026", "Contract Billable Days", "Total Contract Value",
    "Budget Amount 2026", "Actual YTD Sep 2026", "Forecast Amount 2026",
    "Renewal Decision 2027", "Owner Decision 2027", "Proposed Start Date 2027",
    "Proposed End Date 2027", "Owner Amount 2027", "Review Status",
    "Owner Comment", "Review Note", "Headquarters Flag", "Reporting Headquarters ID",
    "Company Code", "Company", "Subscription Flag", "Product ID",
    "Product Name", "Subscription Group ID", "Subscription Metric",
    "Subscription Decision Owner", "Price Period", "Planning Unit Rate 2027",
    "Planning Months 2027", "Planning Start Date", "Planning End Date",
    "Required Next Year", "Company Quantity 2027", "Current Group Allocation Pct",
    "Quantity Allocation Method", "Calculation Rule ID", "Calculation Rule",
    "Price Assumption Source", "Workflow Order"
]

MANDATORY_COLUMNS = [
    "Budget ID", "Budget Year", "Planning Year",
    "Budget Owner ID", "Budget Owner",
    "Location ID", "Location", "Legal Entity Code", "Legal Entity",
    "Cost Category", "Description", "Currency",
    "Calculation Rule ID"
]

ALLOWLISTED_RULES = {
    "SUB_QTY_MONTH", "SUB_QTY_YEAR", "SERVICE_TERM", "CONTRACTOR_DAYS", "ONE_OFF_REVIEW"
}


def compute_file_hash(filepath_or_bytes) -> str:
    """Compute SHA-256 fingerprint for dataset versioning."""
    hasher = hashlib.sha256()
    if isinstance(filepath_or_bytes, str):
        with open(filepath_or_bytes, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
    elif hasattr(filepath_or_bytes, "read"):
        pos = filepath_or_bytes.tell() if hasattr(filepath_or_bytes, "tell") else 0
        content = filepath_or_bytes.read()
        if hasattr(filepath_or_bytes, "seek"):
            filepath_or_bytes.seek(pos)
        hasher.update(content if isinstance(content, bytes) else content.encode("utf-8"))
    else:
        hasher.update(filepath_or_bytes)
    return hasher.hexdigest()[:16]


def validate_and_load_dataset(filepath_or_buffer) -> Tuple[Optional[pd.DataFrame], List[str], str]:
    """
    Load budget CSV and perform strict financial validation.

    Returns:
        (df, error_list, file_fingerprint)
    """
    errors = []
    file_hash = compute_file_hash(filepath_or_buffer)

    try:
        # Load all columns as object/string first to preserve exact representations (blanks vs zeroes)
        df = pd.read_csv(filepath_or_buffer, dtype=str, keep_default_na=False)
    except Exception as e:
        return None, [f"Failed to parse CSV file: {str(e)}"], file_hash

    # 1. Validate mandatory columns presence
    missing_cols = [c for c in MANDATORY_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing mandatory columns: {', '.join(missing_cols)}")
        return None, errors, file_hash

    # 2. Check for missing columns against the full 85-column expected schema
    schema_diff = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if schema_diff:
        errors.append(f"Notice: CSV differs from canonical schema. Missing columns: {', '.join(schema_diff[:5])}...")

    # 3. Budget ID Uniqueness and Non-emptiness
    budget_ids = df["Budget ID"].str.strip()
    empty_ids = df[budget_ids == ""]
    if not empty_ids.empty:
        errors.append(f"Found {len(empty_ids)} rows with empty Budget ID.")

    duplicate_ids = budget_ids[budget_ids.duplicated()].unique()
    if len(duplicate_ids) > 0:
        errors.append(f"Found {len(duplicate_ids)} duplicate Budget IDs: {', '.join(duplicate_ids[:5])}")

    # 4. Calculation Rules validation
    invalid_rules = df[~df["Calculation Rule ID"].isin(ALLOWLISTED_RULES)]
    if not invalid_rules.empty:
        bad_rules = invalid_rules["Calculation Rule ID"].unique()
        errors.append(f"Unrecognized calculation rules found in {len(invalid_rules)} rows: {bad_rules}")

    # 5. Clean whitespace on key string fields
    clean_cols = [
        "Budget ID", "Budget Owner ID", "Budget Owner", "Country", "Location ID",
        "Location", "Legal Entity Code", "Legal Entity", "Currency",
        "Calculation Rule ID", "Subscription Flag", "Subscription Group ID"
    ]
    for c in clean_cols:
        if c in df.columns:
            df[c] = df[c].str.strip()

    return df, errors, file_hash


def get_budget_owners_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize budget owners, line counts, and locations."""
    summary = df.groupby(
        ["Budget Owner ID", "Budget Owner", "Budget Owner Role", "Department"]
    ).agg(
        Total_Lines=("Budget ID", "count"),
        Currencies=("Currency", lambda x: ", ".join(sorted(x.unique()))),
        Locations=("Location", lambda x: ", ".join(sorted(x.unique()))),
    ).reset_index()
    return summary


def get_locations_for_owner(df: pd.DataFrame, owner_id: Optional[str] = None) -> pd.DataFrame:
    """Extract location metadata, filtering by owner if provided."""
    sub_df = df if (owner_id is None or owner_id == "ALL") else df[df["Budget Owner ID"] == owner_id]
    cols = ["Country Code", "Country", "Location ID", "Location", "Location Type", "Site Status", "Site Closure Date", "Headquarters Flag"]
    existing_cols = [c for c in cols if c in sub_df.columns]
    locs = sub_df.groupby(existing_cols).agg(
        Line_Count=("Budget ID", "count"),
        Currencies=("Currency", lambda x: ", ".join(sorted(x.unique())))
    ).reset_index()
    return locs
