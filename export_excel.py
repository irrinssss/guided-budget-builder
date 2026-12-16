"""
Guided Budget Builder - Excel Handoff Generator
================================================
Generates the final 4-tab workbook for Finance handoff:
1. Reviewed Budget: Complete dataset with original 85 columns preserved,
   confirmed planning inputs, proposed row amounts, and new purchase lines.
   Preserves blanks vs zero. Never double-counts subscription group totals.
2. Subscription Decisions: Exactly one row per company/product group with
   confirmed quantity, price, period, currency, calculated total, and decision owner.
3. Change Log: Chronological audit trail of all confirmed decisions and modifications.
4. Open Questions: Specific missing inputs, unresolved commitments, and items
   flagged for Finance review.

Financial Safeguards:
- No cross-currency grand totals.
- Proper Excel data formatting and autofilters.
- Subscriptions appear only as allocated row amounts in Sheet 1, and as group totals in Sheet 2.
"""

import io
import datetime
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from typing import Dict, List, Optional, Any, Tuple
from decimal import Decimal

import db_store
import calc_engine
import budget_intelligence


def generate_budget_workbook(
    source_df: pd.DataFrame,
    dataset_hash: str,
    db_path: str = db_store.DB_FILE
) -> openpyxl.Workbook:
    """Generate the complete 4-sheet Excel workbook."""

    # 1. Fetch current persisted state
    loc_decisions = db_store.get_location_decisions(dataset_hash, db_path)
    loc_transfers = db_store.get_location_transfers(dataset_hash, db_path)
    entity_decisions = db_store.get_legal_entity_decisions(dataset_hash, db_path)
    sub_data = db_store.get_subscription_decisions(dataset_hash, db_path)
    row_decisions = db_store.get_row_decisions(dataset_hash, db_path)
    new_needs = db_store.get_new_needs(dataset_hash, db_path=db_path)
    audit_trail = db_store.get_audit_trail(dataset_hash, db_path)

    sub_groups = sub_data.get("groups", {})
    sub_allocs = sub_data.get("allocations", {})

    # Create openpyxl Workbook
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # -------------------------------------------------------------
    # TAB 1: Reviewed Budget
    # -------------------------------------------------------------
    ws1 = wb.create_sheet(title="Reviewed Budget")

    # Prepare DataFrame copy to preserve original 85 columns
    df_reviewed = source_df.copy()

    # Update reviewed fields based on confirmed decisions
    for idx, row in df_reviewed.iterrows():
        bid = str(row["Budget ID"]).strip()
        loc_id = str(row.get("Location ID", "")).strip()

        # Check entity override
        if bid in entity_decisions:
            df_reviewed.at[idx, "Planned Legal Entity Code"] = entity_decisions[bid]["confirmed_entity_code"]

        # Check subscription allocation
        if bid in sub_allocs:
            alloc_amt = sub_allocs[bid]["allocated_amount"]
            gid = str(row.get("Subscription Group ID", "")).strip()
            if gid in sub_groups:
                g_dec = sub_groups[gid]
                df_reviewed.at[idx, "Renewal Decision 2027"] = g_dec["decision"]
                df_reviewed.at[idx, "Company Quantity 2027"] = str(g_dec.get("confirmed_quantity", ""))
                if g_dec["decision"] == "Not sure":
                    df_reviewed.at[idx, "Owner Amount 2027"] = ""
                    df_reviewed.at[idx, "Review Status"] = "Flagged for review"
                elif g_dec["decision"] == "No":
                    df_reviewed.at[idx, "Owner Amount 2027"] = "0.00"
                    df_reviewed.at[idx, "Review Status"] = "Confirmed"
                else:
                    df_reviewed.at[idx, "Owner Amount 2027"] = f"{alloc_amt:.2f}"
                    df_reviewed.at[idx, "Review Status"] = "Confirmed" if g_dec.get("is_valid", 1) == 1 else "Flagged for review"

        # Check row decision
        if bid in row_decisions:
            rdec = row_decisions[bid]
            df_reviewed.at[idx, "Owner Decision 2027"] = rdec["decision"]
            df_reviewed.at[idx, "Renewal Decision 2027"] = rdec["decision"]
            if rdec["decision"] == "Not sure":
                df_reviewed.at[idx, "Owner Amount 2027"] = ""
            elif rdec["decision"] == "End":
                df_reviewed.at[idx, "Owner Amount 2027"] = "0.00"
            elif rdec.get("confirmed_amount") is not None:
                df_reviewed.at[idx, "Owner Amount 2027"] = f"{rdec['confirmed_amount']:.2f}"
            df_reviewed.at[idx, "Review Status"] = rdec.get("review_status", "Confirmed")
            if rdec.get("owner_comment"):
                df_reviewed.at[idx, "Owner Comment"] = rdec["owner_comment"]

        # Check location closure & transfer status
        if bid in loc_transfers:
            tr = loc_transfers[bid]
            existing_note = df_reviewed.at[idx, "Review Note"]
            if tr["action"] == "TRANSFER":
                t_note = f"Transferred from {tr['source_location_id']} to {tr.get('target_location_name', '')} ({tr.get('target_location_id', '')})."
            elif tr["action"] == "CANCEL":
                t_note = f"Canceled due to closure of {tr['source_location_id']}."
            else:
                t_note = f"Commitment flagged from closed site {tr['source_location_id']}."
            df_reviewed.at[idx, "Review Note"] = f"{existing_note} | {t_note}" if existing_note else t_note
        elif loc_id in loc_decisions:
            ldec = loc_decisions[loc_id]
            if ldec["decision"] in ("Close during the year", "Already closed"):
                rev_stat = df_reviewed.at[idx, "Review Status"]
                if rev_stat != "Confirmed":
                    df_reviewed.at[idx, "Review Status"] = "Flagged for review"
                    existing_note = df_reviewed.at[idx, "Review Note"]
                    closure_note = f"Site closure ({ldec['decision']}). Verify cancellation terms and commitments."
                    df_reviewed.at[idx, "Review Note"] = f"{existing_note} | {closure_note}" if existing_note else closure_note

    # Append new purchase lines
    for item in new_needs:
        new_row = {col: "" for col in df_reviewed.columns}
        new_row["Budget ID"] = item["new_budget_id"]
        new_row["Budget Year"] = "2026"
        new_row["Planning Year"] = "2027"
        new_row["Budget Owner ID"] = item["owner_id"]
        new_row["Location ID"] = item["location_id"]
        new_row["Legal Entity Code"] = item["legal_entity_code"]
        new_row["Supplier"] = item["supplier"]
        new_row["Description"] = item["description"]
        new_row["Cost Category"] = item["cost_category"]
        new_row["Cost Subcategory"] = item.get("cost_subcategory", "")
        new_row["OPEX CAPEX"] = item.get("opex_capex", "OPEX")
        new_row["Currency"] = item["currency"]
        new_row["Quantity"] = str(item["quantity"])
        new_row["Unit Rate"] = str(item["unit_rate"])
        new_row["Rate Basis"] = item["rate_basis"]
        new_row["Owner Amount 2027"] = f"{item['amount']:.2f}"
        new_row["Owner Decision 2027"] = "New requirement"
        new_row["Review Status"] = "Confirmed"
        new_row["Calculation Rule ID"] = "ONE_OFF_REVIEW"
        new_row["Calculation Rule"] = "New planned purchase"
        df_reviewed = pd.concat([df_reviewed, pd.DataFrame([new_row])], ignore_index=True)

    # Write headers and data to Sheet 1
    write_dataframe_to_worksheet(ws1, df_reviewed, freeze_panes="C2")

    # -------------------------------------------------------------
    # TAB 2: Subscription Decisions
    # -------------------------------------------------------------
    ws2 = wb.create_sheet(title="Subscription Decisions")

    # Build unique group rows
    sub_rows = []
    # Find all unique subscription groups in the source data
    unique_groups = source_df[source_df["Subscription Flag"] == "Yes"].drop_duplicates(subset=["Subscription Group ID"])

    for _, grp in unique_groups.iterrows():
        gid = str(grp["Subscription Group ID"]).strip()
        g_dec = sub_groups.get(gid)

        # Count linked rows in source data
        linked_count = len(source_df[source_df["Subscription Group ID"] == gid])

        if g_dec:
            confirmed_qty = g_dec["confirmed_quantity"]
            unit_rate = g_dec["planning_unit_rate"]
            calc_total = g_dec["calculated_total"]
            decision = g_dec["decision"]
            is_valid = "Valid" if g_dec.get("is_valid", 1) == 1 else f"INVALIDATED ({g_dec.get('invalidation_reason', '')})"
            owner = g_dec["decision_owner_id"]
        else:
            # Source default values for unreviewed groups
            confirmed_qty = ""
            try:
                unit_rate = float(grp.get("Planning Unit Rate 2027", 0))
            except Exception:
                unit_rate = 0.0
            calc_total = ""
            decision = "Not reviewed"
            is_valid = "Pending Review"
            owner = grp.get("Subscription Decision Owner", "")

        sub_rows.append({
            "Subscription Group ID": gid,
            "Product Name": grp.get("Product Name", ""),
            "Legal Entity Code": grp.get("Legal Entity Code", ""),
            "Legal Entity": grp.get("Legal Entity", ""),
            "Decision Owner": owner,
            "Confirmed Decision 2027": decision,
            "Metric": grp.get("Subscription Metric", "User licences"),
            "Confirmed Group Quantity 2027": confirmed_qty,
            "Planning Unit Rate 2027": unit_rate,
            "Price Period": grp.get("Price Period", "Month"),
            "Planning Months 2027": grp.get("Planning Months 2027", 12),
            "Currency": grp.get("Currency", "EUR"),
            "Calculated Total 2027": calc_total,
            "Linked Locations Count": linked_count,
            "Group Status": is_valid,
        })

    df_sub = pd.DataFrame(sub_rows)
    write_dataframe_to_worksheet(ws2, df_sub, freeze_panes="B2")

    # -------------------------------------------------------------
    # TAB 3: Change Log
    # -------------------------------------------------------------
    ws3 = wb.create_sheet(title="Change Log")
    if audit_trail:
        df_audit = pd.DataFrame(audit_trail)
        df_audit = df_audit[["id", "timestamp", "owner_id", "scope", "affected_ids", "field_name", "old_value", "new_value", "reason"]]
        df_audit.columns = ["Log ID", "Timestamp (UTC)", "Budget Owner", "Scope", "Affected Budget IDs", "Field Changed", "Old Value", "New Value", "Reason / Notes"]
    else:
        df_audit = pd.DataFrame(columns=["Log ID", "Timestamp (UTC)", "Budget Owner", "Scope", "Affected Budget IDs", "Field Changed", "Old Value", "New Value", "Reason / Notes"])
    write_dataframe_to_worksheet(ws3, df_audit, freeze_panes="C2")

    # -------------------------------------------------------------
    # TAB 4: Open Questions
    # -------------------------------------------------------------
    ws4 = wb.create_sheet(title="Open Questions")
    open_questions = []

    # Check 1: Locations with 'Not sure' or closure commitments
    for loc_id, ldec in loc_decisions.items():
        if ldec["decision"] == "Not sure":
            open_questions.append({
                "Category": "Location Uncertainty",
                "Identifier": loc_id,
                "Budget Owner": "All Local Owners",
                "Description": f"Location {loc_id} marked as 'Not sure' whether it will operate in 2027.",
                "Action Required": "Confirm site operational plan and closure date with Corporate Real Estate.",
                "Severity": "High"
            })
        elif ldec["decision"] in ("Close during the year", "Already closed"):
            open_questions.append({
                "Category": "Site Closure Commitments",
                "Identifier": loc_id,
                "Budget Owner": "Local IT Managers",
                "Description": f"Site {loc_id} closing ({ldec.get('confirmed_closure_date', 'Date unconfirmed')}).",
                "Action Required": "Review vendor cancellation notice terms, penalty clauses, and transfer of shared infrastructure.",
                "Severity": "Medium"
            })

    # Check 2: Invalidated or Unconfirmed Subscription Groups
    for gid, gdec in sub_groups.items():
        if gdec.get("is_valid", 1) == 0:
            open_questions.append({
                "Category": "Invalidated Subscription",
                "Identifier": gid,
                "Budget Owner": gdec["decision_owner_id"],
                "Description": f"Subscription group {gid} invalidated: {gdec.get('invalidation_reason', '')}",
                "Action Required": "Re-confirm total company licence quantities and weights following entity/location changes.",
                "Severity": "High"
            })
        elif gdec["decision"] == "Not sure":
            open_questions.append({
                "Category": "Subscription Requirement Unconfirmed",
                "Identifier": gid,
                "Budget Owner": gdec["decision_owner_id"],
                "Description": f"Subscription group {gid} marked as 'Not sure' if required next year.",
                "Action Required": "Confirm with software asset management whether licenses should be renewed.",
                "Severity": "Medium"
            })

    # Check 3: Row-level unconfirmed items or 'Not sure' decisions
    for bid, rdec in row_decisions.items():
        if rdec["decision"] == "Not sure" or rdec["review_status"] == "Flagged for review":
            open_questions.append({
                "Category": "Line Review Pending",
                "Identifier": bid,
                "Budget Owner": rdec["owner_id"],
                "Description": f"Line {bid} flagged: {rdec.get('owner_comment', 'Decision unconfirmed')}",
                "Action Required": "Confirm contractor replacement or service continuation terms with budget owner.",
                "Severity": "Medium"
            })

    # Check 4: Critical / High Risk Radar items (Auto-renewal traps, stranded shared services)
    risk_df = budget_intelligence.analyze_contract_risk_radar(source_df)
    seen_ids = {q["Identifier"] for q in open_questions}
    if not risk_df.empty:
        high_risks = risk_df[risk_df["Severity"].isin(["Critical", "High"])]
        for _, rrow in high_risks.head(30).iterrows():
            bid = str(rrow["Budget ID"]).strip()
            if bid not in row_decisions and bid not in seen_ids:
                open_questions.append({
                    "Category": f"FP&A Risk Radar ({rrow['Severity']})",
                    "Identifier": bid,
                    "Budget Owner": rrow["Budget Owner"],
                    "Description": f"{rrow['Supplier']} ({rrow['Location']}): {rrow['Risk Signals']}",
                    "Action Required": "Confirm contract continuation, notice action, or shared-cost transfer.",
                    "Severity": rrow["Severity"]
                })
                seen_ids.add(bid)

    # Check 5: Unreviewed rows with upcoming contract expirations
    expiring_unreviewed = source_df[
        (source_df["Contract Status"] == "Expiring") &
        (~source_df["Budget ID"].isin(row_decisions.keys())) &
        (source_df["Subscription Flag"] != "Yes")
    ]
    for _, row in expiring_unreviewed.head(20).iterrows():  # Top 20 highlights
        bid = str(row["Budget ID"]).strip()
        if bid not in seen_ids:
            open_questions.append({
                "Category": "Expiring Contract Notice",
                "Identifier": bid,
                "Budget Owner": row.get("Budget Owner", ""),
                "Description": f"{row.get('Supplier', '')} contract expiring on {row.get('Contract End Date', '')}. Notice period: {row.get('Notice Period Days', '0')} days.",
                "Action Required": "Confirm renewal decision before notice period expires.",
                "Severity": "Medium"
            })

    oq_cols = ["Category", "Identifier", "Budget Owner", "Description", "Action Required", "Severity"]
    df_oq = pd.DataFrame(open_questions, columns=oq_cols)
    write_dataframe_to_worksheet(ws4, df_oq, freeze_panes="C2")

    return wb


