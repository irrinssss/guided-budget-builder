"""
Guided Budget Builder - Local SQLite Persistence Layer
=======================================================
Stores budget decisions, confirmed inputs, change logs, and new budget needs.

Key Safeguards:
1. Dataset Scoping: All decisions are scoped to (dataset_hash, planning_year).
   Decisions made on one file will never corrupt a different dataset.
2. Invalidation Cascade: Revising an upstream decision (e.g. changing a site's
   legal entity) automatically invalidates dependent subscription group totals.
3. Idempotent Updates: Batch confirmations record fixed confirmed states rather
   than multiplying or re-applying additive deltas on repeated clicks.
4. Full Audit Trail: Every confirmed change logs timestamp, owner, scope, old/new values.
"""

import sqlite3
import datetime
import json
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
from calc_engine import to_decimal, quantize_money

DB_FILE = "guided_budget.db"


from contextlib import contextmanager

@contextmanager
def db_session(db_path: str = DB_FILE):
    """Context manager that commits transactions and always closes the connection."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()



def init_db(db_path: str = DB_FILE):
    """Initialize schema if not exists."""
    with db_session(db_path) as conn:
        cursor = conn.cursor()

        # Session tracking
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            dataset_hash TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            planning_year INTEGER NOT NULL DEFAULT 2027,
            status TEXT NOT NULL DEFAULT 'Saved draft',
            current_stage TEXT NOT NULL DEFAULT 'location',
            completed_stages TEXT NOT NULL DEFAULT '[]',
            last_saved TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, owner_id, planning_year)
        );
        """)

        # Location confirmations
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS location_decisions (
            dataset_hash TEXT NOT NULL,
            location_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            confirmed_closure_date TEXT,
            notes TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, location_id)
        );
        """)

        # Location closure actions & line transfers
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS location_transfers (
            dataset_hash TEXT NOT NULL,
            budget_id TEXT NOT NULL,
            source_location_id TEXT NOT NULL,
            action TEXT NOT NULL,
            target_location_id TEXT,
            target_location_name TEXT,
            reason TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, budget_id)
        );
        """)

        # Legal entity confirmations
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS legal_entity_decisions (
            dataset_hash TEXT NOT NULL,
            budget_id TEXT NOT NULL,
            location_id TEXT NOT NULL,
            confirmed_entity_code TEXT NOT NULL,
            notes TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, budget_id)
        );
        """)

        # Company-level subscription group decisions
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS subscription_decisions (
            dataset_hash TEXT NOT NULL,
            group_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            confirmed_quantity INTEGER,
            planning_unit_rate REAL NOT NULL,
            price_period TEXT NOT NULL,
            planning_months INTEGER NOT NULL,
            calculated_total REAL,
            decision_owner_id TEXT NOT NULL,
            currency TEXT NOT NULL,
            is_valid INTEGER NOT NULL DEFAULT 1,
            invalidation_reason TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, group_id)
        );
        """)

        # Subscription allocations per line
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS subscription_allocations (
            dataset_hash TEXT NOT NULL,
            group_id TEXT NOT NULL,
            budget_id TEXT NOT NULL,
            allocation_weight REAL NOT NULL,
            allocated_amount REAL NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, budget_id)
        );
        """)

        # Row-level decisions (contractors, recurring services, one-off purchases)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS row_decisions (
            dataset_hash TEXT NOT NULL,
            budget_id TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            confirmed_quantity REAL,
            confirmed_rate REAL,
            confirmed_days_or_months REAL,
            confirmed_amount REAL,
            review_status TEXT NOT NULL DEFAULT 'Confirmed',
            owner_comment TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, budget_id)
        );
        """)

        # New purchase additions
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS new_needs (
            dataset_hash TEXT NOT NULL,
            new_budget_id TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            location_id TEXT NOT NULL,
            legal_entity_code TEXT NOT NULL,
            supplier TEXT NOT NULL,
            description TEXT NOT NULL,
            cost_category TEXT NOT NULL,
            cost_subcategory TEXT,
            opex_capex TEXT NOT NULL DEFAULT 'OPEX',
            currency TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit_rate REAL NOT NULL,
            rate_basis TEXT NOT NULL,
            start_date TEXT,
            end_date TEXT,
            amount REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Proposed',
            created_at TEXT NOT NULL,
            PRIMARY KEY (dataset_hash, new_budget_id)
        );
        """)

        # Complete Audit Log
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dataset_hash TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            scope TEXT NOT NULL,
            affected_ids TEXT NOT NULL,
            field_name TEXT NOT NULL,
            old_value TEXT,
            new_value TEXT,
            reason TEXT
        );
        """)
        conn.commit()


