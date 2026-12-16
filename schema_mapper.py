"""
Guided Budget Builder - Flexible Schema Recognition & Column Mapping
=====================================================================
Enables operational teams to upload CSV or Excel (.xlsx) files with renamed
columns, ERP exports (SAP/Oracle/Workday), or European semicolon-delimited CSVs.

How reliability + flexibility are achieved together:
1. 3-Tier Automatic Column Matching:
   - Tier 1: Exact normalized match (case/punctuation/underscore insensitive)
   - Tier 2: Curated financial & ERP synonym dictionary
   - Tier 3: Fuzzy string similarity + data-type compatibility checks
     (e.g. ISO currency codes, numeric amounts, YYYY-MM-DD dates)
2. Human-in-the-Loop Confirmation Questionnaire:
   - Never silently guesses critical financial fields without user confirmation.
   - Presents each matched-but-renamed column with sample values from the file:
     "Can you confirm that 'Budget Manager' in your file maps to 'Budget Owner'?"
3. Safe Inference & Defaults for Optional/Metadata Columns:
   - Missing IDs (Budget ID, Owner ID, Location ID) can be deterministically derived.
   - Missing Calculation Rule ID is safely inferred from Rate Basis / Spend Type
     and flagged for review.
   - Missing Legal Entity cannot be guessed from city; requires explicit value or flag.
"""

import io
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd

from data_loader import EXPECTED_COLUMNS, compute_file_hash

# Crucial core fields presented clearly in the confirmation questionnaire
CRUCIAL_TARGET_FIELDS: List[Dict[str, Any]] = [
    {"target": "Budget ID", "required": False, "can_derive": True, "dtype": "id",
     "help": "Unique row identifier (if missing, sequential IDs IMP-00001... can be generated)."},
    {"target": "Budget Owner", "required": True, "can_derive": False, "dtype": "text",
     "help": "Person responsible for reviewing and confirming the budget line."},
    {"target": "Location", "required": True, "can_derive": False, "dtype": "text",
     "help": "Office, data center, or work site name."},
    {"target": "Legal Entity Code", "required": False, "can_derive": True, "dtype": "code",
     "help": "Contracting legal entity code (derived from Legal Entity if absent, or flagged)."},
    {"target": "Legal Entity", "required": False, "can_derive": False, "dtype": "text",
     "help": "Contracting company / legal entity name."},
    {"target": "Cost Category", "required": False, "can_derive": False, "dtype": "text",
     "help": "Accounting cost category (e.g., Software licences, External contractors)."},
    {"target": "Supplier", "required": False, "can_derive": False, "dtype": "text",
     "help": "Vendor or service provider name."},
    {"target": "Description", "required": True, "can_derive": False, "dtype": "text",
     "help": "Plain-English description of the purchase or contract."},
    {"target": "Currency", "required": True, "can_derive": False, "dtype": "currency",
     "help": "3-letter ISO currency code (e.g., EUR, USD, GBP)."},
    {"target": "Quantity", "required": False, "can_derive": True, "dtype": "numeric",
     "help": "Units, licences, or headcount (defaults to 1 if omitted when total is given)."},
    {"target": "Unit Rate", "required": False, "can_derive": True, "dtype": "numeric",
     "help": "Price per unit, month, year, or working day."},
    {"target": "Rate Basis", "required": False, "can_derive": True, "dtype": "text",
     "help": "How the rate is billed (Per unit per month, Per person per day, Per purchase)."},
    {"target": "Budget Amount 2026", "required": False, "can_derive": True, "dtype": "numeric",
     "help": "Current/prior year budget baseline in row currency."},
    {"target": "Forecast Amount 2026", "required": False, "can_derive": False, "dtype": "numeric",
     "help": "Current year full-year projected spend."},
    {"target": "Actual YTD Sep 2026", "required": False, "can_derive": False, "dtype": "numeric",
     "help": "Year-to-date actual spend."},
    {"target": "OPEX CAPEX", "required": False, "can_derive": True, "dtype": "text",
     "help": "Accounting nature: OPEX or CAPEX (defaults to OPEX if omitted)."},
    {"target": "Contract End Date", "required": False, "can_derive": False, "dtype": "date",
     "help": "Contract expiration date (YYYY-MM-DD)."},
    {"target": "Auto Renewal", "required": False, "can_derive": False, "dtype": "text",
     "help": "Whether contract auto-renews (Yes/No)."},
    {"target": "Notice Period Days", "required": False, "can_derive": False, "dtype": "numeric",
     "help": "Days notice required before cancelling."},
    {"target": "Subscription Flag", "required": False, "can_derive": True, "dtype": "text",
     "help": "Yes/No indicator for company-wide enterprise subscriptions."},
    {"target": "Subscription Group ID", "required": False, "can_derive": False, "dtype": "id",
     "help": "Shared ID grouping multi-site company subscriptions."},
    {"target": "Calculation Rule ID", "required": False, "can_derive": True, "dtype": "text",
     "help": "Calculation rule (SUB_QTY_MONTH, SERVICE_TERM, CONTRACTOR_DAYS, ONE_OFF_REVIEW)."},
]

