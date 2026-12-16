"""
Unit Tests for Flexible Schema Recognition & Column Mapper (schema_mapper.py)
=============================================================================
"""

import io
import unittest
import pandas as pd
import schema_mapper as sm
from data_loader import EXPECTED_COLUMNS


class TestSchemaMapper(unittest.TestCase):

    def test_semicolon_csv_and_synonym_detection(self):
        csv_text = (
            "Budget Manager;Site;Vendor;Details;CCY;Qty;2026 Budget;Rate Basis\n"
            "Emma Laurent;Paris HQ;Microsoft;M365 licences;EUR;100;34800;Per unit per month\n"
            "Lukas Weber;Berlin;TalentHarbor;Support contractor;EUR;1;50000;Per person per day\n"
        )

        class FakeUpload:
            name = "custom_export.csv"
            def getvalue(self):
                return csv_text.encode("utf-8")

        raw_df, errs, fhash = sm.read_uploaded_tabular_file(FakeUpload())
        self.assertEqual(errs, [])
        self.assertIsNotNone(raw_df)
        self.assertFalse(sm.is_canonical_schema(raw_df))

        suggestions = sm.suggest_column_mapping(raw_df)
        self.assertEqual(suggestions["Budget Owner"]["source_col"], "Budget Manager")
        self.assertEqual(suggestions["Location"]["source_col"], "Site")
        self.assertEqual(suggestions["Supplier"]["source_col"], "Vendor")
        self.assertEqual(suggestions["Description"]["source_col"], "Details")
        self.assertEqual(suggestions["Currency"]["source_col"], "CCY")
        self.assertEqual(suggestions["Quantity"]["source_col"], "Qty")
        self.assertEqual(suggestions["Budget Amount 2026"]["source_col"], "2026 Budget")

        confirmed_map = {k: v["source_col"] for k, v in suggestions.items()}
        adapted = sm.apply_column_mapping(raw_df, confirmed_map)

        # Must match all 85 canonical columns
        self.assertEqual(list(adapted.columns), EXPECTED_COLUMNS)
        self.assertEqual(adapted["Budget Owner"].iloc[0], "Emma Laurent")
        self.assertEqual(adapted["Legal Entity Code"].iloc[0], "UNASSIGNED")
        self.assertEqual(adapted["Calculation Rule ID"].iloc[0], "SERVICE_TERM")
        self.assertEqual(adapted["Calculation Rule ID"].iloc[1], "CONTRACTOR_DAYS")


if __name__ == "__main__":
    unittest.main()