def save_session(dataset_hash: str, owner_id: str, current_stage: str, completed_stages: List[str], status: str = "Saved draft", db_path: str = DB_FILE):
    """Save or update session progress."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    # Ensure status cannot be 'Finance approved' in this owner beta
    if status == "Finance approved":
        status = "Ready for Finance review"

    with db_session(db_path) as conn:
        conn.execute("""
        INSERT INTO sessions (dataset_hash, owner_id, planning_year, status, current_stage, completed_stages, last_saved)
        VALUES (?, ?, 2027, ?, ?, ?, ?)
        ON CONFLICT(dataset_hash, owner_id, planning_year) DO UPDATE SET
            status = excluded.status,
            current_stage = excluded.current_stage,
            completed_stages = excluded.completed_stages,
            last_saved = excluded.last_saved;
        """, (dataset_hash, owner_id, status, current_stage, json.dumps(completed_stages), now))
        conn.commit()


def get_session(dataset_hash: str, owner_id: str, db_path: str = DB_FILE) -> Optional[Dict[str, Any]]:
    """Retrieve saved session for owner and dataset."""
    with db_session(db_path) as conn:
        cursor = conn.execute("""
        SELECT * FROM sessions WHERE dataset_hash = ? AND owner_id = ? AND planning_year = 2027;
        """, (dataset_hash, owner_id))
        row = cursor.fetchone()
        if not row:
            return None
        res = dict(row)
        res["completed_stages"] = json.loads(res["completed_stages"])
        return res


def save_location_decision(
    dataset_hash: str,
    location_id: str,
    decision: str,
    confirmed_closure_date: Optional[str],
    notes: Optional[str],
    owner_id: str,
    affected_budget_ids: List[str],
    db_path: str = DB_FILE
):
    """Record location operation status and audit log."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with db_session(db_path) as conn:
        # Check existing
        cursor = conn.execute(
            "SELECT decision FROM location_decisions WHERE dataset_hash = ? AND location_id = ?",
            (dataset_hash, location_id)
        )
        existing = cursor.fetchone()
        old_val = existing["decision"] if existing else None

        conn.execute("""
        INSERT INTO location_decisions (dataset_hash, location_id, decision, confirmed_closure_date, notes, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(dataset_hash, location_id) DO UPDATE SET
            decision = excluded.decision,
            confirmed_closure_date = excluded.confirmed_closure_date,
            notes = excluded.notes,
            updated_at = excluded.updated_at;
        """, (dataset_hash, location_id, decision, confirmed_closure_date, notes, now))

        # Log audit
        conn.execute("""
        INSERT INTO audit_log (dataset_hash, timestamp, owner_id, scope, affected_ids, field_name, old_value, new_value, reason)
        VALUES (?, ?, ?, 'Location', ?, 'decision', ?, ?, ?);
        """, (dataset_hash, now, owner_id, ",".join(affected_budget_ids), old_val, decision, notes or "Location confirmation"))
        conn.commit()


def get_location_decisions(dataset_hash: str, db_path: str = DB_FILE) -> Dict[str, Dict[str, Any]]:
    """Fetch all location decisions for dataset."""
    with db_session(db_path) as conn:
        cursor = conn.execute("SELECT * FROM location_decisions WHERE dataset_hash = ?", (dataset_hash,))
        return {r["location_id"]: dict(r) for r in cursor.fetchall()}