# Synonym dictionary (normalized lower-case strings -> canonical target column)
SYNONYMS: Dict[str, List[str]] = {
    "Budget ID": ["budget id", "line id", "item id", "row id", "record id", "budget line id", "line number", "ref id", "id"],
    "Budget Owner": ["budget owner", "budget manager", "owner", "manager", "cost owner", "owner name", "responsible manager", "dept manager", "department lead"],
    "Budget Owner ID": ["budget owner id", "owner id", "manager id", "employee id"],
    "Budget Owner Role": ["budget owner role", "owner role", "manager role", "title", "role"],
    "Department": ["department", "dept", "division", "function"],
    "IT Tower": ["it tower", "tower", "domain", "practice"],
    "Location": ["location", "site", "office", "site name", "office name", "branch", "facility", "worksite", "city"],
    "Location ID": ["location id", "site id", "site code", "office code", "loc id", "loc code"],
    "Country": ["country", "country name", "nation"],
    "Country Code": ["country code", "iso country"],
    "Location Type": ["location type", "site type", "office type"],
    "Site Status": ["site status", "location status", "facility status"],
    "Site Closure Date": ["site closure date", "closure date", "closing date"],
    "Headquarters Flag": ["headquarters flag", "hq flag", "is hq", "headquarters"],
    "Legal Entity Code": ["legal entity code", "entity code", "company code", "le code", "subsidiary code", "co code"],
    "Legal Entity": ["legal entity", "entity", "entity name", "company", "company name", "subsidiary"],
    "Cost Category": ["cost category", "category", "expense category", "spend category", "account category", "gl category", "cost type"],
    "Cost Category Code": ["cost category code", "category code", "gl code", "account code"],
    "Cost Subcategory": ["cost subcategory", "subcategory", "sub category"],
    "Supplier": ["supplier", "vendor", "vendor name", "supplier name", "provider", "merchant", "counterparty"],
    "Supplier ID": ["supplier id", "vendor id", "vendor code"],
    "Description": ["description", "item description", "line description", "details", "narrative", "service description", "line item", "purchase description", "item"],
    "OPEX CAPEX": ["opex capex", "opex/capex", "capex/opex", "spend nature", "accounting type", "capex flag"],
    "Spend Type": ["spend type", "recurrence", "recurring or one-off", "frequency"],
    "Service Scope": ["service scope", "scope", "allocation scope"],
    "Currency": ["currency", "curr", "ccy", "currency code", "iso currency"],
    "Quantity": ["quantity", "qty", "units", "licences", "licenses", "seats", "headcount", "count", "volume"],
    "Unit Rate": ["unit rate", "rate", "unit price", "price", "unit cost", "daily rate", "monthly rate", "cost per unit"],
    "Rate Basis": ["rate basis", "price basis", "billing basis", "rate type", "unit basis", "billing period"],
    "Budget Amount 2026": ["budget amount 2026", "budget 2026", "2026 budget", "budget amount", "prior budget", "current budget", "annual budget", "planned amount", "total amount", "amount"],
    "Forecast Amount 2026": ["forecast amount 2026", "forecast 2026", "2026 forecast", "forecast", "projected spend", "le 2026"],
    "Actual YTD Sep 2026": ["actual ytd sep 2026", "actual ytd", "ytd actuals", "actuals", "ytd spend", "spent ytd"],
    "Contract End Date": ["contract end date", "end date", "expiry date", "expiration date", "contract expiry"],
    "Contract Status": ["contract status", "status"],
    "Auto Renewal": ["auto renewal", "auto-renewal", "auto renew", "evergreen"],
    "Notice Period Days": ["notice period days", "notice days", "notice period", "cancellation days"],
    "Months Budgeted 2026": ["months budgeted 2026", "months budgeted", "months", "covered months"],
    "Billable Days 2026": ["billable days 2026", "billable days", "working days"],
    "Subscription Flag": ["subscription flag", "is subscription", "subscription"],
    "Product Name": ["product name", "product", "software name", "sku name"],
    "Product ID": ["product id", "sku", "product code"],
    "Subscription Group ID": ["subscription group id", "sub group id", "group id", "subscription group"],
    "Subscription Decision Owner": ["subscription decision owner", "group owner", "licence owner"],
    "Price Period": ["price period", "billing cycle"],
    "Planning Unit Rate 2027": ["planning unit rate 2027", "2027 rate", "planning rate", "next year rate"],
    "Calculation Rule ID": ["calculation rule id", "rule id", "calc rule", "calculation rule"],
}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def read_uploaded_tabular_file(uploaded_file) -> Tuple[Optional[pd.DataFrame], List[str], str]:
    """
    Read an uploaded CSV (auto-detecting separator & encoding) or Excel (.xlsx/.xls) file.
    Returns (df, errors, file_hash).
    """
    errors: List[str] = []
    raw_bytes = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
    file_hash = compute_file_hash(raw_bytes)
    filename = getattr(uploaded_file, "name", "uploaded.csv").lower()

    if filename.endswith(".xlsx") or filename.endswith(".xls"):
        try:
            df = pd.read_excel(io.BytesIO(raw_bytes), dtype=str, keep_default_na=False)
            df.columns = [str(c).strip() for c in df.columns]
            return df, errors, file_hash
        except Exception as e:
            return None, [f"Failed to read Excel file: {str(e)}"], file_hash

    # CSV parsing with encoding & separator fallback (comma, semicolon, tab)
    decoded_text = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded_text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue

    if decoded_text is None:
        return None, ["Could not decode CSV text encoding (tried UTF-8, CP1252, Latin-1)."], file_hash

    for sep in (None, ",", ";", "\t"):
        try:
            kwargs = {"dtype": str, "keep_default_na": False}
            if sep is None:
                df = pd.read_csv(io.StringIO(decoded_text), sep=None, engine="python", **kwargs)
            else:
                df = pd.read_csv(io.StringIO(decoded_text), sep=sep, **kwargs)
            if len(df.columns) > 1:
                df.columns = [str(c).strip() for c in df.columns]
                return df, errors, file_hash
        except Exception:
            continue

    return None, ["Could not parse CSV columns cleanly. Check delimiter formatting."], file_hash


