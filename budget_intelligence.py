"""
Guided Budget Builder - Corporate FP&A Intelligence & Risk Radar
==================================================================
Deep diagnostic engine built around the real-world bottlenecks departments
and Finance teams face during enterprise annual budgeting:

1. Notice-Period & Auto-Renewal Traps:
   Calculates exact cancellation notice deadlines (Contract End Date - Notice Period Days)
   relative to the fixed Data As Of date (2026-09-30) so owners do not miss cutoffs.

2. 2026 Run-Rate Drift & Partial-Year Annualization Gaps:
   Compares Budget Amount 2026 vs Forecast Amount 2026 vs Actual YTD Sep 2026,
   and flags recurring contracts budgeted for <12 months in 2026 that will
   annualize to a full 12-month cost in 2027.

3. One-Off "Zombie Spend" Guard:
   Identifies one-off purchases (hardware batches, consulting projects, training)
   so they are not blindly copied forward into next year's baseline.

4. Site Closure Stranded & Shared-Cost Exposure:
   Quantifies non-cancellable multi-year commitments and Shared service scope
   lines on Closed or Closure-planned sites so stranded costs are never hidden.

5. Currency-Separated 2026 -> 2027 Budget Bridge & OPEX/CAPEX/Committed Matrix:
   Provides a transparent, zero-double-counting bridge strictly per currency,
   plus an optional clearly-labelled Illustrative Demo FX consolidation view.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional
import pandas as pd

import calc_engine

DEFAULT_DATA_AS_OF = date(2026, 9, 30)

# Illustrative synthetic demo FX rates to EUR (1 unit of foreign currency -> EUR).
# Strictly labelled as illustrative planning assumptions, never official accounting rates.
ILLUSTRATIVE_FX_TO_EUR: Dict[str, float] = {
    "EUR": 1.0000,
    "GBP": 1.1700,
    "USD": 0.9200,
    "CHF": 1.0500,
    "PLN": 0.2320,
    "SEK": 0.0880,
    "SGD": 0.6900,
    "AUD": 0.6100,
    "AED": 0.2505,
    "INR": 0.0110,
    "JPY": 0.0061,
}


def _parse_date(val: Any) -> Optional[date]:
    """Parse YYYY-MM-DD date string safely; returns None if blank or invalid."""
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "nat", "none", "null"):
        return None
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except Exception:
        return None


def _safe_int(val: Any, default: int = 0) -> int:
    d = calc_engine.to_decimal(val)
    return int(d) if d is not None else default


def _safe_dec(val: Any, default: Decimal = Decimal("0.00")) -> Decimal:
    d = calc_engine.to_decimal(val)
    return d if d is not None else default


def analyze_contract_risk_radar(
    df: pd.DataFrame,
    as_of_date: date = DEFAULT_DATA_AS_OF,
) -> pd.DataFrame:
    """
    Scan all rows for real-world corporate budgeting traps:
    - Imminent or missed auto-renewal notice deadlines
    - 2026 forecast overruns (> +3% vs 2026 budget)
    - Partial-year annualization jumps (Months Budgeted 2026 < 12 on recurring items)
    - Shared / multi-year commitments on closing or closed sites
    - One-off zombie carry-forward risks
    """
    if df.empty:
        return pd.DataFrame()

    records: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        bid = str(row["Budget ID"]).strip()
        rule_id = str(row.get("Calculation Rule ID", "")).strip()
        spend_type = str(row.get("Spend Type", "")).strip()
        service_scope = str(row.get("Service Scope", "")).strip()
        site_status = str(row.get("Site Status", "")).strip()
        auto_renewal = str(row.get("Auto Renewal", "No")).strip()
        contract_status = str(row.get("Contract Status", "")).strip()
        currency = str(row.get("Currency", "")).strip()

        b26 = _safe_dec(row.get("Budget Amount 2026"))
        f26 = _safe_dec(row.get("Forecast Amount 2026"))
        ytd26 = _safe_dec(row.get("Actual YTD Sep 2026"))
        months_26 = _safe_int(row.get("Months Budgeted 2026"), 12)
        notice_days = _safe_int(row.get("Notice Period Days"), 0)

        end_date = _parse_date(row.get("Contract End Date"))
        closure_date = _parse_date(row.get("Site Closure Date"))

        flags: List[str] = []
        severity = "Low"

        # 1. Notice-period & Auto-Renewal Trap
        notice_deadline = (end_date - timedelta(days=notice_days)) if (end_date and notice_days > 0) else None
        days_to_notice = (notice_deadline - as_of_date).days if notice_deadline else None

        if auto_renewal == "Yes" and contract_status in ("Active", "Expiring") and end_date:
            if end_date <= date(2027, 3, 31) and days_to_notice is not None:
                if days_to_notice <= 0:
                    flags.append(f"Auto-Renewal Notice Passed ({notice_deadline.isoformat()})")
                    severity = "Critical"
                elif days_to_notice <= 30:
                    flags.append(f"Urgent Auto-Renewal Cutoff in {days_to_notice}d ({notice_deadline.isoformat()})")
                    severity = "Critical"
                elif days_to_notice <= 90:
                    flags.append(f"Upcoming Renewal Notice in {days_to_notice}d ({notice_deadline.isoformat()})")
                    if severity == "Low":
                        severity = "High"

        # 2. Site Closure vs Contract End Date / Shared Scope
        if site_status in ("Closed", "Closure planned"):
            if service_scope == "Shared":
                flags.append("Stranded Cost Risk: Shared service on closing/closed site")
                severity = "Critical" if severity == "Critical" else "High"
            if end_date and (
                (closure_date and end_date > closure_date) or
                (site_status == "Closed" and end_date >= date(2027, 1, 1))
            ):
                flags.append(f"Active Commitment Past Closure (ends {end_date.isoformat()})")
                severity = "Critical" if severity == "Critical" else "High"

        # 3. 2026 Forecast Run-Rate Overrun (> +3% over Budget 2026)
        var_pct = Decimal("0.0")
        if b26 > Decimal("0.00"):
            var_pct = ((f26 - b26) / b26) * Decimal("100")
            if var_pct > Decimal("3.0"):
                flags.append(f"2026 Forecast Overrun (+{var_pct:.1f}% vs Budget)")
                if severity == "Low":
                    severity = "Medium"

        # 4. Partial-Year Annualization Impact (Recurring item < 12 months in 2026)
        if spend_type == "Recurring" and 0 < months_26 < 12 and contract_status != "Expired":
            if end_date is None or end_date >= date(2027, 1, 1) or auto_renewal == "Yes":
                flags.append(f"Annualization Jump: {months_26}m in 2026 -> up to 12m in 2027")
                if severity == "Low":
                    severity = "Medium"

        # 5. One-Off Zombie Spend Guard
        if spend_type == "One-off" or rule_id == "ONE_OFF_REVIEW":
            flags.append("One-Off Spend: Verify if non-recurring (do not auto-carry)")

        # Commitment Classification (Committed vs Discretionary)
        if contract_status == "Active" and end_date and end_date >= date(2027, 12, 31):
            commitment_tier = "Committed (Multi-Year)"
        elif auto_renewal == "Yes" and days_to_notice is not None and days_to_notice <= 0:
            commitment_tier = "Committed (Auto-Renewed)"
        elif spend_type == "One-off":
            commitment_tier = "Discretionary (One-Off)"
        else:
            commitment_tier = "Renewable / Negotiable"

        if flags:
            records.append({
                "Budget ID": bid,
                "Budget Owner ID": str(row.get("Budget Owner ID", "")).strip(),
                "Budget Owner": str(row.get("Budget Owner", "")).strip(),
                "Location": str(row.get("Location", "")).strip(),
                "IT Tower": str(row.get("IT Tower", "")).strip(),
                "Supplier": str(row.get("Supplier", "")).strip(),
                "Description": str(row.get("Description", "")).strip(),
                "Currency": currency,
                "Budget 2026": float(b26),
                "Forecast 2026": float(f26),
                "Actual YTD Sep 2026": float(ytd26),
                "Variance %": round(float(var_pct), 2),
                "Auto Renewal": auto_renewal,
                "Notice Deadline": notice_deadline.isoformat() if notice_deadline else "",
                "Days to Notice": days_to_notice,
                "Commitment Tier": commitment_tier,
                "Service Scope": service_scope,
                "Severity": severity,
                "Risk Signals": " | ".join(flags),
            })

    risk_df = pd.DataFrame(records)
    if not risk_df.empty:
        sev_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
        risk_df["_sev_rank"] = risk_df["Severity"].map(sev_order).fillna(4)
        risk_df = risk_df.sort_values(["_sev_rank", "Budget ID"]).drop(columns=["_sev_rank"]).reset_index(drop=True)
    return risk_df


def analyze_site_closure_exposure(
    df: pd.DataFrame,
    location_id: str,
    planned_closure_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Analyze financial exposure for a closing or closed location, grouped strictly by currency.
    Separates:
    - Multi-year non-cancellable contracts ending after closure
    - Shared service scope items at risk of stranded cost
    - Company subscription allocations needing weight rebalancing
    - Local expiring/discretionary spend
    """
    loc_df = df[df["Location ID"] == location_id].copy()
    if loc_df.empty:
        return {"line_count": 0, "by_currency": {}, "buckets": []}

    c_date = _parse_date(planned_closure_date) or _parse_date(loc_df["Site Closure Date"].iloc[0]) or date(2026, 9, 30)

    buckets = []
    by_currency: Dict[str, Dict[str, Decimal]] = {}

    for _, row in loc_df.iterrows():
        curr = str(row["Currency"]).strip()
        if curr not in by_currency:
            by_currency[curr] = {
                "Committed_Post_Closure": Decimal("0.00"),
                "Shared_Stranded_Risk": Decimal("0.00"),
                "Subscription_Reallocation": Decimal("0.00"),
                "Local_Expiring_Or_OneOff": Decimal("0.00"),
                "Total_2026_Baseline": Decimal("0.00"),
            }

        b26 = _safe_dec(row.get("Budget Amount 2026"))
        by_currency[curr]["Total_2026_Baseline"] += b26

        end_date = _parse_date(row.get("Contract End Date"))
        is_sub = str(row.get("Subscription Flag", "")).strip() == "Yes"
        scope = str(row.get("Service Scope", "")).strip()
        contract_status = str(row.get("Contract Status", "")).strip()

        if is_sub:
            bucket = "Company Subscription (Rebalance Weights)"
            by_currency[curr]["Subscription_Reallocation"] += b26
        elif scope == "Shared":
            bucket = "Shared Service (Stranded Cost Risk)"
            by_currency[curr]["Shared_Stranded_Risk"] += b26
        elif contract_status == "Active" and end_date and end_date > c_date:
            bucket = "Committed Contract Past Closure"
            by_currency[curr]["Committed_Post_Closure"] += b26
        else:
            bucket = "Expiring / One-Off Local Spend"
            by_currency[curr]["Local_Expiring_Or_OneOff"] += b26

        buckets.append({
            "Budget ID": row["Budget ID"],
            "Supplier": row["Supplier"],
            "Description": row["Description"],
            "Service Scope": scope,
            "Contract End Date": row.get("Contract End Date", ""),
            "Notice Period Days": row.get("Notice Period Days", ""),
            "Currency": curr,
            "Budget 2026": float(b26),
            "Exposure Bucket": bucket,
        })

    return {
        "line_count": len(loc_df),
        "closure_date": c_date.isoformat(),
        "by_currency": {
            c: {k: float(v) for k, v in vals.items()}
            for c, vals in by_currency.items()
        },
        "buckets": buckets,
    }


