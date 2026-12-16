"""
Unit Tests for Corporate FP&A Intelligence Engine (budget_intelligence.py)
==========================================================================
"""

import unittest
import pandas as pd
from data_loader import validate_and_load_dataset
import budget_intelligence as bi


class TestBudgetIntelligence(unittest.TestCase):

    CSV_PATH = "IT_Budget_Demo_900_Lines_CLEANED.csv"

    @classmethod
    def setUpClass(cls):
        cls.df, _, _ = validate_and_load_dataset(cls.CSV_PATH)

    def test_risk_radar_detects_real_signals(self):
        risk_df = bi.analyze_contract_risk_radar(self.df)
        self.assertFalse(risk_df.empty)
        # Must detect Critical / High auto-renewal or closure risks
        severities = set(risk_df["Severity"].unique())
        self.assertIn("Critical", severities)
        self.assertIn("High", severities)

    def test_site_closure_lyon_exposure(self):
        exp = bi.analyze_site_closure_exposure(self.df, "FR-LYO-01")
        self.assertEqual(exp["line_count"], 30)
        self.assertIn("EUR", exp["by_currency"])
        eur_buckets = exp["by_currency"]["EUR"]
        # Lyon has shared services, subscriptions, and post-closure commitments
        self.assertGreater(eur_buckets["Shared_Stranded_Risk"], 0)
        self.assertGreater(eur_buckets["Committed_Post_Closure"], 0)
        self.assertGreater(eur_buckets["Subscription_Reallocation"], 0)

    def test_currency_separated_bridge_no_double_counting(self):
        sub_state = {
            "groups": {
                "SUB-FR01-MS-M365-E3-EUR": {
                    "decision": "Yes",
                    "confirmed_quantity": 500,
                    "calculated_total": 179220.00,
                    "is_valid": 1,
                }
            },
            "allocations": {
                "B26-IT-00001": {"allocated_amount": 46633.78},
                "B26-IT-00361": {"allocated_amount": 88695.61},
                "B26-IT-00391": {"allocated_amount": 43890.61},
            }
        }
        bridge_df = bi.compute_currency_separated_bridge(
            self.df, sub_state, row_decisions={}, new_needs=[], owner_id="ALL"
        )
        # Exactly 11 currencies
        self.assertEqual(len(bridge_df), 11)
        eur_row = bridge_df[bridge_df["Currency"] == "EUR"].iloc[0]
        # Only the 3 allocated rows should be counted as Confirmed 2027 (sum = 179,220.00)
        self.assertAlmostEqual(eur_row["Confirmed 2027 (Existing)"], 179220.00, places=2)
        self.assertEqual(eur_row["Reviewed Lines"], 3)

    def test_illustrative_eur_consolidation(self):
        bridge_df = bi.compute_currency_separated_bridge(
            self.df, {"groups": {}, "allocations": {}}, {}, [], owner_id="ALL"
        )
        consol = bi.compute_illustrative_eur_consolidation(bridge_df)
        self.assertIn("Budget_2026_EUR", consol["totals"])
        self.assertGreater(consol["totals"]["Budget_2026_EUR"], 0)


if __name__ == "__main__":
    unittest.main()