def write_dataframe_to_worksheet(
    ws: openpyxl.worksheet.worksheet.Worksheet,
    df: pd.DataFrame,
    freeze_panes: Optional[str] = None
):
    """Format and write pandas DataFrame into openpyxl worksheet with executive styling."""
    # Palette
    NAVY_FILL = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
    DATA_FONT = Font(name="Segoe UI", size=10)
    BORDER_THIN = Border(
        bottom=Side(style="thin", color="E0E0E0"),
        top=Side(style="thin", color="E0E0E0"),
        left=Side(style="thin", color="E0E0E0"),
        right=Side(style="thin", color="E0E0E0")
    )

    # Write Headers
    headers = list(df.columns)
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = NAVY_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Write Data Rows
    for _, row in df.iterrows():
        row_values = [("" if pd.isna(v) or v is None else v) for v in row]
        ws.append(row_values)

    # Apply data fonts, borders, alignments
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=len(headers)):
        for cell in row:
            cell.font = DATA_FONT
            cell.border = BORDER_THIN

    # Auto-adjust column widths
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        # Calculate max length
        max_len = 0
        for cell in col[:150]:  # sample first 150 rows for speed
            val = str(cell.value or "")
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

    # Enable Excel AutoFilter
    ws.auto_filter.ref = ws.dimensions

    if freeze_panes:
        ws.freeze_panes = freeze_panes


def save_workbook_to_bytes(wb: openpyxl.Workbook) -> bytes:
    """Serialize openpyxl Workbook to memory bytes for Streamlit download button."""
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream.getvalue()