def compute_currency_separated_bridge(
    source_df: pd.DataFrame,
    sub_state: Dict[str, Any],
    row_decisions: Dict[str, Dict[str, Any]],
    new_needs: List[Dict[str, Any]],
    owner_id: Optional[str] = None,
) -> pd.DataFrame:
    """
    Compute a rigorous 2026 -> 2027 Budget Bridge strictly separated by Currency.
    Never sums across currencies and never double-counts subscription group totals
    and allocated row amounts.
    """
    df_scope = source_df if (owner_id is None or owner_id == "ALL") else source_df[source_df["Budget Owner ID"] == owner_id]

    sub_groups = sub_state.get("groups", {})
    sub_allocs = sub_state.get("allocations", {})

    bridge: Dict[str, Dict[str, Decimal]] = {}

    def _ensure_curr(c: str):
        if c not in bridge:
            bridge[c] = {
                "Lines": Decimal("0"),
                "Reviewed_Lines": Decimal("0"),
                "Budget_2026": Decimal("0.00"),
                "Forecast_2026": Decimal("0.00"),
                "Confirmed_2027_Retained": Decimal("0.00"),
                "Stopped_2026_Baseline": Decimal("0.00"),
                "Pending_2026_Baseline": Decimal("0.00"),
                "New_Needs_2027": Decimal("0.00"),
                "OPEX_2027_Confirmed_Plus_New": Decimal("0.00"),
                "CAPEX_2027_Confirmed_Plus_New": Decimal("0.00"),
            }

    for _, row in df_scope.iterrows():
        curr = str(row["Currency"]).strip()
        _ensure_curr(curr)

        bid = str(row["Budget ID"]).strip()
        b26 = _safe_dec(row.get("Budget Amount 2026"))
        f26 = _safe_dec(row.get("Forecast Amount 2026"))
        is_sub = str(row.get("Subscription Flag", "")).strip() == "Yes"
        gid = str(row.get("Subscription Group ID", "")).strip()
        opex_capex = str(row.get("OPEX CAPEX", "OPEX")).strip().upper()

        bridge[curr]["Lines"] += Decimal("1")
        bridge[curr]["Budget_2026"] += b26
        bridge[curr]["Forecast_2026"] += f26

        confirmed_amt: Optional[Decimal] = None
        is_stopped = False

        if is_sub:
            g_dec = sub_groups.get(gid)
            if g_dec and g_dec.get("is_valid", 1) == 1:
                if g_dec["decision"] == "Yes" and bid in sub_allocs:
                    confirmed_amt = calc_engine.quantize_money(Decimal(str(sub_allocs[bid]["allocated_amount"])))
                elif g_dec["decision"] == "No":
                    confirmed_amt = Decimal("0.00")
                    is_stopped = True
        else:
            r_dec = row_decisions.get(bid)
            if r_dec:
                if r_dec["decision"] == "End":
                    confirmed_amt = Decimal("0.00")
                    is_stopped = True
                elif r_dec["decision"] != "Not sure" and r_dec.get("confirmed_amount") is not None:
                    confirmed_amt = calc_engine.quantize_money(Decimal(str(r_dec["confirmed_amount"])))

        if confirmed_amt is not None:
            bridge[curr]["Reviewed_Lines"] += Decimal("1")
            bridge[curr]["Confirmed_2027_Retained"] += confirmed_amt
            if is_stopped:
                bridge[curr]["Stopped_2026_Baseline"] += b26
            if opex_capex == "CAPEX":
                bridge[curr]["CAPEX_2027_Confirmed_Plus_New"] += confirmed_amt
            else:
                bridge[curr]["OPEX_2027_Confirmed_Plus_New"] += confirmed_amt
        else:
            bridge[curr]["Pending_2026_Baseline"] += b26

    # Add New Needs scoped appropriately
    for item in new_needs:
        if owner_id and owner_id != "ALL" and item.get("owner_id") != owner_id:
            continue
        curr = str(item["currency"]).strip()
        _ensure_curr(curr)
        amt = calc_engine.quantize_money(Decimal(str(item["amount"])))
        bridge[curr]["New_Needs_2027"] += amt
        if str(item.get("opex_capex", "OPEX")).upper() == "CAPEX":
            bridge[curr]["CAPEX_2027_Confirmed_Plus_New"] += amt
        else:
            bridge[curr]["OPEX_2027_Confirmed_Plus_New"] += amt

    rows = []
    for curr in sorted(bridge.keys()):
        m = bridge[curr]
        confirmed_total = m["Confirmed_2027_Retained"] + m["New_Needs_2027"]
        # Run-rate projection carries unreviewed baseline for visibility only, clearly separated
        projected_with_pending = confirmed_total + m["Pending_2026_Baseline"]
        delta_vs_b26 = projected_with_pending - m["Budget_2026"]
        delta_pct = (delta_vs_b26 / m["Budget_2026"] * Decimal("100")) if m["Budget_2026"] > 0 else Decimal("0.0")

        rows.append({
            "Currency": curr,
            "Source Lines": int(m["Lines"]),
            "Reviewed Lines": int(m["Reviewed_Lines"]),
            "Budget 2026": float(m["Budget_2026"]),
            "Forecast 2026": float(m["Forecast_2026"]),
            "Confirmed 2027 (Existing)": float(m["Confirmed_2027_Retained"]),
            "Stopped 2026 Baseline": float(m["Stopped_2026_Baseline"]),
            "New Needs 2027": float(m["New_Needs_2027"]),
            "Pending Review (2026 Hold)": float(m["Pending_2026_Baseline"]),
            "Confirmed + New 2027": float(confirmed_total),
            "Projected Total 2027 (Incl. Pending)": float(projected_with_pending),
            "OPEX 2027 (Confirmed+New)": float(m["OPEX_2027_Confirmed_Plus_New"]),
            "CAPEX 2027 (Confirmed+New)": float(m["CAPEX_2027_Confirmed_Plus_New"]),
            "Projected Delta vs 2026 (%)": round(float(delta_pct), 2),
        })

    return pd.DataFrame(rows)