def save_location_closure_actions(
    dataset_hash: str,
    source_location_id: str,
    actions: List[Dict[str, Any]],
    owner_id: str,
    invalidate_sub_groups: Optional[List[str]] = None,
    db_path: str = DB_FILE,
):
    """
    Persist cancellation, commitment-flagging, or location-transfer actions
    when a site is stopped/closed. Updates row_decisions for canceled/flagged lines
    without deleting original Budget IDs, and invalidates affected subscription groups.
    actions item: {budget_id, action ('CANCEL'|'TRANSFER'|'FLAG_COMMITMENT'),
                   target_location_id, target_location_name, reason}
    """
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.execute(
            "DELETE FROM location_transfers WHERE dataset_hash = ? AND source_location_id = ?",
            (dataset_hash, source_location_id)
        )
        affected_bids = []
        for item in actions:
            bid = item["budget_id"]
            act = item["action"]
            affected_bids.append(bid)
            conn.execute("""
            INSERT INTO location_transfers (
                dataset_hash, budget_id, source_location_id, action,
                target_location_id, target_location_name, reason, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_hash, budget_id) DO UPDATE SET
                action = excluded.action,
                target_location_id = excluded.target_location_id,
                target_location_name = excluded.target_location_name,
                reason = excluded.reason,
                updated_at = excluded.updated_at;
            """, (
                dataset_hash, bid, source_location_id, act,
                item.get("target_location_id"), item.get("target_location_name"),
                item.get("reason", ""), now
            ))

            # Record row decision for non-transferred lines
            if act == "CANCEL":
                conn.execute("""
                INSERT INTO row_decisions (
                    dataset_hash, budget_id, owner_id, decision, confirmed_quantity,
                    confirmed_rate, confirmed_days_or_months, confirmed_amount,
                    review_status, owner_comment, updated_at
                ) VALUES (?, ?, ?, 'End', 0, 0, 0, 0.0, 'Confirmed', ?, ?)
                ON CONFLICT(dataset_hash, budget_id) DO UPDATE SET
                    decision = 'End', confirmed_quantity = 0, confirmed_amount = 0.0,
                    review_status = 'Confirmed', owner_comment = excluded.owner_comment,
                    updated_at = excluded.updated_at;
                """, (dataset_hash, bid, owner_id, item.get("reason", "Location stopped/closed - canceled"), now))
            elif act == "FLAG_COMMITMENT":
                conn.execute("""
                INSERT INTO row_decisions (
                    dataset_hash, budget_id, owner_id, decision, confirmed_quantity,
                    confirmed_rate, confirmed_days_or_months, confirmed_amount,
                    review_status, owner_comment, updated_at
                ) VALUES (?, ?, ?, 'Not sure', NULL, NULL, NULL, NULL, 'Flagged for review', ?, ?)
                ON CONFLICT(dataset_hash, budget_id) DO UPDATE SET
                    decision = 'Not sure', confirmed_amount = NULL,
                    review_status = 'Flagged for review', owner_comment = excluded.owner_comment,
                    updated_at = excluded.updated_at;
                """, (dataset_hash, bid, owner_id, item.get("reason", "Site closed - active commitment flagged"), now))

        if invalidate_sub_groups:
            for gid in set(invalidate_sub_groups):
                conn.execute("""
                UPDATE subscription_decisions
                SET is_valid = 0, invalidation_reason = ?
                WHERE dataset_hash = ? AND group_id = ?;
                """, (f"Site {source_location_id} closed/modified; reconfirm company subscription weights.", dataset_hash, gid))

        if affected_bids:
            conn.execute("""
            INSERT INTO audit_log (dataset_hash, timestamp, owner_id, scope, affected_ids, field_name, old_value, new_value, reason)
            VALUES (?, ?, ?, 'Location Closure', ?, 'closure_disposition', ?, ?, ?);
            """, (
                dataset_hash, now, owner_id, ",".join(affected_bids),
                source_location_id, f"Processed {len(affected_bids)} lines",
                actions[0].get("reason", "Site closure disposition") if actions else "Site closure"
            ))
        conn.commit()


def clear_location_transfers_for_source(dataset_hash: str, source_location_id: str, db_path: str = DB_FILE):
    """Remove transfer/cancellation overrides if a site is reopened to Continue."""
    with db_session(db_path) as conn:
        conn.execute(
            "DELETE FROM location_transfers WHERE dataset_hash = ? AND source_location_id = ?",
            (dataset_hash, source_location_id)
        )
        conn.commit()


def get_location_transfers(dataset_hash: str, db_path: str = DB_FILE) -> Dict[str, Dict[str, Any]]:
    """Fetch all location transfer/cancellation dispositions keyed by budget_id."""
    with db_session(db_path) as conn:
        cursor = conn.execute("SELECT * FROM location_transfers WHERE dataset_hash = ?", (dataset_hash,))
        return {r["budget_id"]: dict(r) for r in cursor.fetchall()}


