"""
Guided Budget Builder - Core Financial Calculation Engine
==========================================================
This module implements the 5 financial calculation rules and deterministic
allocation policies required for the 2027 IT Budget review.

Key Financial Design Principles:
1. Exact Money Arithmetic: All currency calculations use Python's `Decimal`
   with standard ROUND_HALF_UP rounding to 2 decimal places. No floating-point
   leaks or arbitrary rounding.
2. Zero Penny Leak (Largest Remainder Method): When a group subscription
   amount is allocated across locations, rounding fractions can leave 1 or 2 cents
   unassigned. We distribute residual cents deterministically based on the largest
   fractional remainder so the sum of row allocations equals the company group total
   to the exact cent.
3. Strict Calculation Allowlist: Rules are mapped to explicit Python functions.
   No arbitrary or executable code from CSV cells is ever evaluated.
4. Currency Isolation: Calculations operate purely within the specified currency.
   Different currencies must never be added together without an explicit FX rate.
"""

from decimal import Decimal, ROUND_HALF_UP, ROUND_FLOOR
from typing import Dict, List, Tuple, Optional, Union

# Financial Precision Constant
CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(val: Union[int, float, str, Decimal, None]) -> Optional[Decimal]:
    """Safely convert any numeric value to Decimal. Preserves None for blanks."""
    if val is None:
        return None
    if isinstance(val, str):
        val = val.strip().replace(",", "")
        if val == "" or val.lower() in ("nan", "none", "null"):
            return None
    try:
        return Decimal(str(val))
    except Exception:
        return None


def quantize_money(amount: Union[Decimal, float, int, str]) -> Decimal:
    """Round a monetary amount to 2 decimal places using standard half-up rounding."""
    if not isinstance(amount, Decimal):
        amount = Decimal(str(amount))
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_subscription_group_total(
    group_quantity: Union[int, float, Decimal],
    unit_rate: Union[float, Decimal],
    price_period: str,
    planning_months: Union[int, float, Decimal] = 12,
) -> Decimal:
    """
    Calculate the total 2027 planned budget for a subscription group at the company level.

    Formulas:
    - Monthly: group quantity x unit price x planning months
    - Annual:  group quantity x annual unit price x (planning months / 12)

    Acceptance check:
    For EUR 29.87, 500 licences and 12 months -> exactly EUR 179,220.00.
    """
    qty = to_decimal(group_quantity)
    rate = to_decimal(unit_rate)
    months = to_decimal(planning_months)

    if qty is None or rate is None or months is None:
        raise ValueError("Group quantity, unit rate, and planning months must be valid numbers.")

    if qty < 0 or rate < 0 or months < 0:
        raise ValueError("Quantities, rates, and months cannot be negative.")

    period_clean = str(price_period).strip().capitalize()

    if period_clean in ("Month", "Monthly"):
        total = qty * rate * months
    elif period_clean in ("Year", "Annual", "Yearly"):
        # Annual rates: group quantity x annual rate x months / 12
        # DO NOT multiply annual prices by 12 again
        total = (qty * rate * months) / Decimal("12")
    else:
        raise ValueError(f"Unsupported subscription price period: '{price_period}'. Expected Month or Year.")

    return quantize_money(total)