def is_canonical_schema(df: pd.DataFrame) -> bool:
    """True if the DataFrame already contains the exact canonical 85 columns."""
    return all(c in df.columns for c in EXPECTED_COLUMNS)


def _column_profile(series: pd.Series) -> Dict[str, Any]:
    """Inspect sample values to verify data-type compatibility."""
    non_empty = [str(v).strip() for v in series.head(50) if str(v).strip() != ""]
    samples = non_empty[:3]
    if not non_empty:
        return {"dtype": "empty", "samples": []}

    # Currency check: 3 uppercase alpha letters
    curr_hits = sum(1 for v in non_empty if re.fullmatch(r"[A-Z]{3}", v))
    if curr_hits / len(non_empty) >= 0.7:
        return {"dtype": "currency", "samples": samples}

    # Date check
    date_hits = sum(1 for v in non_empty if re.match(r"^\d{4}-\d{2}-\d{2}", v) or re.match(r"^\d{1,2}/\d{1,2}/\d{2,4}", v))
    if date_hits / len(non_empty) >= 0.6:
        return {"dtype": "date", "samples": samples}

    # Numeric check
    num_hits = 0
    for v in non_empty:
        try:
            float(v.replace(",", "").replace(" ", ""))
            num_hits += 1
        except ValueError:
            pass
    if num_hits / len(non_empty) >= 0.75:
        return {"dtype": "numeric", "samples": samples}

    return {"dtype": "text", "samples": samples}


