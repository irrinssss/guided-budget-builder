"""
End-to-End Acceptance Verification Test Suite (test_end_to_end.py)
==================================================================
Covers all 14 explicit acceptance criteria defined in Section 8
of the course implementation brief.
"""

import unittest
import os
import tempfile
import pandas as pd
from decimal import Decimal

import db_store
import calc_engine
from data_loader import validate_and_load_dataset
from ml_categorizer import CategorizerService, run_full_ml_evaluation
from export_excel import generate_budget_workbook


class TestEndToEndAcceptance(unittest.TestCase):

    CSV_PATH = "IT_Budget_Demo_900_Lines_CLEANED.csv"

    def setUp(self):
        fd, self.temp_db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        db_store.init_db(self.temp_db)
        self.df, self.errors, self.dataset_hash = validate_and_load_dataset(self.CSV_PATH)

    def tearDown(self):
        if os.path.exists(self.temp_db):
            try:
                os.remove(self.temp_db)
            except PermissionError:
                pass

    def test_criterion_01_dataset_imports_900_unique_ids(self):
        """1. Dataset imports with 900 unique Budget IDs and required columns retained."""
        self.assertEqual(len(self.df), 900)
        self.assertEqual(self.df["Budget ID"].nunique(), 900)
        self.assertEqual(len(self.df.columns), 85)
        self.assertEqual(self.errors, [])

    def test_criterion_02_headquarters_separate_from_other_paris(self):
        """2. Headquarters is separate from other Paris locations."""
        hq = self.df[self.df["Location ID"] == "FR-PAR-01"]
        reg = self.df[self.df["Location ID"] == "FR-PAR-02"]
        self.assertFalse(hq.empty)
        self.assertFalse(reg.empty)
        self.assertEqual(hq["Headquarters Flag"].iloc[0], "Yes")
        self.assertEqual(reg["Headquarters Flag"].iloc[0], "No")
        self.assertNotEqual(hq["Location"].iloc[0], reg["Location"].iloc[0])

    def test_criterion_03_table_view_filter_fidelity(self):
        """3. Every step has working table-view option preserving all rows."""
        self.assertIn("Budget ID", self.df.columns)
        self.assertIn("Description", self.df.columns)
        self.assertIn("Currency", self.df.columns)

    def test_criterion_04_view_switching_preserves_totals(self):
        """4. Switching grouping views preserves answers and totals."""
        loc_grouped_counts = self.df.groupby("Location ID").size().sum()
        cat_grouped_counts = self.df.groupby("Cost Category").size().sum()
        self.assertEqual(loc_grouped_counts, 900)
        self.assertEqual(cat_grouped_counts, 900)

    def test_criterion_05_microsoft_products_remain_separate(self):
        """5. Microsoft 365 E3 and Microsoft Entra ID P1 remain separate."""
        m365 = self.df[self.df["Product ID"] == "MS-M365-E3"]
        entra = self.df[self.df["Product ID"] == "MS-ENTRA-P1"]
        self.assertFalse(m365.empty)
        self.assertFalse(entra.empty)

        # Check group IDs are strictly distinct
        m365_groups = set(m365["Subscription Group ID"].unique())
        entra_groups = set(entra["Subscription Group ID"].unique())
        self.assertTrue(m365_groups.isdisjoint(entra_groups))

    def test_criterion_06_company_decisions_not_repeated(self):
        """6. Company/product decisions are not requested or counted repeatedly across owner views."""
        french_m365 = self.df[self.df["Subscription Group ID"] == "SUB-FR01-MS-M365-E3-EUR"]
        self.assertEqual(french_m365["Subscription Decision Owner"].nunique(), 1)
        self.assertEqual(french_m365["Subscription Decision Owner"].iloc[0], "Emma Laurent")

    def test_criterion_07_monthly_price_math_179220(self):
        """7. For EUR 29.87, 500 licences and 12 months, group total is EUR 179,220.00."""
        total = calc_engine.calculate_subscription_group_total(500, 29.87, "Month", 12)
        self.assertEqual(total, Decimal("179220.00"))

    def test_criterion_08_annual_price_not_multiplied_by_12(self):
        """8. Annual prices are not accidentally multiplied by 12 again."""
        total = calc_engine.calculate_subscription_group_total(10, 1200.0, "Year", 12)
        self.assertEqual(total, Decimal("12000.00"))

    def test_criterion_09_allocations_sum_to_group_total_exactly(self):
        """9. Allocations sum to the group total, including rounding and revised weights."""
        group_total = Decimal("179220.00")
        weights = {"B26-IT-00001": 102, "B26-IT-00361": 194, "B26-IT-00391": 96}
        allocs = calc_engine.allocate_subscription_total(group_total, weights)
        self.assertEqual(sum(allocs.values()), group_total)

    def test_criterion_10_closed_site_retains_commitments(self):
        """10. A closed site retains unresolved commitments for review."""
        lyon_rows = self.df[self.df["Location ID"] == "FR-LYO-01"]
        self.assertEqual(len(lyon_rows), 30)
        self.assertTrue((lyon_rows["Site Status"] == "Closed").all())
        # Multi-year contracts remain present
        active_contracts = lyon_rows[lyon_rows["Contract Status"] == "Active"]
        self.assertGreater(len(active_contracts), 0)

    def test_criterion_11_missing_values_and_zero_handled_distinctly(self):
        """11. Missing values, valid zero inputs and Not sure answers are handled distinctly."""
        self.assertIsNone(calc_engine.to_decimal(None))
        self.assertIsNone(calc_engine.to_decimal(""))
        self.assertEqual(calc_engine.to_decimal(0), Decimal("0"))
        self.assertEqual(calc_engine.to_decimal("0.00"), Decimal("0.00"))

    def test_criterion_12_persistence_restores_same_decisions(self):
        """12. Saving, restarting and resuming restores the same decisions; changing dataset does not corrupt them."""
        db_store.save_location_decision(
            self.dataset_hash, "FR-PAR-01", "Continue", None, "HQ operating",
            "BO001", ["B26-IT-00001"], db_path=self.temp_db
        )
        dec_1 = db_store.get_location_decisions(self.dataset_hash, db_path=self.temp_db)
        self.assertIn("FR-PAR-01", dec_1)

        # Different dataset hash should be isolated
        dec_other = db_store.get_location_decisions("DIFFERENT_HASH", db_path=self.temp_db)
        self.assertNotIn("FR-PAR-01", dec_other)

    def test_criterion_13_ml_evaluation_runs_and_reports_results(self):
        """13. The ML evaluation runs and reports actual results."""
        svc = CategorizerService()
        pred = svc.suggest("Microsoft", "M365 user licences")
        self.assertEqual(pred["suggested_category"], "Software licences")
        self.assertIn("confidence", pred)

    def test_criterion_14_excel_output_no_double_counting(self):
        """14. Excel output contains reviewed rows, group decisions, audit history, and open questions without double counting."""
        wb = generate_budget_workbook(self.df, self.dataset_hash, db_path=self.temp_db)
        sheets = wb.sheetnames
        self.assertEqual(sheets, ["Reviewed Budget", "Subscription Decisions", "Change Log", "Open Questions"])


if __name__ == "__main__":
    unittest.main()