def compute_illustrative_eur_consolidation(
    bridge_df: pd.DataFrame,
    fx_rates: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Provide an explicitly labelled Illustrative Group Consolidation in EUR
    using synthetic demo FX rates. Must ONLY be shown with an explicit disclaimer
    that rates are illustrative planning benchmarks, never official accounting FX.
    """
    rates = fx_rates or ILLUSTRATIVE_FX_TO_EUR
    if bridge_df.empty:
        return {"totals": {}, "detail": pd.DataFrame()}

    detail_rows = []
    tot_b26 = Decimal("0.00")
    tot_f26 = Decimal("0.00")
    tot_conf = Decimal("0.00")
    tot_proj = Decimal("0.00")

    for _, row in bridge_df.iterrows():
        curr = row["Currency"]
        rate = Decimal(str(rates.get(curr, 1.0)))
        b26_eur = calc_engine.quantize_money(Decimal(str(row["Budget 2026"])) * rate)
        f26_eur = calc_engine.quantize_money(Decimal(str(row["Forecast 2026"])) * rate)
        conf_eur = calc_engine.quantize_money(Decimal(str(row["Confirmed + New 2027"])) * rate)
        proj_eur = calc_engine.quantize_money(Decimal(str(row["Projected Total 2027 (Incl. Pending)"])) * rate)

        tot_b26 += b26_eur
        tot_f26 += f26_eur
        tot_conf += conf_eur
        tot_proj += proj_eur

        detail_rows.append({
            "Currency": curr,
            "Illustrative FX -> EUR": float(rate),
            "Budget 2026 (EUR eq.)": float(b26_eur),
            "Forecast 2026 (EUR eq.)": float(f26_eur),
            "Confirmed + New 2027 (EUR eq.)": float(conf_eur),
            "Projected 2027 (EUR eq.)": float(proj_eur),
        })

    return {
        "totals": {
            "Budget_2026_EUR": float(tot_b26),
            "Forecast_2026_EUR": float(tot_f26),
            "Confirmed_New_2027_EUR": float(tot_conf),
            "Projected_2027_EUR": float(tot_proj),
        },
        "detail": pd.DataFrame(detail_rows),
    }