def suggest_column_mapping(df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
    """
    Analyze uploaded columns and propose mappings to canonical Guided Budget Builder columns.
    Returns a dict keyed by canonical target column:
    {
      "Budget Owner": {
         "source_col": "Budget Manager" or None,
         "confidence": 0.92,
         "match_type": "Synonym" | "Exact" | "Fuzzy" | "Unmatched",
         "needs_confirmation": True/False,
         "samples": ["Emma Laurent", ...]
      }, ...
    }
    """
    source_cols = list(df.columns)
    norm_to_source = {_norm(c): c for c in source_cols}
    profiles = {c: _column_profile(df[c]) for c in source_cols}

    all_targets = [f["target"] for f in CRUCIAL_TARGET_FIELDS] + [
        c for c in EXPECTED_COLUMNS if c not in {f["target"] for f in CRUCIAL_TARGET_FIELDS}
    ]
    target_dtype_map = {f["target"]: f["dtype"] for f in CRUCIAL_TARGET_FIELDS}

    used_sources = set()
    suggestions: Dict[str, Dict[str, Any]] = {}

    # Pass 1: Exact normalized match
    for target in all_targets:
        t_norm = _norm(target)
        if t_norm in norm_to_source and norm_to_source[t_norm] not in used_sources:
            src = norm_to_source[t_norm]
            used_sources.add(src)
            exact_literal = (src == target)
            suggestions[target] = {
                "source_col": src,
                "confidence": 1.0,
                "match_type": "Exact" if exact_literal else "Normalized Exact",
                "needs_confirmation": not exact_literal,
                "samples": profiles[src]["samples"],
            }

    # Pass 2: Synonym match
    for target in all_targets:
        if target in suggestions:
            continue
        syns = SYNONYMS.get(target, [])
        matched_src = None
        for syn in syns:
            syn_norm = _norm(syn)
            if syn_norm in norm_to_source and norm_to_source[syn_norm] not in used_sources:
                matched_src = norm_to_source[syn_norm]
                break
        if matched_src:
            used_sources.add(matched_src)
            suggestions[target] = {
                "source_col": matched_src,
                "confidence": 0.90,
                "match_type": "Synonym",
                "needs_confirmation": True,
                "samples": profiles[matched_src]["samples"],
            }

    # Pass 3: Fuzzy similarity + data-type check for remaining crucial fields
    for target in all_targets:
        if target in suggestions:
            continue
        t_norm = _norm(target)
        expected_dt = target_dtype_map.get(target, "text")
        best_score = 0.0
        best_src = None

        for src in source_cols:
            if src in used_sources:
                continue
            s_norm = _norm(src)
            sim = SequenceMatcher(None, t_norm, s_norm).ratio()

            # Check synonym similarity as well
            for syn in SYNONYMS.get(target, []):
                sim = max(sim, SequenceMatcher(None, _norm(syn), s_norm).ratio() * 0.95)

            # Data-type compatibility bonus / penalty
            prof_dt = profiles[src]["dtype"]
            if expected_dt == "currency" and prof_dt == "currency":
                sim += 0.20
            elif expected_dt == "numeric" and prof_dt not in ("numeric", "empty"):
                sim -= 0.35
            elif expected_dt == "date" and prof_dt == "date":
                sim += 0.15

            if sim > best_score:
                best_score = sim
                best_src = src

        if best_src and best_score >= 0.58:
            used_sources.add(best_src)
            suggestions[target] = {
                "source_col": best_src,
                "confidence": round(min(best_score, 0.89), 2),
                "match_type": "Fuzzy + Data Type",
                "needs_confirmation": True,
                "samples": profiles[best_src]["samples"],
            }
        else:
            suggestions[target] = {
                "source_col": None,
                "confidence": 0.0,
                "match_type": "Unmatched",
                "needs_confirmation": False,
                "samples": [],
            }

    return suggestions


def _infer_calculation_rule(row: pd.Series) -> Tuple[str, str]:
    """Safely infer allowlisted calculation rule from row attributes when absent."""
    is_sub = str(row.get("Subscription Flag", "")).strip().lower() in ("yes", "true", "1")
    basis = str(row.get("Rate Basis", "")).lower()
    spend = str(row.get("Spend Type", "")).lower()
    cat = str(row.get("Cost Category", "")).lower()

    if is_sub:
        if "year" in basis or "annual" in basis:
            return "SUB_QTY_YEAR", "Inferred: Company annual subscription"
        return "SUB_QTY_MONTH", "Inferred: Company monthly subscription"
    if "day" in basis or "contractor" in cat:
        return "CONTRACTOR_DAYS", "Inferred: Confirmed people x daily rate x billable days"
    if "one-off" in spend or "purchase" in basis or "hardware" in cat or "project" in cat or "training" in cat:
        return "ONE_OFF_REVIEW", "Inferred: Confirmed purchase quantity x unit rate; do not annualise"
    return "SERVICE_TERM", "Inferred: Confirmed quantity x unit rate x covered period"


def apply_column_mapping(
    raw_df: pd.DataFrame,
    confirmed_mapping: Dict[str, Optional[str]],
    default_currency: Optional[str] = None,
) -> pd.DataFrame:
    """
    Transform any uploaded DataFrame using the user-confirmed column mapping into
    the canonical 85-column schema expected by Guided Budget Builder.
    Preserves blanks vs zeroes and derives safe deterministic metadata where needed.
    """
    out = pd.DataFrame(index=raw_df.index)

    for col in EXPECTED_COLUMNS:
        src = confirmed_mapping.get(col)
        if src and src in raw_df.columns:
            out[col] = raw_df[src].astype(str).str.strip()
        else:
            out[col] = ""

    # Derive essential structural defaults if missing
    if (out["Budget ID"] == "").all():
        out["Budget ID"] = [f"IMP-26-{i+1:05d}" for i in range(len(out))]
    else:
        # Fill any partial blanks without regenerating existing IDs
        mask_empty = out["Budget ID"] == ""
        if mask_empty.any():
            out.loc[mask_empty, "Budget ID"] = [f"IMP-26-{i+1:05d}" for i in out[mask_empty].index]

    out["Budget Year"] = out["Budget Year"].replace("", "2026")
    out["Planning Year"] = out["Planning Year"].replace("", "2027")
    out["Data As Of"] = out["Data As Of"].replace("", "2026-09-30")
    out["Department"] = out["Department"].replace("", "IT")
    out["IT Tower"] = out["IT Tower"].replace("", "General IT")
    out["OPEX CAPEX"] = out["OPEX CAPEX"].replace("", "OPEX").str.upper()

    # Deterministic Budget Owner ID if omitted
    if (out["Budget Owner ID"] == "").all() and not (out["Budget Owner"] == "").all():
        unique_owners = sorted(out["Budget Owner"].unique())
        owner_code_map = {name: f"BO{idx+1:03d}" for idx, name in enumerate(unique_owners)}
        out["Budget Owner ID"] = out["Budget Owner"].map(owner_code_map)
    out["Budget Owner Role"] = out["Budget Owner Role"].replace("", "Budget Owner")

    # Deterministic Location ID if omitted
    if (out["Location ID"] == "").all() and not (out["Location"] == "").all():
        unique_locs = sorted(out["Location"].unique())
        loc_code_map = {
            name: f"LOC-{re.sub(r'[^A-Z0-9]', '', name.upper())[:6]}-{idx+1:02d}"
            for idx, name in enumerate(unique_locs)
        }
        out["Location ID"] = out["Location"].map(loc_code_map)
    out["Location Type"] = out["Location Type"].replace("", "Office")
    out["Site Status"] = out["Site Status"].replace("", "Active")
    out["Headquarters Flag"] = out["Headquarters Flag"].replace("", "No")

    # Legal Entity handling (never silently infer from city!)
    if (out["Legal Entity Code"] == "").all():
        if not (out["Legal Entity"] == "").all():
            unique_ents = sorted(out["Legal Entity"].unique())
            ent_code_map = {name: f"LE{idx+1:02d}" for idx, name in enumerate(unique_ents)}
            out["Legal Entity Code"] = out["Legal Entity"].map(ent_code_map)
        else:
            out["Legal Entity Code"] = "UNASSIGNED"
            out["Legal Entity"] = "Unassigned Legal Entity (Confirm in Step 2)"
    elif (out["Legal Entity"] == "").all():
        out["Legal Entity"] = out["Legal Entity Code"]

    out["Cost Category"] = out["Cost Category"].replace("", "Uncategorized (Verify)")
    out["Supplier"] = out["Supplier"].replace("", "Unspecified Supplier")

    if default_currency:
        out["Currency"] = out["Currency"].replace("", default_currency)

    # Numeric cleanups preserving blanks vs zeroes
    out["Quantity"] = out["Quantity"].replace("", "1")
    out["Rate Basis"] = out["Rate Basis"].replace("", "Per purchase")
    out["Subscription Flag"] = out["Subscription Flag"].replace("", "No")
    out["Service Scope"] = out["Service Scope"].replace("", "Local")
    out["Auto Renewal"] = out["Auto Renewal"].replace("", "No")
    out["Contract Status"] = out["Contract Status"].replace("", "Active")

    # Derive Unit Rate from Budget Amount / Quantity if Unit Rate omitted
    for idx, row in out.iterrows():
        if row["Unit Rate"] == "" and row["Budget Amount 2026"] != "":
            try:
                amt = float(row["Budget Amount 2026"].replace(",", ""))
                qty = float(row["Quantity"].replace(",", "")) or 1.0
                out.at[idx, "Unit Rate"] = f"{amt / qty:.2f}"
            except Exception:
                pass

    # Infer Calculation Rule ID safely if omitted
    if (out["Calculation Rule ID"] == "").any():
        for idx, row in out.iterrows():
            if not row["Calculation Rule ID"]:
                rid, rtxt = _infer_calculation_rule(row)
                out.at[idx, "Calculation Rule ID"] = rid
                out.at[idx, "Calculation Rule"] = rtxt

    return out