def allocate_subscription_total(
    group_total: Decimal,
    row_weights: Dict[str, Union[float, Decimal, int]],
) -> Dict[str, Decimal]:
    """
    Allocate a company subscription total among linked Budget IDs using
    the Largest Remainder (Hare-Niemeyer) Method.

    Guarantees:
    1. Sum of allocated amounts == group_total exactly to the penny (no cent loss).
    2. Deterministic: tie-breakers sort by budget_id alphabetically.
    3. Handles revised weights after location closures or licence changes.
    """
    if not row_weights:
        return {}

    # Convert all weights to Decimal
    dec_weights: Dict[str, Decimal] = {}
    for bid, w in row_weights.items():
        dw = to_decimal(w)
        if dw is None or dw < 0:
            raise ValueError(f"Weight for {bid} must be a non-negative number.")
        dec_weights[bid] = dw

    total_weight = sum(dec_weights.values())
    if total_weight <= Decimal("0"):
        raise ValueError(
            "Total allocation weight is 0. Cannot allocate subscription total without valid positive weights."
        )

    # Convert total money to integer cents
    total_cents = int((group_total * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    # Calculate exact cents, floor cents, and fractional remainder for each line
    floor_cents_map: Dict[str, int] = {}
    remainders: List[Tuple[Decimal, str]] = []
    assigned_cents = 0

    for bid, w in dec_weights.items():
        # Exact share in cents: total_cents * (w / total_weight)
        exact_share_cents = (Decimal(total_cents) * w) / total_weight
        floor_cents = int(exact_share_cents.to_integral_value(rounding=ROUND_FLOOR))
        rem = exact_share_cents - Decimal(floor_cents)

        floor_cents_map[bid] = floor_cents
        assigned_cents += floor_cents
        remainders.append((rem, bid))

    # Leftover cents to distribute (0 <= leftover < number of rows)
    leftover_cents = total_cents - assigned_cents

    # Sort remainders descending by remainder fraction, then alphabetically by budget ID for determinism
    remainders.sort(key=lambda item: (-item[0], item[1]))

    # Distribute 1 cent to the rows with largest remainders until leftover is 0
    final_cents: Dict[str, int] = dict(floor_cents_map)
    for i in range(leftover_cents):
        bid_to_bump = remainders[i][1]
        final_cents[bid_to_bump] += 1

    # Convert back to Decimal currency amounts
    allocated: Dict[str, Decimal] = {
        bid: (Decimal(cents) / Decimal("100")).quantize(CENT)
        for bid, cents in final_cents.items()
    }

    # Strict invariant assertion
    allocated_sum = sum(allocated.values())
    if allocated_sum != group_total:
        raise RuntimeError(
            f"Internal Allocation Invariant Failed: sum={allocated_sum} != target={group_total}"
        )

    return allocated


def calculate_contractor_amount(
    people: Union[int, float, Decimal],
    daily_rate: Union[float, Decimal],
    billable_days: Union[int, float, Decimal],
) -> Decimal:
    """
    Calculate contractor budget for 2027.
    Formula: Confirmed people x daily rate x confirmed billable days.

    Note:
    - Uses confirmed working billable days (typically ~210-220 days/year, or 85% of weekdays).
    - NEVER multiplies by 365 calendar days.
    """
    p = to_decimal(people)
    rate = to_decimal(daily_rate)
    days = to_decimal(billable_days)

    if p is None or rate is None or days is None:
        raise ValueError("Contractor calculation requires people, daily rate, and billable days.")

    if p < 0 or rate < 0 or days < 0:
        raise ValueError("People, daily rate, and billable days must be non-negative.")

    return quantize_money(p * rate * days)


def calculate_service_term_amount(
    quantity: Union[int, float, Decimal],
    unit_rate: Union[float, Decimal],
    rate_basis: str,
    covered_months: Union[int, float, Decimal] = 12,
) -> Decimal:
    """
    Calculate recurring service/maintenance contract amount.
    Formula: Confirmed quantity x unit rate x covered period.

    Handles both monthly and annual rate bases.
    """
    qty = to_decimal(quantity)
    rate = to_decimal(unit_rate)
    months = to_decimal(covered_months)

    if qty is None or rate is None or months is None:
        raise ValueError("Service term calculation requires quantity, unit rate, and covered months.")

    if qty < 0 or rate < 0 or months < 0:
        raise ValueError("Quantity, unit rate, and months must be non-negative.")

    basis_lower = str(rate_basis).lower().strip()

    if "year" in basis_lower or "annual" in basis_lower:
        total = (qty * rate * months) / Decimal("12")
    else:
        # Default assumption: monthly rate basis (e.g. 'Per unit per month', 'Per month')
        total = qty * rate * months

    return quantize_money(total)


def calculate_one_off_amount(
    quantity: Union[int, float, Decimal],
    unit_rate: Union[float, Decimal],
) -> Decimal:
    """
    Calculate one-off purchase (hardware batch, consulting milestone, training seat).
    Formula: Confirmed purchase quantity x unit rate.

    Crucial rule: Do NOT annualise one-off purchases.
    """
    qty = to_decimal(quantity)
    rate = to_decimal(unit_rate)

    if qty is None or rate is None:
        raise ValueError("One-off calculation requires quantity and unit rate.")

    if qty < 0 or rate < 0:
        raise ValueError("Quantity and unit rate must be non-negative.")

    return quantize_money(qty * rate)


# Explicit Allowlisted Rule Mapping
RULE_MAP = {
    "SUB_QTY_MONTH": "Subscription monthly rate (allocated from group total)",
    "SUB_QTY_YEAR": "Subscription annual rate (allocated from group total)",
    "SERVICE_TERM": "Recurring service term (quantity x rate x months)",
    "CONTRACTOR_DAYS": "Contractor engagement (headcount x daily rate x billable days)",
    "ONE_OFF_REVIEW": "One-off purchase (quantity x rate; not annualised)",
}


def compute_row_planning_amount(
    rule_id: str,
    quantity: Optional[Decimal],
    unit_rate: Optional[Decimal],
    rate_basis: Optional[str] = None,
    months_or_days: Optional[Decimal] = None,
    is_subscription: bool = False,
    allocated_amount: Optional[Decimal] = None,
) -> Optional[Decimal]:
    """
    Safely dispatch row-level calculation based on the allowlisted rule ID.
    If the line is a subscription, its amount comes from the confirmed group allocation.
    """
    rule_clean = str(rule_id).strip().upper()

    if is_subscription or rule_clean in ("SUB_QTY_MONTH", "SUB_QTY_YEAR"):
        # Subscriptions receive their exact allocated amount from group decision
        return allocated_amount

    if rule_clean == "CONTRACTOR_DAYS":
        if quantity is None or unit_rate is None or months_or_days is None:
            return None
        return calculate_contractor_amount(quantity, unit_rate, months_or_days)

    elif rule_clean == "SERVICE_TERM":
        if quantity is None or unit_rate is None:
            return None
        covered_months = months_or_days if months_or_days is not None else Decimal("12")
        return calculate_service_term_amount(quantity, unit_rate, rate_basis or "Per unit per month", covered_months)

    elif rule_clean == "ONE_OFF_REVIEW":
        if quantity is None or unit_rate is None:
            return None
        return calculate_one_off_amount(quantity, unit_rate)

    else:
        raise ValueError(f"Unknown or unallowlisted calculation rule: '{rule_id}'")


def validate_subscription_groups(df) -> Dict[str, List[str]]:
    """
    Verify each Subscription Group ID has consistent legal entity, product,
    currency, rate basis, planning unit rate, and price period across all linked rows.
    Returns a mapping of {group_id: [list_of_inconsistency_messages]} for flagged groups.
    """
    inconsistent: Dict[str, List[str]] = {}
    if df is None or df.empty or "Subscription Flag" not in df.columns:
        return inconsistent

    subs = df[df["Subscription Flag"] == "Yes"]
    check_cols = [
        "Legal Entity Code",
        "Product ID",
        "Currency",
        "Rate Basis",
        "Planning Unit Rate 2027",
        "Price Period",
    ]
    for gid, grp in subs.groupby("Subscription Group ID"):
        issues = []
        if not str(gid).strip():
            issues.append("Missing Subscription Group ID")
        for col in check_cols:
            if col in grp.columns and grp[col].nunique() > 1:
                vals = ", ".join(sorted(grp[col].astype(str).unique()))
                issues.append(f"Inconsistent {col}: {vals}")
        if issues:
            inconsistent[str(gid)] = issues
    return inconsistent