def save_legal_entity_decision(
    dataset_hash: str,
    budget_id: str,
    location_id: str,
    confirmed_entity_code: str,
    notes: Optional[str],
    owner_id: str,
    old_entity_code: str,
    subscription_group_id: Optional[str] = None,
    db_path: str = DB_FILE
):
    """
    Save legal entity confirmation for a line.
    If the line is part of a subscription group and the entity changed,
    strictly invalidate the subscription group decision as required by the brief.
    """
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.execute("""
        INSERT INTO legal_entity_decisions (dataset_hash, budget_id, location_id, confirmed_entity_code, notes, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(dataset_hash, budget_id) DO UPDATE SET
            confirmed_entity_code = excluded.confirmed_entity_code,
            notes = excluded.notes,
            updated_at = excluded.updated_at;
        """, (dataset_hash, budget_id, location_id, confirmed_entity_code, notes, now))

        # If entity changed and line is in a subscription group -> invalidate group decision!
        if old_entity_code != confirmed_entity_code and subscription_group_id:
            conn.execute("""
            UPDATE subscription_decisions
            SET is_valid = 0, invalidation_reason = ?
            WHERE dataset_hash = ? AND group_id = ?;
            """, (f"Invalidated: Legal entity changed for line {budget_id} ({old_entity_code} -> {confirmed_entity_code})",
                  dataset_hash, subscription_group_id))

        # Audit log
        conn.execute("""
        INSERT INTO audit_log (dataset_hash, timestamp, owner_id, scope, affected_ids, field_name, old_value, new_value, reason)
        VALUES (?, ?, ?, 'Legal Entity', ?, 'confirmed_entity_code', ?, ?, ?);
        """, (dataset_hash, now, owner_id, budget_id, old_entity_code, confirmed_entity_code, notes or "Entity confirmation"))
        conn.commit()


def get_legal_entity_decisions(dataset_hash: str, db_path: str = DB_FILE) -> Dict[str, Dict[str, Any]]:
    """Fetch legal entity decisions by budget_id."""
    with db_session(db_path) as conn:
        cursor = conn.execute("SELECT * FROM legal_entity_decisions WHERE dataset_hash = ?", (dataset_hash,))
        return {r["budget_id"]: dict(r) for r in cursor.fetchall()}


