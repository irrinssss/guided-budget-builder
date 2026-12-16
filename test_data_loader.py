"""
Unit Tests for Data Ingestion and Validation (data_loader.py)
=============================================================
"""

import unittest
from data_loader import validate_and_load_dataset, get_budget_owners_summary, get_locations_for_owner


class TestDataLoader(unittest.TestCase):

    CSV_PATH = "IT_Budget_Demo_900_Lines_CLEANED.csv"

    def test_load_and_validate_demo_data(self):
        df, errors, file_hash = validate_and_load_dataset(self.CSV_PATH)
        self.assertEqual(errors, [], f"Validation errors found: {errors}")
        self.assertIsNotNone(df)
        self.assertEqual(len(df), 900, "Dataset must have exactly 900 rows")
        self.assertEqual(df["Budget ID"].nunique(), 900, "Must have 900 unique Budget IDs")

    def test_paris_headquarters_distinction(self):
        """Acceptance check: Headquarters is separate from other Paris locations."""
        df, _, _ = validate_and_load_dataset(self.CSV_PATH)
        hq_rows = df[df["Location ID"] == "FR-PAR-01"]
        reg_rows = df[df["Location ID"] == "FR-PAR-02"]

        self.assertFalse(hq_rows.empty)
        self.assertFalse(reg_rows.empty)

        # Verify HQ flag
        self.assertTrue((hq_rows["Headquarters Flag"] == "Yes").all())
        self.assertTrue((reg_rows["Headquarters Flag"] == "No").all())

        # Verify Location Name
        self.assertEqual(hq_rows["Location"].iloc[0], "Paris Group Headquarters")
        self.assertEqual(reg_rows["Location"].iloc[0], "Paris Regional Office")

    def test_budget_owners_and_currencies(self):
        df, _, _ = validate_and_load_dataset(self.CSV_PATH)
        summary = get_budget_owners_summary(df)
        self.assertEqual(len(summary), 19, "Must have exactly 19 budget owners")
        self.assertEqual(df["Currency"].nunique(), 11, "Must have 11 currencies")

    def test_calculation_rules_allowlist(self):
        df, _, _ = validate_and_load_dataset(self.CSV_PATH)
        valid_rules = {"SUB_QTY_MONTH", "SUB_QTY_YEAR", "SERVICE_TERM", "CONTRACTOR_DAYS", "ONE_OFF_REVIEW"}
        unique_rules = set(df["Calculation Rule ID"].unique())
        self.assertEqual(unique_rules, valid_rules)


if __name__ == "__main__":
    unittest.main()
