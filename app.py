"""
Guided Budget Builder - Advanced Enterprise Budget Review Portal
================================================================
Operational & FP&A Budget Review Portal for Multinational IT Budgets.
Designed with a bright, modern executive interface (Sapphire, Sky, Electric Teal, Emerald)
and deep corporate budgeting intelligence:
- Notice-period & auto-renewal trap detection
- 2026 run-rate drift & partial-year annualization alerts
- One-off "zombie spend" guardrails
- Site closure stranded & shared-cost exposure previews
- Currency-separated 2026 -> 2027 Budget Bridge + Top-Down Target Envelope
- Supervised ML category assistant with honest grouped & novel evaluation
- 4-tab Finance Excel handoff + JSON backup
"""

import os
import json
import datetime
from decimal import Decimal
import streamlit as st
import pandas as pd
import numpy as np
import altair as alt

from data_loader import (
    validate_and_load_dataset,
    get_budget_owners_summary,
    get_locations_for_owner,
    EXPECTED_COLUMNS,
)
import db_store
import calc_engine
import budget_intelligence as bi
import schema_mapper as sm
from ml_categorizer import CategorizerService, run_full_ml_evaluation
from export_excel import generate_budget_workbook, save_workbook_to_bytes

# Page configuration
st.set_page_config(
    page_title="Guided Budget Builder | 2027 Operating Plan",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Bright, Luminous Modern Styling
st.markdown("""
<style>
    .stApp {
        background-color: #F8FAFC;
    }
    :root {
        --primary-blue: #1E40AF;
        --vibrant-sky: #0284C7;
        --bright-teal: #0D9488;
        --emerald-green: #10B981;
        --amber-warning: #F59E0B;
        --rose-accent: #E11D48;
    }

    /* Top Radiant Hero Banner */
    .hero-header {
        background: linear-gradient(125deg, #1D4ED8 0%, #0284C7 52%, #0D9488 100%);
        color: #FFFFFF;
        padding: 24px 32px;
        border-radius: 14px;
        margin-bottom: 20px;
        box-shadow: 0 10px 25px -5px rgba(2, 132, 199, 0.28);
    }
    .hero-header h1 {
        margin: 0;
        font-size: 28px;
        font-weight: 800;
        color: #FFFFFF !important;
        letter-spacing: -0.4px;
    }
    .hero-header p {
        margin: 6px 0 0 0;
        font-size: 14.5px;
        color: #E0F2FE;
    }
    .hero-tag {
        display: inline-block;
        background: rgba(255, 255, 255, 0.22);
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 11.5px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        margin-bottom: 8px;
        color: #FFFFFF;
    }

    /* Bright Metric Cards */
    .bright-kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 16px 20px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    .bright-kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.08);
    }
    .bright-kpi-card.teal-top { border-top: 4px solid #0D9488; }
    .bright-kpi-card.blue-top { border-top: 4px solid #0284C7; }
    .bright-kpi-card.purple-top { border-top: 4px solid #7C3AED; }
    .bright-kpi-card.amber-top { border-top: 4px solid #F59E0B; }
    .bright-kpi-card.rose-top { border-top: 4px solid #E11D48; }

    .kpi-title {
        font-size: 11.5px;
        font-weight: 700;
        text-transform: uppercase;
        color: #64748B;
        letter-spacing: 0.5px;
    }
    .kpi-value {
        font-size: 24px;
        font-weight: 800;
        color: #0F172A;
        margin-top: 4px;
        line-height: 1.2;
    }
    .kpi-subtitle {
        font-size: 12.5px;
        color: #64748B;
        margin-top: 4px;
    }

    /* Progress Ribbon */
    .progress-ribbon {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 12px 18px;
        margin-bottom: 18px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        justify-content: space-between;
        align-items: center;
    }
    .step-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 6px 13px;
        border-radius: 20px;
        font-size: 12.5px;
        font-weight: 600;
    }
    .step-done {
        background: #ECFDF5;
        color: #047857;
        border: 1px solid #A7F3D0;
    }
    .step-active {
        background: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #93C5FD;
        box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.15);
    }
    .step-pending {
        background: #F8FAFC;
        color: #64748B;
        border: 1px solid #E2E8F0;
    }

    /* Decision & Alert Cards */
    .bright-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 5px solid #0284C7;
        border-radius: 10px;
        padding: 16px 20px;
        margin-bottom: 12px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
    }
    .bright-card.warning {
        background: #FFFBEB;
        border-color: #FDE68A;
        border-left: 5px solid #F59E0B;
        color: #92400E;
    }
    .bright-card.danger {
        background: #FFF1F2;
        border-color: #FECDD3;
        border-left: 5px solid #E11D48;
        color: #9F1239;
    }
    .bright-card.info {
        background: #F0F9FF;
        border-color: #BAE6FD;
        border-left: 5px solid #0284C7;
        color: #075985;
    }

    /* Badges */
    .badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 12px;
        font-size: 11.5px;
        font-weight: 700;
    }
    .badge-hq { background: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; }
    .badge-active { background: #DCFCE7; color: #166534; border: 1px solid #BBF7D0; }
    .badge-closed { background: #FEE2E2; color: #991B1B; border: 1px solid #FECACA; }
    .badge-planned { background: #FFEDD5; color: #9A3412; border: 1px solid #FED7AA; }
    .badge-info { background: #E0F2FE; color: #0369A1; border: 1px solid #BAE6FD; }

    /* Highlight Formula Callout */
    .formula-callout {
        background: linear-gradient(135deg, #F0FDF4 0%, #E6FFFA 100%);
        border: 1px solid #6EE7B7;
        border-radius: 10px;
        padding: 14px 18px;
        margin: 12px 0;
        color: #065F46;
        font-size: 14px;
    }
</style>
""", unsafe_allow_html=True)

# Initialize DB
db_store.init_db()


@st.cache_data(show_spinner=False)
def load_source_csv(filepath: str):
    return validate_and_load_dataset(filepath)


@st.cache_resource(show_spinner=False)
def get_ml_service():
    return CategorizerService()


ml_service = get_ml_service()

# ------------------------------------------------------------------------------
# SIDEBAR: DATA SOURCE, DEMO OWNER SELECTOR & ALWAYS-AVAILABLE ACTIONS
# ------------------------------------------------------------------------------
st.sidebar.markdown("### ⚙️ Planning Setup")

uploaded_file = st.sidebar.file_uploader(
    "Upload Budget File (CSV or Excel)",
    type=["csv", "xlsx", "xls"],
    help="Upload any budget CSV (comma/semicolon) or Excel (.xlsx). Column names are matched automatically with your confirmation."
)

default_csv = "IT_Budget_Demo_900_Lines_CLEANED.csv"

if uploaded_file is not None:
    raw_df, parse_errors, raw_hash = sm.read_uploaded_tabular_file(uploaded_file)
    if parse_errors or raw_df is None:
        st.sidebar.error("File Read Failed:")
        for err in parse_errors:
            st.sidebar.caption(f"• {err}")
        st.stop()

    if sm.is_canonical_schema(raw_df):
        df_source, load_errors, dataset_hash = validate_and_load_dataset(uploaded_file)
        data_label = f"Uploaded: {uploaded_file.name}"
    elif st.session_state.get("mapped_upload_hash") == raw_hash and st.session_state.get("mapped_upload_df") is not None:
        df_source = st.session_state["mapped_upload_df"]
        dataset_hash = raw_hash
        load_errors = []
        data_label = f"Uploaded (Mapped): {uploaded_file.name}"
        if st.sidebar.button("🔄 Re-open Column Mapping"):
            st.session_state.pop("mapped_upload_hash", None)
            st.session_state.pop("mapped_upload_df", None)
            st.rerun()
    else:
        # Interactive Schema Recognition & Confirmation Questionnaire
        st.markdown("""
        <div class="hero-header">
            <div class="hero-tag">🔍 Smart Schema Adapter</div>
            <h1>Confirm Uploaded Column Mapping</h1>
            <p>We analyzed your uploaded file and matched your column headers to our standard budget fields. Please confirm the matches below.</p>
        </div>
        """, unsafe_allow_html=True)

        st.info(f"Detected **{len(raw_df)} rows** and **{len(raw_df.columns)} columns** in `{uploaded_file.name}`.")
        suggestions = sm.suggest_column_mapping(raw_df)
        source_options = ["(Not in file)"] + list(raw_df.columns)

        confirmed_mapping = {}
        st.markdown("#### Column Recognition Questionnaire")
        st.caption("Confirm each suggested column match or pick the correct column from your file.")

        for field_meta in sm.CRUCIAL_TARGET_FIELDS:
            t_col = field_meta["target"]
            is_req = field_meta["required"]
            sug = suggestions.get(t_col, {})
            src_col = sug.get("source_col")
            conf = sug.get("confidence", 0.0)
            mtype = sug.get("match_type", "Unmatched")
            samples = sug.get("samples", [])

            c_q, c_sel, c_samp = st.columns([3.2, 2.5, 2.5])
            with c_q:
                req_tag = " 🔴 *Required*" if is_req else ""
                if src_col and src_col != t_col:
                    st.markdown(
                        f"**Can you confirm that `{src_col}` in your file is `{t_col}`?**{req_tag}  \n"
                        f"<span style='font-size:12px; color:#0D9488;'>Match: {mtype} ({int(conf*100)}%) — {field_meta['help']}</span>",
                        unsafe_allow_html=True
                    )
                elif src_col == t_col:
                    st.markdown(
                        f"**`{t_col}`** matched directly{req_tag}  \n"
                        f"<span style='font-size:12px; color:#166534;'>Exact header match (100%)</span>",
                        unsafe_allow_html=True
                    )
                else:
                    st.markdown(
                        f"**`{t_col}`** *(not detected)*{req_tag}  \n"
                        f"<span style='font-size:12px; color:#64748B;'>{field_meta['help']}</span>",
                        unsafe_allow_html=True
                    )

            with c_sel:
                default_idx = source_options.index(src_col) if src_col in source_options else 0
                chosen_src = st.selectbox(
                    f"Map to {t_col}",
                    source_options,
                    index=default_idx,
                    key=f"map_sel_{raw_hash}_{t_col}",
                    label_visibility="collapsed"
                )
                confirmed_mapping[t_col] = None if chosen_src == "(Not in file)" else chosen_src

            with c_samp:
                if chosen_src != "(Not in file)":
                    vals = [str(v).strip() for v in raw_df[chosen_src].head(3) if str(v).strip()]
                    st.caption(f"Sample values: `{', '.join(vals) if vals else '(blank)'}`")
                else:
                    st.caption("Default / derived rule will apply" if field_meta["can_derive"] else "Will remain blank")

        # Carry over any non-crucial exact/synonym matches automatically
        for t_col, sug in suggestions.items():
            if t_col not in confirmed_mapping and sug.get("source_col"):
                confirmed_mapping[t_col] = sug["source_col"]

        # Check mandatory mappings
        missing_mandatory = [
            f["target"] for f in sm.CRUCIAL_TARGET_FIELDS
            if f["required"] and not confirmed_mapping.get(f["target"])
        ]

        default_curr = None
        if not confirmed_mapping.get("Currency"):
            default_curr = st.selectbox("Default Currency (since no Currency column was mapped)", ["EUR", "USD", "GBP", "CHF", "PLN"], index=0)
            if "Currency" in missing_mandatory:
                missing_mandatory.remove("Currency")

        if missing_mandatory:
            st.warning(f"⚠️ Please map the required column(s) before continuing: **{', '.join(missing_mandatory)}**")

        if st.button("✅ Confirm Column Mapping & Load Budget", type="primary", disabled=bool(missing_mandatory)):
            adapted_df = sm.apply_column_mapping(raw_df, confirmed_mapping, default_currency=default_curr)
            st.session_state["mapped_upload_df"] = adapted_df
            st.session_state["mapped_upload_hash"] = raw_hash
            st.rerun()
        st.stop()
else:
    if not os.path.exists(default_csv):
        st.error(f"Bundled dataset '{default_csv}' is missing. Please upload a valid CSV in the sidebar.")
        st.stop()
    df_source, load_errors, dataset_hash = load_source_csv(default_csv)
    data_label = "Bundled Demo (900 Lines)"

if load_errors or df_source is None:
    st.sidebar.error("CSV Validation Failed:")
    for err in load_errors:
        st.sidebar.caption(f"• {err}")
    st.stop()

# Budget Owners List
owners_df = get_budget_owners_summary(df_source)
owner_options = [
    f"{r['Budget Owner']} ({r['Budget Owner Role']}) — {r['Total_Lines']} lines"
    for _, r in owners_df.iterrows()
]
owner_id_map = {
    f"{r['Budget Owner']} ({r['Budget Owner Role']}) — {r['Total_Lines']} lines": r["Budget Owner ID"]
    for _, r in owners_df.iterrows()
}

selected_owner_str = st.sidebar.selectbox("👤 Demo Budget Owner", owner_options, index=0)
current_owner_id = owner_id_map[selected_owner_str]
current_owner_name = selected_owner_str.split(" (")[0]

# Fetch persisted state
session_data = db_store.get_session(dataset_hash, current_owner_id) or {
    "status": "Saved draft",
    "current_stage": "1. Confirm Locations",
    "completed_stages": []
}

loc_decisions = db_store.get_location_decisions(dataset_hash)
loc_transfers = db_store.get_location_transfers(dataset_hash)
entity_decisions = db_store.get_legal_entity_decisions(dataset_hash)
sub_state = db_store.get_subscription_decisions(dataset_hash)
row_decisions = db_store.get_row_decisions(dataset_hash)
new_needs = db_store.get_new_needs(dataset_hash, current_owner_id)
all_new_needs = db_store.get_new_needs(dataset_hash)

# Compute risk signals once per source load
@st.cache_data(show_spinner=False)
def get_cached_risk_radar(df_in: pd.DataFrame, d_hash: str) -> pd.DataFrame:
    return bi.analyze_contract_risk_radar(df_in)

risk_df_all = get_cached_risk_radar(df_source, dataset_hash)
sub_group_validation_issues = calc_engine.validate_subscription_groups(df_source)

# Track stage state in session_state scoped by owner
STAGE_LIST = [
    "1. Confirm Locations",
    "2. Confirm Legal Entities",
    "3. Review Subscriptions",
    "4. Contractors & Services",
    "5. Add New Needs"
]

if st.session_state.get("active_owner_id") != current_owner_id or st.session_state.get("active_hash") != dataset_hash:
    st.session_state["active_owner_id"] = current_owner_id
    st.session_state["active_hash"] = dataset_hash
    saved_stage = session_data.get("current_stage", STAGE_LIST[0])
    st.session_state["workflow_step"] = saved_stage if saved_stage in STAGE_LIST else STAGE_LIST[0]

# Always-available Save Draft in sidebar
st.sidebar.markdown("---")
st.sidebar.markdown(f"**Dataset**: `{data_label}` (`{dataset_hash}`)")
st.sidebar.markdown(f"**Session Status**: `{session_data.get('status', 'Saved draft')}`")

if st.sidebar.button("💾 Save Draft Progress", width="stretch"):
    db_store.save_session(
        dataset_hash=dataset_hash,
        owner_id=current_owner_id,
        current_stage=st.session_state.get("workflow_step", STAGE_LIST[0]),
        completed_stages=session_data.get("completed_stages", []),
        status="Saved draft"
    )
    st.sidebar.success("Draft progress saved to SQLite!")

# Explicit Reset with confirmation checkbox
with st.sidebar.expander("⚠️ Reset Owner Session"):
    st.caption("Clears saved decisions for the selected owner so you can restart.")
    confirm_reset = st.checkbox("Confirm reset for this owner", key="confirm_reset_chk")
    if st.button("Reset Owner Progress", type="secondary", disabled=not confirm_reset):
        db_store.reset_session_data(dataset_hash, current_owner_id)
        st.session_state["confirm_reset_chk"] = False
        st.rerun()

# ------------------------------------------------------------------------------
# TOP HERO HEADER & KPI OVERVIEW
# ------------------------------------------------------------------------------
st.markdown(f"""
<div class="hero-header">
    <div class="hero-tag">⚡ 2027 Operating Plan & FP&A Intelligence</div>
    <h1>Guided Budget Builder</h1>
    <p>Demo Owner View: <b>{selected_owner_str}</b> &nbsp;|&nbsp; Source Budget: <b>2026</b> (Actuals YTD 2026-09-30) &nbsp;|&nbsp; Planning Year: <b>2027</b></p>
</div>
""", unsafe_allow_html=True)

owner_lines = df_source[df_source["Budget Owner ID"] == current_owner_id]
owner_currencies = sorted(owner_lines["Currency"].unique())
owner_risks = risk_df_all[risk_df_all["Budget Owner ID"] == current_owner_id] if not risk_df_all.empty else pd.DataFrame()
critical_high_cnt = len(owner_risks[owner_risks["Severity"].isin(["Critical", "High"])]) if not owner_risks.empty else 0

owner_reviewed_rows = sum(
    1 for _, r in owner_lines.iterrows()
    if (
        (r["Subscription Flag"] == "Yes" and r["Subscription Group ID"] in sub_state["groups"] and sub_state["groups"][r["Subscription Group ID"]].get("is_valid", 1) == 1)
        or (r["Subscription Flag"] != "Yes" and r["Budget ID"] in row_decisions)
    )
)

k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    st.markdown(f"""
    <div class="bright-kpi-card teal-top">
        <div class="kpi-title">Owner Review Progress</div>
        <div class="kpi-value">{owner_reviewed_rows} <span style="font-size:14px;color:#64748B;font-weight:normal;">/ {len(owner_lines)} lines</span></div>
        <div class="kpi-subtitle">{(owner_reviewed_rows / max(len(owner_lines), 1) * 100):.0f}% complete</div>
    </div>
    """, unsafe_allow_html=True)

with k2:
    owner_locs_df = get_locations_for_owner(df_source, current_owner_id)
    locs_confirmed = sum(1 for lid in owner_locs_df["Location ID"] if lid in loc_decisions)
    st.markdown(f"""
    <div class="bright-kpi-card blue-top">
        <div class="kpi-title">Operating Sites</div>
        <div class="kpi-value">{locs_confirmed} <span style="font-size:14px;color:#64748B;font-weight:normal;">/ {len(owner_locs_df)} sites</span></div>
        <div class="kpi-subtitle">Locations confirmed</div>
    </div>
    """, unsafe_allow_html=True)

with k3:
    st.markdown(f"""
    <div class="bright-kpi-card rose-top">
        <div class="kpi-title">FP&A Risk Alerts</div>
        <div class="kpi-value">{critical_high_cnt} <span style="font-size:14px;color:#64748B;font-weight:normal;">Critical/High</span></div>
        <div class="kpi-subtitle">Notice traps & closures</div>
    </div>
    """, unsafe_allow_html=True)

with k4:
    st.markdown(f"""
    <div class="bright-kpi-card purple-top">
        <div class="kpi-title">Currencies in Scope</div>
        <div class="kpi-value">{', '.join(owner_currencies)}</div>
        <div class="kpi-subtitle">Strictly isolated per currency</div>
    </div>
    """, unsafe_allow_html=True)

with k5:
    st.markdown(f"""
    <div class="bright-kpi-card amber-top">
        <div class="kpi-title">New Needs Added</div>
        <div class="kpi-value">{len(new_needs)} <span style="font-size:14px;color:#64748B;font-weight:normal;">items</span></div>
        <div class="kpi-subtitle">AI category suggestions</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# MAIN APPLICATION TABS
# ------------------------------------------------------------------------------
tab_workflow, tab_fpa, tab_table, tab_ml_eval, tab_export = st.tabs([
    "📋 Guided Review Workflow",
    "🛡️ FP&A Risk Radar & Budget Bridge",
    "🔍 View All Lines & Filters",
    "🤖 ML Model Benchmark",
    "📤 Review Summary & Excel Handoff"
])


# Helper for inline View All Lines drawer inside workflow
def render_quick_table_drawer(scope_df: pd.DataFrame, label: str):
    with st.expander(f"🔎 Quick View All Lines ({label} — {len(scope_df)} rows)", expanded=False):
        q_search = st.text_input("Quick filter by ID, Supplier, Location, or Description", key=f"qdrawer_{label}")
        sub_view = scope_df.copy()
        if q_search:
            ql = q_search.lower()
            sub_view = sub_view[
                sub_view["Budget ID"].str.lower().str.contains(ql) |
                sub_view["Supplier"].str.lower().str.contains(ql) |
                sub_view["Location"].str.lower().str.contains(ql) |
                sub_view["Description"].str.lower().str.contains(ql)
            ]
        cols = [
            "Budget ID", "Location", "Legal Entity Code", "Supplier", "Cost Category",
            "Description", "Currency", "Budget Amount 2026", "Forecast Amount 2026",
            "Contract Status", "Auto Renewal", "Service Scope"
        ]
        st.dataframe(sub_view[cols], width="stretch", hide_index=True)


def build_effective_operational_df(
    df_in: pd.DataFrame,
    loc_decisions_map: dict,
    loc_transfers_map: dict,
):
    """
    Build the effective active DataFrame for downstream Steps 2, 3, and 4:
    1. Transferred lines move to their destination operating Location ID & Name.
    2. Stopped/closed locations and unconfirmed locations are excluded from Steps 2-4
       (while source data & Finance Open Questions remain completely intact).
    """
    eff = df_in.copy()
    for idx, row in eff.iterrows():
        bid = str(row["Budget ID"]).strip()
        tr = loc_transfers_map.get(bid)
        if tr and tr.get("action") == "TRANSFER" and tr.get("target_location_id"):
            eff.at[idx, "Location ID"] = tr["target_location_id"]
            eff.at[idx, "Location"] = tr["target_location_name"]

    stopped_ids = {
        lid for lid, d in loc_decisions_map.items()
        if d.get("decision") in ("Already closed", "Close during the year")
    }
    operating_ids = {
        lid for lid, d in loc_decisions_map.items()
        if d.get("decision") in ("Continue", "Not sure")
    }
    canceled_or_flagged_bids = {
        bid for bid, tr in loc_transfers_map.items()
        if tr.get("action") in ("CANCEL", "FLAG_COMMITMENT")
    }

    # All distinct locations in df_in for reporting
    loc_name_map = dict(zip(df_in["Location ID"], df_in["Location"]))
    stopped_names = [loc_name_map[lid] for lid in stopped_ids if lid in loc_name_map]
    unconfirmed_names = [
        loc_name_map[lid] for lid in df_in["Location ID"].unique()
        if lid not in loc_decisions_map
    ]

    mask_active = eff["Location ID"].isin(operating_ids) & (~eff["Budget ID"].isin(canceled_or_flagged_bids))
    return eff[mask_active].copy(), sorted(stopped_names), sorted(unconfirmed_names)


@st.dialog("⚠️ Confirm Location Stop / Closure & Line Disposition")
def open_closure_dialog(
    loc_id: str,
    loc_name: str,
    decision: str,
    confirmed_date: str,
    notes: str,
):
    """Notification modal when a user stops or closes a location."""
    site_rows = df_source[df_source["Location ID"] == loc_id]
    affected_bids = site_rows["Budget ID"].tolist()
    commit_or_shared = site_rows[
        (site_rows["Service Scope"] == "Shared") |
        (site_rows["Contract Status"] == "Active")
    ]
    local_cancel_cnt = len(site_rows) - len(commit_or_shared)

    st.markdown(f"""
    <div class="bright-card danger">
        <b>If you stop {loc_name} ({loc_id}), {len(site_rows)} budget line(s) are affected:</b><br>
        • <b>{local_cancel_cnt}</b> local/expiring lines will be <b>canceled for 2027</b>.<br>
        • <b>{len(commit_or_shared)}</b> active multi-year or shared lines will remain flagged for Finance review (unless transferred).<br>
        • <b>{loc_name}</b> will be removed from downstream Steps 2, 3, and 4.
    </div>
    """, unsafe_allow_html=True)

    disposition = st.radio(
        "Do you want to transfer lines from this location to another operating site?",
        [
            "🛑 Stop location & cancel lines (flag active commitments for Finance)",
            "🚚 Stop location & transfer lines to another operating location",
        ],
        key=f"dlg_disp_{loc_id}"
    )

    target_loc_id = None
    target_loc_name = None
    transfer_scope = "recurring_and_commitments"

    if "transfer" in disposition.lower():
        other_locs = df_source[df_source["Location ID"] != loc_id][["Location ID", "Location", "Country"]].drop_duplicates()
        # Exclude other already stopped locations
        stopped_other = {
            lid for lid, d in loc_decisions.items()
            if d.get("decision") in ("Already closed", "Close during the year")
        }
        other_locs = other_locs[~other_locs["Location ID"].isin(stopped_other)].sort_values(["Country", "Location"])
        loc_opts = [f"{r['Location']} ({r['Location ID']} • {r['Country']})" for _, r in other_locs.iterrows()]
        if loc_opts:
            chosen_target = st.selectbox("Select destination operating location", loc_opts, key=f"dlg_target_{loc_id}")
            chosen_row = other_locs.iloc[loc_opts.index(chosen_target)]
            target_loc_id = chosen_row["Location ID"]
            target_loc_name = chosen_row["Location"]

            transfer_scope = st.radio(
                "Which lines should move to the destination location?",
                [
                    "Transfer recurring services, subscriptions & active commitments (cancel one-offs)",
                    "Transfer ALL lines from this site",
                ],
                key=f"dlg_scope_{loc_id}"
            )
        else:
            st.warning("No other active operating locations are available to receive transfers.")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("✅ Confirm & Apply Closure", type="primary", width="stretch"):
            db_store.save_location_decision(
                dataset_hash, loc_id, decision, confirmed_date or None, notes or None,
                current_owner_id, affected_bids
            )
            actions = []
            sub_groups_to_invalidate = []
            do_transfer = ("transfer" in disposition.lower()) and (target_loc_id is not None)
            transfer_all = "ALL" in transfer_scope

            for _, r in site_rows.iterrows():
                bid = str(r["Budget ID"]).strip()
                is_one_off = (str(r.get("Calculation Rule ID", "")).strip() == "ONE_OFF_REVIEW")
                is_sub = (str(r.get("Subscription Flag", "")).strip() == "Yes")
                gid = str(r.get("Subscription Group ID", "")).strip()
                is_committed = (str(r.get("Service Scope", "")).strip() == "Shared") or (str(r.get("Contract Status", "")).strip() == "Active")

                if is_sub and gid:
                    sub_groups_to_invalidate.append(gid)

                if do_transfer and (transfer_all or not is_one_off):
                    actions.append({
                        "budget_id": bid,
                        "action": "TRANSFER",
                        "target_location_id": target_loc_id,
                        "target_location_name": target_loc_name,
                        "reason": f"Transferred from stopped site {loc_id} to {target_loc_id}. {notes}".strip()
                    })
                elif is_committed:
                    actions.append({
                        "budget_id": bid,
                        "action": "FLAG_COMMITMENT",
                        "target_location_id": None,
                        "target_location_name": None,
                        "reason": f"Site {loc_id} stopped/closed; active commitment or shared service flagged for Finance."
                    })
                else:
                    actions.append({
                        "budget_id": bid,
                        "action": "CANCEL",
                        "target_location_id": None,
                        "target_location_name": None,
                        "reason": f"Canceled due to closure of {loc_id}. {notes}".strip()
                    })

            db_store.save_location_closure_actions(
                dataset_hash, loc_id, actions, current_owner_id,
                invalidate_sub_groups=sub_groups_to_invalidate
            )
            st.rerun()
    with c2:
        if st.button("Cancel", width="stretch"):
            st.rerun()


# ==============================================================================
# TAB 1: GUIDED REVIEW WORKFLOW
# ==============================================================================
with tab_workflow:
    current_step = st.session_state.get("workflow_step", STAGE_LIST[0])
    current_idx = STAGE_LIST.index(current_step) if current_step in STAGE_LIST else 0

    # Dynamic Stage Progress Ribbon
    completed_stages = set(session_data.get("completed_stages", []))
    # Auto-detect completed stages from persisted DB records
    if locs_confirmed == len(owner_locs_df) and len(owner_locs_df) > 0:
        completed_stages.add(STAGE_LIST[0])
    if any(b in entity_decisions for b in owner_lines["Budget ID"]):
        completed_stages.add(STAGE_LIST[1])
    owner_sub_gids = set(owner_lines[owner_lines["Subscription Flag"] == "Yes"]["Subscription Group ID"].unique())
    if owner_sub_gids and owner_sub_gids.issubset({g for g, v in sub_state["groups"].items() if v.get("is_valid", 1) == 1}):
        completed_stages.add(STAGE_LIST[2])
    non_sub_bids = set(owner_lines[owner_lines["Subscription Flag"] != "Yes"]["Budget ID"])
    if non_sub_bids and non_sub_bids.issubset(set(row_decisions.keys())):
        completed_stages.add(STAGE_LIST[3])
    if len(new_needs) > 0:
        completed_stages.add(STAGE_LIST[4])

    ribbon_html = '<div class="progress-ribbon">'
    for idx_s, s_name in enumerate(STAGE_LIST):
        if s_name == current_step:
            cls = "step-active"
            icon = "🔵"
        elif s_name in completed_stages:
            cls = "step-done"
            icon = "✅"
        else:
            cls = "step-pending"
            icon = "⏳"
        ribbon_html += f'<span class="step-pill {cls}">{icon} {s_name}</span>'
        if idx_s < len(STAGE_LIST) - 1:
            ribbon_html += '<span style="color:#CBD5E1; font-weight:bold;">➔</span>'
    ribbon_html += '</div>'
    st.markdown(ribbon_html, unsafe_allow_html=True)

    # Interactive Step Selector + Back / Save Draft / Next Controls
    nav_c1, nav_c2, nav_c3, nav_c4 = st.columns([5, 1.5, 1.5, 1.5])
    with nav_c1:
        chosen_step = st.radio("Stage Selector", STAGE_LIST, index=current_idx, horizontal=True, label_visibility="collapsed")
        if chosen_step != current_step:
            st.session_state["workflow_step"] = chosen_step
            st.rerun()
    with nav_c2:
        if st.button("⬅️ Back", disabled=(current_idx == 0), width="stretch"):
            st.session_state["workflow_step"] = STAGE_LIST[current_idx - 1]
            st.rerun()
    with nav_c3:
        if st.button("💾 Save Draft", width="stretch"):
            db_store.save_session(
                dataset_hash, current_owner_id, current_step, list(completed_stages), status="Saved draft"
            )
            st.toast("Draft saved locally in SQLite!", icon="✅")
    with nav_c4:
        if st.button("Next ➡️", disabled=(current_idx == len(STAGE_LIST) - 1), width="stretch", type="primary"):
            st.session_state["workflow_step"] = STAGE_LIST[current_idx + 1]
            st.rerun()

    render_quick_table_drawer(owner_lines, f"{current_owner_name}'s Assigned Lines")
    st.markdown("---")

    # Build effective active DataFrame (applies transfers, hides stopped/closed & unconfirmed sites from Steps 2-4)
    effective_df, stopped_loc_names, unconfirmed_loc_names = build_effective_operational_df(
        df_source, loc_decisions, loc_transfers
    )
    effective_owner_lines = effective_df[effective_df["Budget Owner ID"] == current_owner_id]

    def _render_location_filter_banner(step_label: str):
        owner_site_names = set(owner_locs_df["Location"].unique())
        owner_stopped = [n for n in stopped_loc_names if n in owner_site_names]
        owner_unconf = [n for n in unconfirmed_loc_names if n in owner_site_names]
        if owner_stopped:
            st.info(
                f"🛑 **Stopped / Closed site(s) removed from {step_label}:** {', '.join(owner_stopped)}. "
                "Any transferred lines now appear under their destination operating site; canceled/flagged commitments remain in Review Summary & Excel Open Questions."
            )
        if owner_unconf:
            st.warning(
                f"⏳ **Unconfirmed site(s) hidden from {step_label}:** {', '.join(owner_unconf)}. "
                "Confirm whether each site will operate in **Step 1: Confirm Locations** before reviewing its entities or costs."
            )
            if st.button("⬅️ Go to Step 1: Confirm Locations", key=f"goto_s1_{step_label}"):
                st.session_state["workflow_step"] = STAGE_LIST[0]
                st.rerun()

    # -------------------------------------------------------------------------
    # STAGE 1: Confirm Locations
    # -------------------------------------------------------------------------
    if current_step == "1. Confirm Locations":
        st.subheader("Step 1: Confirm Operating Locations for 2027")
        st.markdown("""
        Confirm whether each office or work site will operate in 2027.  
        💡 **Real-World Safeguard**: Stopping/closing a location lets you **transfer lines to another operating site** or **cancel local renewals** (while retaining non-cancellable commitments for Finance). Closed or unconfirmed locations do **not** appear in Steps 2–4.
        """)

        pending_active_locs = [
            loc_r for _, loc_r in owner_locs_df.iterrows()
            if loc_r["Location ID"] not in loc_decisions and loc_r.get("Site Status", "Active") == "Active"
        ]
        if pending_active_locs:
            if st.button(f"⚡ Confirm {len(pending_active_locs)} Active Site(s) as Continuing in 2027", type="secondary"):
                for loc_r in pending_active_locs:
                    lid = loc_r["Location ID"]
                    aff = df_source[df_source["Location ID"] == lid]["Budget ID"].tolist()
                    db_store.save_location_decision(
                        dataset_hash, lid, "Continue", None, "Confirmed active site continuing in 2027",
                        current_owner_id, aff
                    )
                    db_store.clear_location_transfers_for_source(dataset_hash, lid)
                st.success(f"Confirmed {len(pending_active_locs)} active site(s) as Continuing!")
                st.rerun()

        for _, loc in owner_locs_df.iterrows():
            loc_id = loc["Location ID"]
            loc_name = loc["Location"]
            known_status = loc.get("Site Status", "Active")
            closure_date = loc.get("Site Closure Date", "")
            is_hq = loc.get("Headquarters Flag", "No") == "Yes"
            loc_type = loc.get("Location Type", "Office")
            line_count = loc["Line_Count"]

            current_dec = loc_decisions.get(loc_id, {})
            default_choice = "Already closed" if known_status == "Closed" else ("Close during the year" if known_status == "Closure planned" else "Continue")
            current_choice = current_dec.get("decision", default_choice)

            if is_hq:
                badge_html = '<span class="badge badge-hq">★ Group Headquarters</span>'
            elif known_status == "Closed":
                badge_html = '<span class="badge badge-closed">Already Closed</span>'
            elif known_status == "Closure planned":
                badge_html = '<span class="badge badge-planned">Closure Planned</span>'
            else:
                badge_html = '<span class="badge badge-active">Active</span>'

            saved_tag = f'<span class="badge badge-info">Saved: {current_dec.get("decision")}</span>' if loc_id in loc_decisions else ''

            st.markdown(f"""
            <div class="bright-card">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                    <h4 style="margin:0; color:#0F172A; font-weight:700;">
                        {loc_name} <span style="font-size:13px; color:#64748B;">({loc_id} • {loc_type})</span> {badge_html} {saved_tag}
                    </h4>
                    <span style="font-size:13px; font-weight:700; color:#0D9488; background:#F0FDFA; padding:4px 10px; border-radius:6px;">
                        {line_count} lines ({loc['Currencies']})
                    </span>
                </div>
                <div style="font-size:13px; color:#64748B; margin-top:6px;">
                    Country: <b>{loc.get('Country', '')}</b> | 2026 Status: <b>{known_status}</b> {f'| Known Closure Date: <b>{closure_date}</b>' if closure_date else ''}
                </div>
            </div>
            """, unsafe_allow_html=True)

            col_a, col_b, col_c = st.columns([2, 2, 3])
            with col_a:
                opts = ["Continue", "Close during the year", "Already closed", "Not sure"]
                idx_val = opts.index(current_choice) if current_choice in opts else 0
                decision = st.selectbox(
                    f"Will {loc_name} operate next year?",
                    opts,
                    index=idx_val,
                    key=f"loc_dec_{loc_id}"
                )
            with col_b:
                confirmed_date = st.text_input(
                    "Confirmed / Target Closure Date",
                    value=current_dec.get("confirmed_closure_date") or closure_date or "",
                    key=f"loc_date_{loc_id}",
                    placeholder="YYYY-MM-DD"
                ) if decision in ("Close during the year", "Already closed") else ""
            with col_c:
                notes = st.text_input(
                    "Operational Notes / Transfer Plan",
                    value=current_dec.get("notes", ""),
                    key=f"loc_notes_{loc_id}",
                    placeholder="e.g. Equipment transferred to regional hub; review lease break"
                )

            # Live Site Closure Exposure Preview
            if decision in ("Close during the year", "Already closed"):
                exposure = bi.analyze_site_closure_exposure(df_source, loc_id, confirmed_date or None)
                st.markdown("""
                <div class="bright-card warning">
                    ⚠️ <b>Site Closure Exposure Preview:</b> Stopping this site will ask whether to cancel or transfer lines,
                    and will remove this site from Steps 2–4. Active commitments & shared costs remain flagged for Finance.
                </div>
                """, unsafe_allow_html=True)
                exp_rows = []
                for c_code, buckets in exposure["by_currency"].items():
                    exp_rows.append({
                        "Currency": c_code,
                        "2026 Baseline": f"{buckets['Total_2026_Baseline']:,.2f}",
                        "Committed Past Closure": f"{buckets['Committed_Post_Closure']:,.2f}",
                        "Shared (Stranded Risk)": f"{buckets['Shared_Stranded_Risk']:,.2f}",
                        "Subscriptions (Rebalance)": f"{buckets['Subscription_Reallocation']:,.2f}",
                        "Local Expiring / One-Off": f"{buckets['Local_Expiring_Or_OneOff']:,.2f}",
                    })
                st.dataframe(pd.DataFrame(exp_rows), width="stretch", hide_index=True)

            affected_ids = df_source[df_source["Location ID"] == loc_id]["Budget ID"].tolist()
            btn_lbl = f"Stop / Close {loc_id} & Choose Transfer..." if decision in ("Close during the year", "Already closed") else f"Confirm Location Decision for {loc_id}"
            if st.button(btn_lbl, key=f"btn_save_loc_{loc_id}"):
                if decision in ("Close during the year", "Already closed"):
                    open_closure_dialog(loc_id, loc_name, decision, confirmed_date, notes)
                else:
                    db_store.save_location_decision(
                        dataset_hash, loc_id, decision, None, notes or None,
                        current_owner_id, affected_ids
                    )
                    db_store.clear_location_transfers_for_source(dataset_hash, loc_id)
                    st.success(f"Saved location confirmation for {loc_name} ({len(affected_ids)} linked lines).")
                    st.rerun()

    # -------------------------------------------------------------------------
    # STAGE 2: Confirm Legal Entities
    # -------------------------------------------------------------------------
    elif current_step == "2. Confirm Legal Entities":
        st.subheader("Step 2: Confirm Contracting Legal Entities")
        st.markdown("""
        Verify the contracting legal entity for each **confirmed operating** site's purchases.  
        ⚠️ **Duplicate Licence Protection**: Moving subscription rows to a different legal entity automatically invalidates the affected company subscription group until reconfirmed.
        """)
        _render_location_filter_banner("Legal Entities")

        all_legal_entities = sorted(df_source["Legal Entity Code"].unique())
        entity_name_lookup = dict(zip(df_source["Legal Entity Code"], df_source["Legal Entity"]))

        if effective_owner_lines.empty:
            st.info("No confirmed operating locations to review here yet. Confirm operating sites in Step 1.")
        else:
            entity_groups = effective_owner_lines.groupby(["Location ID", "Location", "Legal Entity Code", "Legal Entity"]).agg(
                Row_Count=("Budget ID", "count"),
                Budget_IDs=("Budget ID", list),
                Planned_Hints=("Planned Legal Entity Code", lambda x: [v for v in x.unique() if str(v).strip()]),
                Sub_Groups=("Subscription Group ID", lambda x: [g for g in x.unique() if str(g).strip()])
            ).reset_index()

            for _, eg in entity_groups.iterrows():
                loc_id = eg["Location ID"]
                loc_name = eg["Location"]
                current_code = eg["Legal Entity Code"]
                current_name = eg["Legal Entity"]
                row_count = eg["Row_Count"]
                bids = eg["Budget_IDs"]
                sub_grps = eg["Sub_Groups"]
                hints = eg["Planned_Hints"]

                saved_ent = entity_decisions.get(bids[0], {}).get("confirmed_entity_code", current_code)
                hint_msg = f" | Planned Transfer Hint in CSV: `{', '.join(hints)}`" if hints else ""

                with st.expander(f"🏢 {loc_name} ({loc_id}) — Source: {current_code} ({current_name}) [{row_count} lines]{hint_msg}", expanded=True):
                    c1, c2 = st.columns([2, 3])
                    with c1:
                        new_entity = st.selectbox(
                            "Confirmed Legal Entity for 2027",
                            all_legal_entities,
                            index=all_legal_entities.index(saved_ent) if saved_ent in all_legal_entities else 0,
                            format_func=lambda code: f"{code} — {entity_name_lookup.get(code, '')}",
                            key=f"entity_sel_{loc_id}_{current_code}"
                        )
                    with c2:
                        ent_note = st.text_input(
                            "Reason / Transfer Reference",
                            value=entity_decisions.get(bids[0], {}).get("notes", ""),
                            key=f"ent_note_{loc_id}_{current_code}",
                            placeholder="e.g. Post-closure transfer to HQ entity FR01"
                        )

                    if new_entity != current_code:
                        st.warning(
                            f"⚠️ **Impact Preview**: Changing {row_count} rows ({', '.join(bids[:4])}{'...' if len(bids) > 4 else ''}) "
                            f"from **{current_code}** to **{new_entity}**. "
                            + (f"Linked subscription group(s) `{', '.join(sub_grps)}` will be invalidated for reconfirmation." if sub_grps else "")
                        )

                    if st.button(f"Confirm Entity for {loc_id} ({current_code})", key=f"btn_ent_{loc_id}_{current_code}"):
                        for bid in bids:
                            row_sub_gid = df_source.loc[df_source["Budget ID"] == bid, "Subscription Group ID"].iloc[0]
                            db_store.save_legal_entity_decision(
                                dataset_hash, bid, loc_id, new_entity, ent_note, current_owner_id,
                                current_code, subscription_group_id=row_sub_gid if str(row_sub_gid).strip() else None
                            )
                        st.success(f"Confirmed legal entity {new_entity} for {row_count} rows.")
                        st.rerun()

    # -------------------------------------------------------------------------
    # STAGE 3: Review Subscriptions (Company Level)
    # -------------------------------------------------------------------------
    elif current_step == "3. Review Subscriptions":
        st.subheader("Step 3: Company-Level Subscription Decisions")
        st.markdown("""
        Enterprise subscriptions (e.g., **Microsoft 365 E3**, **Microsoft Entra ID P1**, **Helix ITSM**, **ShieldPoint**, **Orion DB**)
        are decided **once per company & product**, then allocated across **active operating** sites with zero cent loss.
        """)
        _render_location_filter_banner("Subscriptions")

        if sub_group_validation_issues:
            st.error(f"Found {len(sub_group_validation_issues)} inconsistent subscription group(s) requiring Finance split/review: {sub_group_validation_issues}")

        subs_df = effective_df[effective_df["Subscription Flag"] == "Yes"]
        all_sub_groups = subs_df["Subscription Group ID"].unique()
        owner_sub_groups = subs_df[subs_df["Subscription Decision Owner"] == current_owner_name]["Subscription Group ID"].unique()

        view_mode = st.radio(
            "Subscription Scope",
            [f"My Decision Owner Groups ({len(owner_sub_groups)})", f"All Company Groups ({len(all_sub_groups)})"],
            horizontal=True
        )

        target_groups = owner_sub_groups if "My Decision" in view_mode else all_sub_groups
        persisted_groups = sub_state["groups"]
        persisted_allocs = sub_state["allocations"]

        if len(target_groups) == 0:
            st.info("No subscription groups are currently active for confirmed operating sites in this scope.")

        for gid in target_groups:
            grp_rows = subs_df[subs_df["Subscription Group ID"] == gid]
            first_row = grp_rows.iloc[0]

            prod_name = first_row["Product Name"]
            entity = first_row["Legal Entity Code"]
            entity_name = first_row["Legal Entity"]
            curr = first_row["Currency"]
            metric = first_row.get("Subscription Metric", "User licences")
            period = first_row.get("Price Period", "Month")
            dec_owner = first_row.get("Subscription Decision Owner", "")
            rate_2026 = float(calc_engine.to_decimal(first_row.get("Unit Rate")) or 0)
            default_rate = float(calc_engine.to_decimal(first_row.get("Planning Unit Rate 2027")) or 0)
            source_total_qty = int(pd.to_numeric(grp_rows["Quantity"], errors="coerce").sum())
            assumption_src = first_row.get("Price Assumption Source", "Synthetic demo rate; not a supplier quote")

            saved_dec = persisted_groups.get(gid)
            is_valid = saved_dec.get("is_valid", 1) == 1 if saved_dec else True

            status_pill = (
                '<span class="badge badge-active">✅ Confirmed</span>'
                if (saved_dec and is_valid)
                else ('<span class="badge badge-closed">⚠️ INVALIDATED</span>' if (saved_dec and not is_valid)
                      else '<span class="badge badge-planned">⏳ Pending Decision</span>')
            )

            with st.expander(f"💻 {prod_name} — {entity} ({entity_name}) [{curr}] — {len(grp_rows)} active site(s)", expanded=(not saved_dec or not is_valid)):
                st.markdown(
                    f"**Status**: {status_pill} &nbsp;|&nbsp; **Decision Owner**: `{dec_owner}` &nbsp;|&nbsp; "
                    f"**Rate Benchmark**: `{rate_2026:,.2f} -> {default_rate:,.2f} {curr}/{period}` *({assumption_src})*",
                    unsafe_allow_html=True
                )

                if not is_valid:
                    st.error(f"⚠️ {saved_dec.get('invalidation_reason', 'Upstream entity or site change invalidated this group. Please reconfirm.')}")

                q1, q2, q3, q4 = st.columns(4)
                with q1:
                    opts = ["Yes", "No", "Not sure"]
                    cur_yn = saved_dec["decision"] if saved_dec else "Yes"
                    sub_decision = st.selectbox("Still used & required in 2027?", opts, index=opts.index(cur_yn) if cur_yn in opts else 0, key=f"sub_yn_{gid}")
                with q2:
                    current_q_val = saved_dec["confirmed_quantity"] if (saved_dec and saved_dec.get("confirmed_quantity") is not None) else source_total_qty
                    confirmed_qty = st.number_input(f"Company {metric}", min_value=0, value=int(current_q_val), step=1, key=f"sub_qty_{gid}") if sub_decision == "Yes" else 0
                with q3:
                    unit_rate = st.number_input(f"Planning Unit Rate ({curr} / {period})", min_value=0.0, value=float(saved_dec["planning_unit_rate"] if saved_dec else default_rate), step=0.01, format="%.2f", key=f"sub_rate_{gid}")
                with q4:
                    planning_months = st.number_input("Planning Months (Full Months)", min_value=1, max_value=12, value=int(saved_dec["planning_months"] if saved_dec else 12), step=1, key=f"sub_months_{gid}")

                if sub_decision == "Yes":
                    calc_total = calc_engine.calculate_subscription_group_total(confirmed_qty, unit_rate, period, planning_months)
                    formula_txt = (
                        f"{confirmed_qty:,} × {unit_rate:,.2f} {curr} × {planning_months} mo"
                        if period.lower().startswith("month")
                        else f"{confirmed_qty:,} × {unit_rate:,.2f} {curr}/yr × ({planning_months}/12)"
                    )
                    st.markdown(f"""
                    <div class="formula-callout">
                        💰 <b>Company Group Total (2027):</b> <code>{formula_txt} = {calc_total:,.2f} {curr}</code>
                        <br><span style="font-size:12px; color:#047857;">Editable demo assumption (12-month full-calendar basis). Mid-month proration requires Finance policy.</span>
                    </div>
                    """, unsafe_allow_html=True)
                elif sub_decision == "No":
                    calc_total = Decimal("0.00")
                    contract_st = first_row.get("Contract Status", "Expiring")
                    st.warning(f"Decision 'No': Proposed renewal removed (Contract status: {contract_st}). Any non-cancellable commitments remain flagged for Finance.")
                else:
                    calc_total = None
                    st.warning("Decision 'Not sure': Retained as an Open Question so you can proceed with the rest of your review.")

                # Allocation Table & Weights across active linked sites
                st.markdown("##### 📍 Location Allocation Weights (Zero-Cent-Loss Largest Remainder)")
                loc_weights = {}
                alloc_cols = st.columns(min(len(grp_rows), 4))
                for c_idx, (_, r_row) in enumerate(grp_rows.iterrows()):
                    bid = r_row["Budget ID"]
                    loc_id_r = r_row["Location ID"]
                    loc_name = r_row["Location"]
                    site_dec = loc_decisions.get(loc_id_r, {}).get("decision", r_row.get("Site Status", "Active"))

                    orig_qty = float(calc_engine.to_decimal(r_row.get("Quantity")) or 0)
                    saved_w = persisted_allocs.get(bid, {}).get("allocation_weight")
                    default_w = float(saved_w) if saved_w is not None else orig_qty

                    with alloc_cols[c_idx % len(alloc_cols)]:
                        loc_weights[bid] = st.number_input(
                            f"{loc_name[:22]}",
                            min_value=0.0,
                            value=float(default_w),
                            step=1.0,
                            key=f"weight_{gid}_{bid}",
                            help=f"Weight for {loc_name} ({bid}). Site status: {site_dec}"
                        )

                if sub_decision == "Yes" and calc_total is not None and calc_total > 0:
                    try:
                        allocated_dict = calc_engine.allocate_subscription_total(calc_total, loc_weights)
                        alloc_summary = []
                        total_w = sum(loc_weights.values())
                        for bid, amt in allocated_dict.items():
                            r_match = grp_rows[grp_rows["Budget ID"] == bid].iloc[0]
                            pct = (loc_weights[bid] / total_w) * 100 if total_w > 0 else 0
                            alloc_summary.append({
                                "Budget ID": bid,
                                "Location": r_match["Location"],
                                "2026 Qty": r_match["Quantity"],
                                "Confirmed Weight": f"{loc_weights[bid]:.1f}",
                                "Allocation %": f"{pct:.2f}%",
                                f"Allocated 2027 ({curr})": f"{amt:,.2f}"
                            })
                        st.dataframe(pd.DataFrame(alloc_summary), width="stretch", hide_index=True)
                    except ValueError as e:
                        st.error(f"⚠️ Allocation paused: {str(e)} Enter at least one positive allocation weight.")
                        allocated_dict = {}
                else:
                    allocated_dict = {r["Budget ID"]: Decimal("0.00") for _, r in grp_rows.iterrows()}

                can_save = (sub_decision != "Yes") or (len(allocated_dict) == len(grp_rows)) or (calc_total == Decimal("0.00"))
                if st.button(f"Confirm Subscription Group {gid}", key=f"btn_sub_{gid}", disabled=not can_save):
                    db_store.save_subscription_group_decision(
                        dataset_hash=dataset_hash,
                        group_id=gid,
                        decision=sub_decision,
                        confirmed_quantity=confirmed_qty if sub_decision == "Yes" else 0,
                        planning_unit_rate=float(unit_rate),
                        price_period=period,
                        planning_months=int(planning_months),
                        calculated_total=float(calc_total) if calc_total is not None else None,
                        decision_owner_id=current_owner_name,
                        currency=curr,
                        allocations={k: float(v) for k, v in allocated_dict.items()},
                        weights=loc_weights
                    )
                    st.success(f"Confirmed company subscription {gid}!")
                    st.rerun()

    # -------------------------------------------------------------------------
    # STAGE 4: Contractors, Recurring Services & One-Off Purchases
    # -------------------------------------------------------------------------
    elif current_step == "4. Contractors & Services":
        st.subheader("Step 4: Contractors, Recurring Services & One-Off Purchases")
        st.markdown("""
        Review non-subscription contracts for **confirmed operating sites** with **2026 run-rate diagnostics**:
        - **Contractors**: `People × Daily Rate × Confirmed Working Billable Days` (never calendar days).
        - **Recurring Services**: Watch for **partial-year 2026 starts** (<12 months) that annualize to 12 months in 2027.
        - **One-Off Purchases**: Hardware batches, projects & training are **never auto-carried forward** unless explicitly re-approved.
        """)
        _render_location_filter_banner("Contractors & Services")

        non_sub_rows = effective_owner_lines[effective_owner_lines["Subscription Flag"] != "Yes"]
        if non_sub_rows.empty:
            st.info("No active non-subscription lines to review here yet. Confirm operating sites in Step 1.")
        review_view = st.radio("Group lines by:", ["By Cost Category", "By Location"], horizontal=True, key="step4_view_mode")
        group_col = "Cost Category" if review_view == "By Cost Category" else "Location"

        grouped = non_sub_rows.groupby(group_col)

        for g_name, g_df in grouped:
            curr_summary = g_df.groupby("Currency")["Budget ID"].count().to_dict()
            curr_str = ", ".join([f"{count} lines ({c})" for c, count in curr_summary.items()])
            reviewed_in_grp = sum(1 for bid in g_df["Budget ID"] if bid in row_decisions)

            with st.expander(f"📁 {g_name} — {reviewed_in_grp}/{len(g_df)} reviewed [{curr_str}]"):
                # Safe Batch Confirm: Only for Recurring / Contractor lines using exact calc_engine formulas;
                # One-offs are intentionally skipped in batch carry-forward to prevent Zombie Spend!
                recurring_or_con_unreviewed = [
                    r for _, r in g_df.iterrows()
                    if r["Budget ID"] not in row_decisions and r["Calculation Rule ID"] != "ONE_OFF_REVIEW"
                ]
                one_off_count = sum(1 for _, r in g_df.iterrows() if r["Calculation Rule ID"] == "ONE_OFF_REVIEW")

                bcol1, bcol2 = st.columns([3, 4])
                with bcol1:
                    if st.button(
                        f"⚡ Batch Confirm {len(recurring_or_con_unreviewed)} Recurring/Contractor Lines in {g_name}",
                        key=f"batch_{g_name}",
                        disabled=(len(recurring_or_con_unreviewed) == 0)
                    ):
                        for r in recurring_or_con_unreviewed:
                            bid = r["Budget ID"]
                            rule_id = r["Calculation Rule ID"]
                            qty_d = calc_engine.to_decimal(r.get("Quantity")) or Decimal("1")
                            rate_d = calc_engine.to_decimal(r.get("Unit Rate")) or Decimal("0")
                            r_basis = r.get("Rate Basis", "Per unit per month")

                            if rule_id == "CONTRACTOR_DAYS":
                                days_or_m = calc_engine.to_decimal(r.get("Billable Days 2026")) or Decimal("200")
                                amt_d = calc_engine.calculate_contractor_amount(qty_d, rate_d, days_or_m)
                            else:
                                # Default recurring service to 12 months for full-year 2027 unless expired
                                days_or_m = Decimal("12")
                                amt_d = calc_engine.calculate_service_term_amount(qty_d, rate_d, r_basis, days_or_m)

                            db_store.save_row_decision(
                                dataset_hash, bid, current_owner_id, "Continue",
                                confirmed_quantity=float(qty_d),
                                confirmed_rate=float(rate_d),
                                confirmed_days_or_months=float(days_or_m),
                                confirmed_amount=float(amt_d),
                                review_status="Confirmed",
                                owner_comment="Batch confirmed via calc_engine (one-offs excluded)"
                            )
                        st.success(f"Batch confirmed {len(recurring_or_con_unreviewed)} lines in {g_name}!")
                        st.rerun()
                with bcol2:
                    if one_off_count > 0:
                        st.caption(f"🛡️ {one_off_count} One-Off purchase(s) in this group are excluded from batch carry-forward to prevent zombie budget bloat.")

                st.markdown("---")

                for _, r in g_df.iterrows():
                    bid = r["Budget ID"]
                    desc = r["Description"]
                    supplier = r["Supplier"]
                    cat = r["Cost Category"]
                    rule_id = r["Calculation Rule ID"]
                    currency = r["Currency"]
                    r_basis = r.get("Rate Basis", "Per purchase")
                    opex_capex = r.get("OPEX CAPEX", "OPEX")
                    scope = r.get("Service Scope", "Local")
                    contract_end = r.get("Contract End Date", "")
                    auto_ren = r.get("Auto Renewal", "No")
                    notice_d = r.get("Notice Period Days", "0")

                    b26 = float(calc_engine.to_decimal(r.get("Budget Amount 2026")) or 0)
                    f26 = float(calc_engine.to_decimal(r.get("Forecast Amount 2026")) or 0)
                    ytd26 = float(calc_engine.to_decimal(r.get("Actual YTD Sep 2026")) or 0)
                    var26_pct = ((f26 - b26) / b26 * 100) if b26 > 0 else 0.0

                    saved_row = row_decisions.get(bid, {})
                    is_contractor = (rule_id == "CONTRACTOR_DAYS")
                    is_one_off = (rule_id == "ONE_OFF_REVIEW")

                    status_badge = "✅ Saved" if bid in row_decisions else "⏳ Pending"
                    var_badge = f" 🔴 Forecast +{var26_pct:.1f}% vs Budget" if var26_pct > 3.0 else ""
                    auto_badge = f" ⚠️ Auto-Renew ({notice_d}d notice)" if auto_ren == "Yes" else ""

                    st.markdown(
                        f"**{bid}** ({status_badge}) — *{desc}*  \n"
                        f"`{supplier}` • `{opex_capex}` • Scope: `{scope}` • Ends: `{contract_end or 'N/A'}`{auto_badge}{var_badge}  \n"
                        f"<span style='font-size:12.5px; color:#475569;'>2026 Budget: <b>{b26:,.2f} {currency}</b> | "
                        f"Actual YTD Sep: <b>{ytd26:,.2f}</b> | Forecast 2026: <b>{f26:,.2f}</b></span>",
                        unsafe_allow_html=True
                    )

                    rc1, rc2, rc3, rc4 = st.columns([2, 2, 2, 2])
                    with rc1:
                        opts = ["Continue", "Extend", "End", "Replace", "Not sure"] if not is_one_off else ["End", "Continue", "Not sure"]
                        default_dec = "End" if is_one_off else "Continue"
                        cur_dec = saved_row.get("decision", default_dec)
                        dec = st.selectbox(
                            "2027 Decision" if not is_one_off else "Repeat in 2027? (One-Off)",
                            opts,
                            index=opts.index(cur_dec) if cur_dec in opts else 0,
                            key=f"dec_{bid}"
                        )
                    with rc2:
                        default_q = float(calc_engine.to_decimal(r.get("Quantity")) or 1)
                        cur_qty = saved_row.get("confirmed_quantity") if saved_row.get("confirmed_quantity") is not None else default_q
                        q_val = st.number_input("People / Qty", min_value=0.0, value=float(cur_qty), step=1.0, key=f"qty_{bid}") if dec != "End" else 0.0
                    with rc3:
                        default_rate = float(calc_engine.to_decimal(r.get("Unit Rate")) or 0)
                        cur_rate = saved_row.get("confirmed_rate") if saved_row.get("confirmed_rate") is not None else default_rate
                        rate_val = st.number_input(f"Rate ({r_basis})", min_value=0.0, value=float(cur_rate), step=1.0, key=f"rate_{bid}")
                    with rc4:
                        if is_contractor:
                            default_days = float(calc_engine.to_decimal(r.get("Billable Days 2026")) or 200)
                            cur_days = saved_row.get("confirmed_days_or_months") if saved_row.get("confirmed_days_or_months") is not None else default_days
                            days_val = st.number_input(
                                "Billable Working Days",
                                min_value=0.0,
                                max_value=260.0,
                                value=float(cur_days),
                                step=1.0,
                                key=f"days_{bid}",
                                help="Working days only (~165–220/yr). Never multiply by 365 calendar days."
                            )
                        elif is_one_off:
                            days_val = None
                            st.caption("One-off purchase (never annualized)")
                        else:
                            default_m = float(calc_engine.to_decimal(r.get("Months Budgeted 2026")) or 12)
                            cur_m = saved_row.get("confirmed_days_or_months") if saved_row.get("confirmed_days_or_months") is not None else 12.0
                            days_val = st.number_input("Months in 2027", min_value=1.0, max_value=12.0, value=float(cur_m), step=1.0, key=f"months_{bid}")
                            if default_m < 12:
                                st.caption(f"📈 Budgeted {int(default_m)}m in 2026")

                    if dec == "End":
                        computed_amt = Decimal("0.00")
                    elif dec == "Not sure":
                        computed_amt = None
                    else:
                        if is_contractor:
                            computed_amt = calc_engine.calculate_contractor_amount(q_val, rate_val, days_val)
                        elif is_one_off:
                            computed_amt = calc_engine.calculate_one_off_amount(q_val, rate_val)
                        else:
                            computed_amt = calc_engine.calculate_service_term_amount(q_val, rate_val, r_basis, days_val or 12)

                    if dec == "Replace" and is_contractor:
                        st.info("💡 Replacing this contractor may require adding a new role/supplier line in **Step 5: Add New Needs**.")

                    amt_display = f"{computed_amt:,.2f} {currency}" if computed_amt is not None else "Unresolved (Pending confirmation)"
                    delta_vs_26 = (float(computed_amt) - b26) if computed_amt is not None else None
                    delta_str = f" ({delta_vs_26:+,.2f} vs 2026 Budget)" if delta_vs_26 is not None else ""
                    st.markdown(f"**Proposed 2027 Amount**: `{amt_display}`{delta_str}")

                    comment = st.text_input("Review Comment / Justification", value=saved_row.get("owner_comment", ""), key=f"comm_{bid}")

                    if st.button(f"Save {bid}", key=f"btn_save_row_{bid}"):
                        db_store.save_row_decision(
                            dataset_hash=dataset_hash,
                            budget_id=bid,
                            owner_id=current_owner_id,
                            decision=dec,
                            confirmed_quantity=q_val,
                            confirmed_rate=rate_val,
                            confirmed_days_or_months=days_val,
                            confirmed_amount=float(computed_amt) if computed_amt is not None else None,
                            review_status="Confirmed" if dec != "Not sure" else "Flagged for review",
                            owner_comment=comment
                        )
                        st.success(f"Saved decision for {bid}!")
                        st.rerun()
                    st.markdown("<hr style='margin: 10px 0;'>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # STAGE 5: Add New Needs
    # -------------------------------------------------------------------------
    elif current_step == "5. Add New Needs":
        st.subheader("Step 5: Propose a New 2027 Requirement")
        st.markdown("""
        Add new software, cloud capacity, hardware, or replacement contractors for 2027.  
        Our **TF-IDF + Logistic Regression** classifier suggests the Cost Category from your vendor & description—and flags uncertain boundary cases for manual verification.
        """)

        n1, n2 = st.columns(2)
        with n1:
            new_supplier = st.text_input("Supplier / Vendor Name", placeholder="e.g. CrowdStrike, AWS, Dell, Snowflake", key="nn_sup")
            new_desc = st.text_input("Purchase Description", placeholder="e.g. Falcon Complete endpoint protection annual subscription", key="nn_desc")
            new_location = st.selectbox("Operating Location", sorted(df_source["Location"].unique()), key="nn_loc")
            loc_row = df_source[df_source["Location"] == new_location].iloc[0]
            new_loc_id = loc_row["Location ID"]
            new_entity = loc_row["Legal Entity Code"]
            st.caption(f"Mapped Entity: `{new_entity}` ({loc_row['Legal Entity']})")
        with n2:
            new_curr = st.selectbox("Currency", sorted(df_source["Currency"].unique()), index=0, key="nn_curr")
            new_qty = st.number_input("Quantity", min_value=0.0, value=1.0, step=1.0, key="nn_qty")
            new_rate = st.number_input("Unit Rate", min_value=0.0, value=150.0, step=10.0, key="nn_rate")
            new_basis = st.selectbox("Rate Basis", ["Per purchase", "Per unit per month", "Per unit per year", "Per person per day"], key="nn_basis")
            new_periods = st.number_input(
                "Months or Billable Days (if recurring/daily)",
                min_value=1.0,
                max_value=260.0,
                value=12.0 if "month" in new_basis.lower() else (200.0 if "day" in new_basis.lower() else 1.0),
                step=1.0,
                key="nn_periods"
            )
            new_capex = st.selectbox("Accounting Nature", ["OPEX", "CAPEX"], key="nn_capex")

        # Live ML Suggestion (updates interactively as user types!)
        suggested_cat = "Software licences"
        if new_supplier.strip() and new_desc.strip():
            ml_res = ml_service.suggest(new_supplier, new_desc)
            suggested_cat = ml_res["suggested_category"]
            conf_pct = ml_res["confidence"] * 100
            cand_str = " • ".join([f"{c} ({p*100:.0f}%)" for c, p in ml_res["top_candidates"]])

            box_style = "background:#FFFBEB; border:1px solid #FDE68A; border-left:5px solid #F59E0B;" if ml_res["is_uncertain"] else "background:#F0FDF4; border:1px solid #86EFAC; border-left:5px solid #10B981;"
            st.markdown(f"""
            <div style="{box_style} padding:12px 18px; border-radius:8px; margin:10px 0;">
                🤖 <b>AI Suggested Category:</b> <span style="font-size:16px; font-weight:700;">{suggested_cat}</span>
                &nbsp;|&nbsp; Score: <b>{conf_pct:.1f}%</b> ({ml_res['method']})<br>
                <span style="font-size:12.5px; color:#475569;">Top Candidates: {cand_str} | Rule Baseline: <code>{ml_res['baseline_suggestion']}</code></span>
                {f'<br>⚠️ <b>Uncertain / Boundary Case:</b> Please verify and select the appropriate category below.' if ml_res['is_uncertain'] else ''}
            </div>
            """, unsafe_allow_html=True)
            st.progress(min(float(ml_res["confidence"]), 1.0))

        all_cats = sorted(df_source["Cost Category"].unique())
        cat_default_idx = all_cats.index(suggested_cat) if suggested_cat in all_cats else 0
        confirmed_cat = st.selectbox("Confirm or Override Cost Category", all_cats, index=cat_default_idx, key="nn_cat")

        # Exact Decimal amount preview
        if "day" in new_basis.lower():
            preview_amt = calc_engine.calculate_contractor_amount(new_qty, new_rate, new_periods)
        elif "month" in new_basis.lower() or "year" in new_basis.lower():
            preview_amt = calc_engine.calculate_service_term_amount(new_qty, new_rate, new_basis, new_periods)
        else:
            preview_amt = calc_engine.calculate_one_off_amount(new_qty, new_rate)

        st.info(f"💰 **Calculated 2027 Proposal Total**: `{preview_amt:,.2f} {new_curr}` ({new_capex})")

        if st.button("➕ Submit New Requirement", type="primary", key="nn_submit"):
            if not new_supplier.strip() or not new_desc.strip():
                st.error("Please enter both a Supplier and a Purchase Description.")
            else:
                new_id = db_store.save_new_need(dataset_hash, {
                    "owner_id": current_owner_id,
                    "location_id": new_loc_id,
                    "legal_entity_code": new_entity,
                    "supplier": new_supplier.strip(),
                    "description": new_desc.strip(),
                    "cost_category": confirmed_cat,
                    "opex_capex": new_capex,
                    "currency": new_curr,
                    "quantity": float(new_qty),
                    "unit_rate": float(new_rate),
                    "rate_basis": new_basis,
                    "amount": float(preview_amt)
                })
                st.success(f"Added new budget requirement **{new_id}** for {preview_amt:,.2f} {new_curr}!")
                st.rerun()

        if new_needs:
            st.markdown("##### 📋 Your Proposed New 2027 Requirements")
            st.dataframe(
                pd.DataFrame(new_needs)[["new_budget_id", "supplier", "description", "cost_category", "opex_capex", "amount", "currency", "created_at"]],
                width="stretch",
                hide_index=True
            )


# ==============================================================================
# TAB 2: FP&A RISK RADAR & BUDGET BRIDGE (ADVANCED CORPORATE INTELLIGENCE)
# ==============================================================================
with tab_fpa:
    st.subheader("🛡️ Corporate FP&A Risk Radar & 2026 → 2027 Budget Bridge")
    st.markdown("""
    Built directly around the **5 biggest bottlenecks departments face during annual budgeting**:
    auto-renewal notice traps, stranded shared costs on closing sites, 2026 forecast drift, partial-year annualizations, and one-off zombie spend.
    """)

    fpa_scope = st.radio("Diagnostics Scope", [f"Current Owner ({current_owner_name})", "Entire Multinational Company (900 lines)"], horizontal=True)
    scope_owner_id = current_owner_id if "Current Owner" in fpa_scope else "ALL"

    scoped_risks = risk_df_all if scope_owner_id == "ALL" else risk_df_all[risk_df_all["Budget Owner ID"] == current_owner_id]

    # Risk KPI Summary
    crit_cnt = len(scoped_risks[scoped_risks["Severity"] == "Critical"]) if not scoped_risks.empty else 0
    high_cnt = len(scoped_risks[scoped_risks["Severity"] == "High"]) if not scoped_risks.empty else 0
    med_cnt = len(scoped_risks[scoped_risks["Severity"] == "Medium"]) if not scoped_risks.empty else 0
    oneoff_cnt = len(df_source[df_source["Spend Type"] == "One-off"]) if scope_owner_id == "ALL" else len(owner_lines[owner_lines["Spend Type"] == "One-off"])

    r1, r2, r3, r4 = st.columns(4)
    with r1:
        st.markdown(f'<div class="bright-kpi-card rose-top"><div class="kpi-title">Critical Notice / Closure Traps</div><div class="kpi-value">{crit_cnt}</div><div class="kpi-subtitle">Auto-renewal cutoffs & active lock-in</div></div>', unsafe_allow_html=True)
    with r2:
        st.markdown(f'<div class="bright-kpi-card amber-top"><div class="kpi-title">High Stranded / Shared Risks</div><div class="kpi-value">{high_cnt}</div><div class="kpi-subtitle">Shared services on closing sites</div></div>', unsafe_allow_html=True)
    with r3:
        st.markdown(f'<div class="bright-kpi-card blue-top"><div class="kpi-title">Run-Rate & Annualization</div><div class="kpi-value">{med_cnt}</div><div class="kpi-subtitle">2026 overruns & <12m jumps</div></div>', unsafe_allow_html=True)
    with r4:
        st.markdown(f'<div class="bright-kpi-card teal-top"><div class="kpi-title">One-Off Zombie Guards</div><div class="kpi-value">{oneoff_cnt}</div><div class="kpi-subtitle">Non-recurring lines guarded</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Risk Radar Filter & Table
    st.markdown("#### 1. Actionable Contract & Run-Rate Risk Radar")
    if not scoped_risks.empty:
        sev_filter = st.multiselect(
            "Filter by Severity",
            ["Critical", "High", "Medium", "Low"],
            default=["Critical", "High", "Medium"]
        )
        filtered_risks = scoped_risks[scoped_risks["Severity"].isin(sev_filter)] if sev_filter else scoped_risks
        st.dataframe(
            filtered_risks[[
                "Severity", "Budget ID", "Budget Owner", "Location", "Supplier",
                "Currency", "Budget 2026", "Forecast 2026", "Variance %",
                "Auto Renewal", "Notice Deadline", "Commitment Tier", "Risk Signals"
            ]],
            width="stretch",
            hide_index=True
        )
    else:
        st.success("No contract or run-rate risk signals detected in this scope.")

    st.markdown("---")
    st.markdown("#### 2. Currency-Separated 2026 → 2027 Budget Bridge & Target Envelope")
    st.caption("Amounts are strictly isolated by currency. Subscription group totals and allocated lines are never double-counted.")

    bridge_df = bi.compute_currency_separated_bridge(
        df_source, sub_state, row_decisions, all_new_needs, owner_id=scope_owner_id
    )

    target_delta_pct = st.slider(
        "Optional Top-Down Target Guideline (% vs 2026 Budget, illustrative comparison only)",
        min_value=-15.0,
        max_value=15.0,
        value=0.0,
        step=0.5,
        help="Compare projected bottom-up 2027 spend against an illustrative top-down percentage envelope per currency."
    )

    if not bridge_df.empty:
        bridge_display = bridge_df.copy()
        bridge_display["Target Envelope (2027)"] = (bridge_display["Budget 2026"] * (1.0 + target_delta_pct / 100.0)).round(2)
        bridge_display["Gap vs Target"] = (bridge_display["Projected Total 2027 (Incl. Pending)"] - bridge_display["Target Envelope (2027)"]).round(2)
        st.dataframe(bridge_display, width="stretch", hide_index=True)

        # Visual Currency Comparison Chart
        chart_melt = bridge_display.melt(
            id_vars=["Currency"],
            value_vars=["Budget 2026", "Forecast 2026", "Confirmed + New 2027", "Pending Review (2026 Hold)"],
            var_name="Metric",
            value_name="Amount"
        )
        sel_chart_curr = st.selectbox("Inspect Waterfall / Bridge Chart for Currency", sorted(bridge_display["Currency"].unique()), key="bridge_curr_sel")
        c_sub = chart_melt[chart_melt["Currency"] == sel_chart_curr]
        bridge_chart = alt.Chart(c_sub).mark_bar(cornerRadius=6).encode(
            x=alt.X("Metric:N", sort=["Budget 2026", "Forecast 2026", "Confirmed + New 2027", "Pending Review (2026 Hold)"], title=""),
            y=alt.Y("Amount:Q", title=f"Amount ({sel_chart_curr})"),
            color=alt.Color("Metric:N", scale=alt.Scale(range=["#64748B", "#0284C7", "#10B981", "#F59E0B"])),
            tooltip=["Metric", alt.Tooltip("Amount:Q", format=",.2f")]
        ).properties(height=280)
        st.altair_chart(bridge_chart, width="stretch")

    # Optional Explicitly-Labelled Illustrative Demo FX Consolidation
    with st.expander("🌍 Illustrative Group Consolidation Simulator (Demo FX to EUR — Reference Only)"):
        st.markdown("""
        <div class="bright-card info">
            ℹ️ <b>Methodological Disclaimer:</b> Primary reports never mix currencies. This optional panel applies
            editable <b>synthetic demo FX rates</b> solely to illustrate how corporate FP&A translates multi-currency
            budgets into EUR group reporting. These are not live market or statutory accounting FX rates.
        </div>
        """, unsafe_allow_html=True)
        consol = bi.compute_illustrative_eur_consolidation(bridge_df)
        if consol["totals"]:
            t = consol["totals"]
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("2026 Budget (Demo EUR eq.)", f"€{t['Budget_2026_EUR']:,.2f}")
            c2.metric("2026 Forecast (Demo EUR eq.)", f"€{t['Forecast_2026_EUR']:,.2f}")
            c3.metric("Confirmed + New 2027 (Demo EUR eq.)", f"€{t['Confirmed_New_2027_EUR']:,.2f}")
            c4.metric("Projected Total 2027 (Demo EUR eq.)", f"€{t['Projected_2027_EUR']:,.2f}")
            st.dataframe(consol["detail"], width="stretch", hide_index=True)


# ==============================================================================
# TAB 3: VIEW ALL LINES & SEARCH FILTERS
# ==============================================================================
with tab_table:
    st.subheader("🔍 Full Budget Explorer & Spend Analytics")
    st.markdown("Inspect every original line, filter by owner, site, legal entity, supplier, product, or cost category, and analyze 2026 spend distribution.")

    filter_scope = st.radio("Display Scope", ["My Assigned Lines", "All Multinational Demo Lines (900)"], horizontal=True, key="tab3_scope")
    df_display = owner_lines if "My Assigned" in filter_scope else df_source

    f1, f2, f3, f4, f5, f6 = st.columns(6)
    with f1:
        own_filter = st.multiselect("Owner", sorted(df_display["Budget Owner"].unique()))
    with f2:
        loc_filter = st.multiselect("Location", sorted(df_display["Location"].unique()))
    with f3:
        ent_filter = st.multiselect("Entity", sorted(df_display["Legal Entity Code"].unique()))
    with f4:
        sup_filter = st.multiselect("Supplier", sorted(df_display["Supplier"].unique()))
    with f5:
        cat_filter = st.multiselect("Category", sorted(df_display["Cost Category"].unique()))
    with f6:
        curr_filter = st.multiselect("Currency", sorted(df_display["Currency"].unique()))

    search_query = st.text_input("Search by Budget ID, Product Name, or Description", placeholder="e.g. M365, Entra, Lyon, EXT-0014")

    filtered_df = df_display.copy()
    if own_filter:
        filtered_df = filtered_df[filtered_df["Budget Owner"].isin(own_filter)]
    if loc_filter:
        filtered_df = filtered_df[filtered_df["Location"].isin(loc_filter)]
    if ent_filter:
        filtered_df = filtered_df[filtered_df["Legal Entity Code"].isin(ent_filter)]
    if sup_filter:
        filtered_df = filtered_df[filtered_df["Supplier"].isin(sup_filter)]
    if cat_filter:
        filtered_df = filtered_df[filtered_df["Cost Category"].isin(cat_filter)]
    if curr_filter:
        filtered_df = filtered_df[filtered_df["Currency"].isin(curr_filter)]
    if search_query:
        q = search_query.lower()
        filtered_df = filtered_df[
            filtered_df["Budget ID"].str.lower().str.contains(q) |
            filtered_df["Product Name"].str.lower().str.contains(q) |
            filtered_df["Supplier"].str.lower().str.contains(q) |
            filtered_df["Description"].str.lower().str.contains(q)
        ]

    # Spend chart per selected currency
    if not filtered_df.empty:
        avail_currs = sorted(filtered_df["Currency"].unique())
        chart_curr = st.selectbox("Select Currency for Category & IT Tower Breakdown", avail_currs, index=0, key="tab3_chart_curr")
        chart_df = filtered_df[filtered_df["Currency"] == chart_curr].copy()
        chart_df["Budget Amount 2026"] = pd.to_numeric(chart_df["Budget Amount 2026"], errors="coerce").fillna(0)

        ch1, ch2 = st.columns(2)
        with ch1:
            cat_agg = chart_df.groupby("Cost Category")["Budget Amount 2026"].sum().reset_index()
            c_cat = alt.Chart(cat_agg).mark_bar(cornerRadius=6, color="#0284C7").encode(
                x=alt.X("Budget Amount 2026:Q", title=f"2026 Budget ({chart_curr})"),
                y=alt.Y("Cost Category:N", sort="-x", title=""),
                tooltip=["Cost Category", alt.Tooltip("Budget Amount 2026:Q", format=",.2f")]
            ).properties(title=f"Spend by Cost Category ({chart_curr})", height=260)
            st.altair_chart(c_cat, width="stretch")
        with ch2:
            tower_agg = chart_df.groupby("IT Tower")["Budget Amount 2026"].sum().reset_index()
            c_twr = alt.Chart(tower_agg).mark_bar(cornerRadius=6, color="#0D9488").encode(
                x=alt.X("Budget Amount 2026:Q", title=f"2026 Budget ({chart_curr})"),
                y=alt.Y("IT Tower:N", sort="-x", title=""),
                tooltip=["IT Tower", alt.Tooltip("Budget Amount 2026:Q", format=",.2f")]
            ).properties(title=f"Spend by IT Tower ({chart_curr})", height=260)
            st.altair_chart(c_twr, width="stretch")

    st.markdown(f"**Showing {len(filtered_df)} of {len(df_display)} lines**")
    key_cols = [
        "Budget ID", "Budget Owner", "Location", "Headquarters Flag", "Legal Entity Code",
        "Supplier", "Product Name", "Cost Category", "Description", "OPEX CAPEX",
        "Quantity", "Unit Rate", "Currency", "Budget Amount 2026", "Forecast Amount 2026",
        "Calculation Rule ID", "Subscription Flag"
    ]
    st.dataframe(filtered_df[key_cols], width="stretch", hide_index=True)


# ==============================================================================
# TAB 4: MACHINE LEARNING BENCHMARK
# ==============================================================================
with tab_ml_eval:
    st.subheader("🤖 Supervised Machine Learning Evaluation & Model Card")
    st.markdown("""
    **Research Question**: *Can a supervised text-classification model (TF-IDF + Logistic Regression) suggest cost categories for new purchases more accurately than simple keyword-based rules?*  
    Inputs are strictly restricted to `Supplier` and `Description` (no target leakage from category codes or rule IDs).
    """)

    if st.button("▶️ Run Reproducible ML Evaluation Benchmark", type="primary"):
        with st.spinner("Evaluating TF-IDF + Logistic Regression vs Keyword Baseline..."):
            st.session_state["ml_eval_cache"] = run_full_ml_evaluation(default_csv)

    eval_data = st.session_state.get("ml_eval_cache")
    if eval_data:
        r_split = eval_data["random_split"]
        g_split = eval_data["grouped_split"]
        f_split = eval_data["authored_fixtures"]

        ev1, ev2, ev3 = st.columns(3)
        with ev1:
            st.markdown(f"""
            <div class="bright-kpi-card teal-top">
                <div class="kpi-title">Random 80/20 Split ML</div>
                <div class="kpi-value">{r_split['ml_accuracy']*100:.1f}% <span style="font-size:14px;color:#64748B;">F1: {r_split['ml_macro_f1']:.3f}</span></div>
                <div class="kpi-subtitle">Keyword Baseline: {r_split['baseline_accuracy']*100:.1f}%<br><i>Overstated due to repeated templates</i></div>
            </div>
            """, unsafe_allow_html=True)
        with ev2:
            st.markdown(f"""
            <div class="bright-kpi-card blue-top">
                <div class="kpi-title">Location-Grouped Split ML</div>
                <div class="kpi-value">{g_split['ml_accuracy']*100:.1f}% <span style="font-size:14px;color:#64748B;">F1: {g_split['ml_macro_f1']:.3f}</span></div>
                <div class="kpi-subtitle">Held-out regional locations<br>Evaluates cross-site template transfer</div>
            </div>
            """, unsafe_allow_html=True)
        with ev3:
            diff_pp = (f_split["ml_accuracy"] - f_split["baseline_accuracy"]) * 100
            st.markdown(f"""
            <div class="bright-kpi-card purple-top">
                <div class="kpi-title">Novel Real-World Cases (Authored)</div>
                <div class="kpi-value">{f_split['ml_accuracy']*100:.1f}%</div>
                <div class="kpi-subtitle">Keyword Baseline: <b>{f_split['baseline_accuracy']*100:.1f}%</b><br><b>{diff_pp:+.1f} percentage points</b></div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("#### 15 Authored Real-World Procurement Fixtures (Unseen Suppliers & Phrasings)")
        st.caption("Clearly labelled as authored demo test fixtures (not independently audited accounting labels).")
        fixture_df = pd.DataFrame(f_split["results"])
        fixture_df["Status"] = fixture_df["ml_match"].apply(lambda x: "✅ Match" if x else "❌ Error")
        st.dataframe(
            fixture_df[["supplier", "description", "expected", "ml_prediction", "baseline_prediction", "Status"]],
            width="stretch",
            hide_index=True
        )

        col_m1, col_m2 = st.columns(2)
        with col_m1:
            st.markdown("#### Per-Category Performance (Grouped Split)")
            rep = g_split["per_category_report"]
            cat_rows = [
                {
                    "Cost Category": k,
                    "Precision": round(v["precision"], 3),
                    "Recall": round(v["recall"], 3),
                    "F1-Score": round(v["f1-score"], 3),
                    "Sample Count": int(v["support"])
                }
                for k, v in rep.items()
                if k in g_split["classes"]
            ]
            st.dataframe(pd.DataFrame(cat_rows), width="stretch", hide_index=True)

        with col_m2:
            st.markdown("#### Confusion Matrix (Grouped Split)")
            classes = g_split["classes"]
            cm = np.array(g_split["confusion_matrix"])
            cm_rows = []
            for i, actual_lbl in enumerate(classes):
                for j, pred_lbl in enumerate(classes):
                    cm_rows.append({"Actual": actual_lbl, "Predicted": pred_lbl, "Count": int(cm[i, j])})
            cm_df = pd.DataFrame(cm_rows)
            heatmap = alt.Chart(cm_df).mark_rect().encode(
                x=alt.X("Predicted:N", sort=classes, axis=alt.Axis(labelAngle=-35)),
                y=alt.Y("Actual:N", sort=classes),
                color=alt.Color("Count:Q", scale=alt.Scale(scheme="blues")),
                tooltip=["Actual", "Predicted", "Count"]
            ).properties(height=360)
            st.altair_chart(heatmap, width="stretch")

        with st.expander("📄 View Full Model Card & Limitations"):
            if os.path.exists("MODEL_CARD.md"):
                with open("MODEL_CARD.md", "r", encoding="utf-8") as mc:
                    st.markdown(mc.read())


# ==============================================================================
# TAB 5: REVIEW SUMMARY & EXCEL HANDOFF
# ==============================================================================
with tab_export:
    st.subheader("📤 Review Summary, Governance & Excel Handoff")
    st.markdown("""
    Review retained, stopped, new, and unresolved items before exporting the **4-Tab Finance Handoff Workbook (.xlsx)**.
    """)

    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.markdown(f'<div class="bright-kpi-card teal-top"><div class="kpi-title">Locations Confirmed</div><div class="kpi-value">{len(loc_decisions)} <span style="font-size:14px;color:#64748B;">/ 30</span></div></div>', unsafe_allow_html=True)
    with s2:
        valid_subs = sum(1 for v in sub_state["groups"].values() if v.get("is_valid", 1) == 1)
        st.markdown(f'<div class="bright-kpi-card blue-top"><div class="kpi-title">Valid Company Subscriptions</div><div class="kpi-value">{valid_subs} <span style="font-size:14px;color:#64748B;">/ 90</span></div></div>', unsafe_allow_html=True)
    with s3:
        st.markdown(f'<div class="bright-kpi-card purple-top"><div class="kpi-title">Line Decisions Saved</div><div class="kpi-value">{len(row_decisions)} <span style="font-size:14px;color:#64748B;">/ 750 non-sub</span></div></div>', unsafe_allow_html=True)
    with s4:
        st.markdown(f'<div class="bright-kpi-card amber-top"><div class="kpi-title">New Needs Proposed</div><div class="kpi-value">{len(all_new_needs)} <span style="font-size:14px;color:#64748B;">items</span></div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("#### Traceable Currency-Separated Comparison (Full Dataset Scope)")
    full_bridge = bi.compute_currency_separated_bridge(df_source, sub_state, row_decisions, all_new_needs, owner_id="ALL")
    st.dataframe(full_bridge, width="stretch", hide_index=True)

    st.markdown("---")
    gov1, gov2 = st.columns([2, 3])
    with gov1:
        st.markdown("#### Submission Governance")
        sub_status = st.selectbox(
            "Submission State",
            ["Saved draft", "Ready for Finance review"],
            index=0 if session_data.get("status") == "Saved draft" else 1,
            help="Owner submissions can reach 'Ready for Finance review'. Final 'Finance approved' is reserved for Corporate Finance."
        )
        if st.button("💾 Update Submission Status"):
            db_store.save_session(
                dataset_hash=dataset_hash,
                owner_id=current_owner_id,
                current_stage=st.session_state.get("workflow_step", STAGE_LIST[0]),
                completed_stages=list(completed_stages),
                status=sub_status
            )
            st.success(f"Session status saved as **{sub_status}**.")

    with gov2:
        st.markdown("#### Export Finance Package & Backup")
        st.markdown("""
        - **Excel Handoff (.xlsx)**: 4 filterable tabs (`Reviewed Budget` preserving all 85 columns, `Subscription Decisions`, `Change Log`, `Open Questions`). Zero double-counting.
        - **State Backup (.json)**: Portable snapshot of all saved decisions and audit trail.
        """)
        exp_c1, exp_c2 = st.columns(2)
        with exp_c1:
            if st.button("📊 Build Excel Workbook (.xlsx)", type="primary", width="stretch"):
                wb = generate_budget_workbook(df_source, dataset_hash)
                st.session_state["excel_bytes"] = save_workbook_to_bytes(wb)
                st.success("Excel workbook ready for download!")
            if "excel_bytes" in st.session_state:
                st.download_button(
                    label="⬇️ Download 2027_Finance_Handoff.xlsx",
                    data=st.session_state["excel_bytes"],
                    file_name=f"Guided_Budget_2027_{current_owner_name.replace(' ', '_')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch"
                )
        with exp_c2:
            backup_json = db_store.export_state_json(dataset_hash)
            st.download_button(
                label="💾 Download Review State Backup (.json)",
                data=backup_json,
                file_name=f"guided_budget_backup_{dataset_hash}.json",
                mime="application/json",
                width="stretch"
            )