def save_subscription_group_decision(
    dataset_hash: str,
    group_id: str,
    decision: str,
    confirmed_quantity: Optional[int],
    planning_unit_rate: float,
    price_period: str,
    planning_months: int,
    calculated_total: Optional[float],
    decision_owner_id: str,
    currency: str,
    allocations: Dict[str, float],
    weights: Dict[str, float],
    db_path: str = DB_FILE
):
    """Save company subscription group decision and its deterministic allocations."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with db_session(db_path) as conn:
        # Save group decision
        conn.execute("""
        INSERT INTO subscription_decisions (
            dataset_hash, group_id, decision, confirmed_quantity, planning_unit_rate,
            price_period, planning_months, calculated_total, decision_owner_id, currency,
            is_valid, invalidation_reason, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, NULL, ?)
        ON CONFLICT(dataset_hash, group_id) DO UPDATE SET
            decision = excluded.decision,
            confirmed_quantity = excluded.confirmed_quantity,
            planning_unit_rate = excluded.planning_unit_rate,
            price_period = excluded.price_period,
            planning_months = excluded.planning_months,
            calculated_total = excluded.calculated_total,
            decision_owner_id = excluded.decision_owner_id,
            currency = excluded.currency,
            is_valid = 1,
            invalidation_reason = NULL,
            updated_at = excluded.updated_at;
        """, (
            dataset_hash, group_id, decision, confirmed_quantity,
            planning_unit_rate, price_period, planning_months,
            calculated_total, decision_owner_id, currency, now
        ))

        # Save allocations
        for bid, amt in allocations.items():
            w = weights.get(bid, 0.0)
            conn.execute("""
            INSERT INTO subscription_allocations (
                dataset_hash, group_id, budget_id, allocation_weight, allocated_amount, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(dataset_hash, budget_id) DO UPDATE SET
                allocation_weight = excluded.allocation_weight,
                allocated_amount = excluded.allocated_amount,
                updated_at = excluded.updated_at;
            """, (dataset_hash, group_id, bid, float(w), float(amt), now))

        # Audit log
        affected_ids = ",".join(allocations.keys())
        conn.execute("""
        INSERT INTO audit_log (dataset_hash, timestamp, owner_id, scope, affected_ids, field_name, old_value, new_value, reason)
        VALUES (?, ?, ?, 'Subscription Group', ?, 'group_decision', NULL, ?, ?);
        """, (
            dataset_hash, now, decision_owner_id, affected_ids,
            f"Decision={decision}, Qty={confirmed_quantity}, Total={calculated_total} {currency}",
            f"Subscription group {group_id} confirmed"
        ))
        conn.commit()


def get_subscription_decisions(dataset_hash: str, db_path: str = DB_FILE) -> Dict[str, Dict[str, Any]]:
    """Retrieve all subscription decisions and allocations."""
    with db_session(db_path) as conn:
        cursor = conn.execute("SELECT * FROM subscription_decisions WHERE dataset_hash = ?", (dataset_hash,))
        groups = {r["group_id"]: dict(r) for r in cursor.fetchall()}

        cursor2 = conn.execute("SELECT * FROM subscription_allocations WHERE dataset_hash = ?", (dataset_hash,))
        allocs = {}
        for r in cursor2.fetchall():
            allocs[r["budget_id"]] = dict(r)

        return {"groups": groups, "allocations": allocs}


def save_row_decision(
    dataset_hash: str,
    budget_id: str,
    owner_id: str,
    decision: str,
    confirmed_quantity: Optional[float],
    confirmed_rate: Optional[float],
    confirmed_days_or_months: Optional[float],
    confirmed_amount: Optional[float],
    review_status: str,
    owner_comment: Optional[str],
    db_path: str = DB_FILE
):
    """Save row decision for contractor, service, or one-off purchase."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.execute("""
        INSERT INTO row_decisions (
            dataset_hash, budget_id, owner_id, decision, confirmed_quantity,
            confirmed_rate, confirmed_days_or_months, confirmed_amount,
            review_status, owner_comment, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(dataset_hash, budget_id) DO UPDATE SET
            decision = excluded.decision,
            confirmed_quantity = excluded.confirmed_quantity,
            confirmed_rate = excluded.confirmed_rate,
            confirmed_days_or_months = excluded.confirmed_days_or_months,
            confirmed_amount = excluded.confirmed_amount,
            review_status = excluded.review_status,
            owner_comment = excluded.owner_comment,
            updated_at = excluded.updated_at;
        """, (
            dataset_hash, budget_id, owner_id, decision,
            confirmed_quantity, confirmed_rate, confirmed_days_or_months,
            confirmed_amount, review_status, owner_comment, now
        ))

        # Audit log
        conn.execute("""
        INSERT INTO audit_log (dataset_hash, timestamp, owner_id, scope, affected_ids, field_name, old_value, new_value, reason)
        VALUES (?, ?, ?, 'Line Item', ?, 'decision', NULL, ?, ?);
        """, (dataset_hash, now, owner_id, budget_id, decision, owner_comment or "Row decision confirmed"))
        conn.commit()


def get_row_decisions(dataset_hash: str, db_path: str = DB_FILE) -> Dict[str, Dict[str, Any]]:
    """Retrieve all row-level decisions for dataset."""
    with db_session(db_path) as conn:
        cursor = conn.execute("SELECT * FROM row_decisions WHERE dataset_hash = ?", (dataset_hash,))
        return {r["budget_id"]: dict(r) for r in cursor.fetchall()}


def generate_new_budget_id(dataset_hash: str, db_path: str = DB_FILE) -> str:
    """Generate next collision-free sequential ID for newly added budget lines, e.g. B27-NEW-00001."""
    with db_session(db_path) as conn:
        cursor = conn.execute("""
        SELECT new_budget_id FROM new_needs WHERE dataset_hash = ?;
        """, (dataset_hash,))
        max_num = 0
        for r in cursor.fetchall():
            nid = str(r["new_budget_id"])
            if nid.startswith("B27-NEW-"):
                try:
                    num = int(nid.split("-")[-1])
                    if num > max_num:
                        max_num = num
                except ValueError:
                    pass
        return f"B27-NEW-{max_num + 1:05d}"


def save_new_need(
    dataset_hash: str,
    data: Dict[str, Any],
    db_path: str = DB_FILE
) -> str:
    """Add a new purchase item with distinct B27-NEW-xxxxx ID."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    new_id = generate_new_budget_id(dataset_hash, db_path)

    with db_session(db_path) as conn:
        conn.execute("""
        INSERT INTO new_needs (
            dataset_hash, new_budget_id, owner_id, location_id, legal_entity_code,
            supplier, description, cost_category, cost_subcategory, opex_capex,
            currency, quantity, unit_rate, rate_basis, start_date, end_date,
            amount, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            dataset_hash, new_id, data["owner_id"], data["location_id"], data["legal_entity_code"],
            data["supplier"], data["description"], data["cost_category"], data.get("cost_subcategory", ""),
            data.get("opex_capex", "OPEX"), data["currency"], float(data["quantity"]),
            float(data["unit_rate"]), data.get("rate_basis", "Per purchase"),
            data.get("start_date"), data.get("end_date"), float(data["amount"]),
            data.get("status", "Proposed"), now
        ))

        # Audit log
        conn.execute("""
        INSERT INTO audit_log (dataset_hash, timestamp, owner_id, scope, affected_ids, field_name, old_value, new_value, reason)
        VALUES (?, ?, ?, 'New Need', ?, 'addition', NULL, ?, ?);
        """, (dataset_hash, now, data["owner_id"], new_id, f"{data['description']} ({data['amount']} {data['currency']})", "Added new purchase item"))
        conn.commit()
    return new_id


def get_new_needs(dataset_hash: str, owner_id: Optional[str] = None, db_path: str = DB_FILE) -> List[Dict[str, Any]]:
    """Retrieve new budget lines."""
    with db_session(db_path) as conn:
        if owner_id and owner_id != "ALL":
            cursor = conn.execute("SELECT * FROM new_needs WHERE dataset_hash = ? AND owner_id = ?", (dataset_hash, owner_id))
        else:
            cursor = conn.execute("SELECT * FROM new_needs WHERE dataset_hash = ?", (dataset_hash,))
        return [dict(r) for r in cursor.fetchall()]


def get_audit_trail(dataset_hash: str, db_path: str = DB_FILE) -> List[Dict[str, Any]]:
    """Fetch complete audit log for Excel export and review."""
    with db_session(db_path) as conn:
        cursor = conn.execute("SELECT * FROM audit_log WHERE dataset_hash = ? ORDER BY id ASC", (dataset_hash,))
        return [dict(r) for r in cursor.fetchall()]


def reset_session_data(dataset_hash: str, owner_id: Optional[str] = None, db_path: str = DB_FILE):
    """
    Explicit reset with confirmation. If owner_id is provided, resets that owner;
    if owner_id is None, clears all decisions for dataset.
    """
    with db_session(db_path) as conn:
        if owner_id and owner_id != "ALL":
            conn.execute("DELETE FROM sessions WHERE dataset_hash = ? AND owner_id = ?", (dataset_hash, owner_id))
            conn.execute("DELETE FROM row_decisions WHERE dataset_hash = ? AND owner_id = ?", (dataset_hash, owner_id))
            conn.execute("DELETE FROM new_needs WHERE dataset_hash = ? AND owner_id = ?", (dataset_hash, owner_id))
            # Delete audit logs for this owner
            conn.execute("DELETE FROM audit_log WHERE dataset_hash = ? AND owner_id = ?", (dataset_hash, owner_id))
        else:
            conn.execute("DELETE FROM sessions WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM location_decisions WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM location_transfers WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM legal_entity_decisions WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM subscription_decisions WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM subscription_allocations WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM row_decisions WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM new_needs WHERE dataset_hash = ?", (dataset_hash,))
            conn.execute("DELETE FROM audit_log WHERE dataset_hash = ?", (dataset_hash,))
        conn.commit()


def export_state_json(dataset_hash: str, db_path: str = DB_FILE) -> str:
    """Export all saved review state for the dataset as a JSON backup string."""
    with db_session(db_path) as conn:
        sessions = [dict(r) for r in conn.execute("SELECT * FROM sessions WHERE dataset_hash = ?", (dataset_hash,)).fetchall()]
    payload = {
        "dataset_hash": dataset_hash,
        "exported_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "sessions": sessions,
        "location_decisions": get_location_decisions(dataset_hash, db_path),
        "location_transfers": get_location_transfers(dataset_hash, db_path),
        "legal_entity_decisions": get_legal_entity_decisions(dataset_hash, db_path),
        "subscription_decisions": get_subscription_decisions(dataset_hash, db_path),
        "row_decisions": get_row_decisions(dataset_hash, db_path),
        "new_needs": get_new_needs(dataset_hash, db_path=db_path),
        "audit_log": get_audit_trail(dataset_hash, db_path),
    }
    return json.dumps(payload, indent=2)
