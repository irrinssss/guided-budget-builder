"""
Unit Tests for Core Financial Calculation Engine (calc_engine.py)
==================================================================
Tests every financial calculation rule and the Largest Remainder allocation
to verify zero cent loss and compliance with the brief's acceptance criteria.
"""

import unittest
from decimal import Decimal
from calc_engine import (
    calculate_subscription_group_total,
    allocate_subscription_total,
    calculate_contractor_amount,
    calculate_service_term_amount,
    calculate_one_off_amount,
    compute_row_planning_amount,
    quantize_money,
)


class TestCalcEngine(unittest.TestCase):

    def test_acceptance_subscription_monthly(self):
        """
        Acceptance criterion from brief:
        'For a fictional monthly price of EUR 29.87, 500 licences and 12 months,
        the group total is EUR 179,220.00.'
        """
        qty = 500
        rate = 29.87
        months = 12
        total = calculate_subscription_group_total(qty, rate, "Month", months)
        self.assertEqual(total, Decimal("179220.00"))

    def test_acceptance_annual_price_not_multiplied_by_12(self):
        """
        Acceptance criterion from brief:
        'Annual prices are not accidentally multiplied by 12 again.'
        Example: Orion DB Core @ 1730.40/yr for 10 licences over 12 months
        = 10 * 1730.40 * 12 / 12 = 17,304.00.
        """
        qty = 10
        annual_rate = 1730.40
        months = 12
        total = calculate_subscription_group_total(qty, annual_rate, "Year", months)
        self.assertEqual(total, Decimal("17304.00"))

        # Test 6 months of annual rate:
        # 10 * 1730.40 * 6 / 12 = 8,652.00
        total_6m = calculate_subscription_group_total(qty, annual_rate, "Year", 6)
        self.assertEqual(total_6m, Decimal("8652.00"))

    def test_allocation_largest_remainder_exact_cent_match(self):
        """
        Acceptance criterion from brief:
        'Allocations sum to the group total, including rounding and revised weights.'
        Test with an uneven 3-way split: 100 EUR split by 1/3, 1/3, 1/3.
        Exact float split would give 33.33 + 33.33 + 33.33 = 99.99 (1 cent missing).
        Largest Remainder method must assign 33.34 to one row and 33.33 to the other two,
        yielding exactly 100.00 EUR.
        """
        total = Decimal("100.00")
        weights = {
            "LINE-001": 1,
            "LINE-002": 1,
            "LINE-003": 1,
        }
        alloc = allocate_subscription_total(total, weights)
        self.assertEqual(sum(alloc.values()), total)
        # Check deterministic distribution (LINE-001 gets the cent because of alphabetical tie-break)
        self.assertEqual(alloc["LINE-001"], Decimal("33.34"))
        self.assertEqual(alloc["LINE-002"], Decimal("33.33"))
        self.assertEqual(alloc["LINE-003"], Decimal("33.33"))

    def test_allocation_french_m365_real_demo_weights(self):
        """
        Test with actual demo quantities for French M365 (102 HQ, 194 Paris Reg, 96 Toulouse = 392).
        For EUR 179,220.00, check the exact allocation sums to EUR 179,220.00.
        """
        total = Decimal("179220.00")
        weights = {
            "B26-IT-00001": 102,
            "B26-IT-00361": 194,
            "B26-IT-00391": 96,
        }
        alloc = allocate_subscription_total(total, weights)
        self.assertEqual(sum(alloc.values()), total)
        # Check individual allocations
        # 179220 * (102 / 392) = 46633.7755... -> 46633.78
        # 179220 * (194 / 392) = 88695.6122... -> 88695.61
        # 179220 * (96 / 392)  = 43890.6122... -> 43890.61
        # Sum = 46633.78 + 88695.61 + 43890.61 = 179220.00
        self.assertEqual(alloc["B26-IT-00001"], Decimal("46633.78"))
        self.assertEqual(alloc["B26-IT-00361"], Decimal("88695.61"))
        self.assertEqual(alloc["B26-IT-00391"], Decimal("43890.61"))

    def test_allocation_zero_weights_raises_error(self):
        """If all eligible weights are zero, system must raise error / request input, not divide by zero."""
        total = Decimal("5000.00")
        weights = {"B26-IT-001": 0, "B26-IT-002": 0}
        with self.assertRaises(ValueError):
            allocate_subscription_total(total, weights)

    def test_contractor_working_days(self):
        """
        Verify contractor calculation:
        1 person * 370.50 EUR/day * 167 billable days = 61,873.50 EUR.
        (Matches B26-IT-00014 in demo data).
        """
        total = calculate_contractor_amount(1, 370.50, 167)
        self.assertEqual(total, Decimal("61873.50"))

    def test_recurring_service_monthly(self):
        """
        Verify recurring service:
        2 units * 610 EUR/month * 9 months = 10,980.00 EUR.
        (Matches B26-IT-00008).
        """
        total = calculate_service_term_amount(2, 610.00, "Per unit per month", 9)
        self.assertEqual(total, Decimal("10980.00"))

    def test_one_off_not_annualised(self):
        """
        Verify one-off purchase is NOT annualised:
        25 laptops * 1121 EUR = 28,025.00 EUR.
        (Matches B26-IT-00019).
        """
        total = calculate_one_off_amount(25, 1121.00)
        self.assertEqual(total, Decimal("28025.00"))


if __name__ == "__main__":
    unittest.main()
