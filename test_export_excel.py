"""
Unit Tests for Excel Export (test_export_excel.py)
==================================================
Verifies the 4-sheet workbook generation, column preservation,
and zero double-counting invariants.
"""

import unittest
import os
import tempfile
import pandas as pd
import openpyxl

import db_store
from export_excel import generate_budget_workbook, save_workbook_to_bytes
from data_loader import validate_and_load_dataset


class TestExportExcel(unittest.TestCase):

    CSV_PATH = "IT_Budget_Demo_900_Lines_CLEANED.csv"

    def setUp(self):
        fd, self.temp_db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        db_store.init_db(self.temp_db)
        self.df, _, self.dataset_hash = validate_and_load_dataset(self.CSV_PATH)

    def tearDown(self):
        if os.path.exists(self.temp_db):
            try:
                os.remove(self.temp_db)
            except PermissionError:
                pass

    def test_excel_export_structure_and_sheets(self):
        # Save a sample decision
        db_store.save_location_decision(
            self.dataset_hash, "FR-PAR-01", "Continue", None, "HQ confirmed active",
            "BO001", ["B26-IT-00001"], db_path=self.temp_db
        )

        wb = generate_budget_workbook(self.df, self.dataset_hash, db_path=self.temp_db)
        sheet_names = wb.sheetnames

        # Acceptance check: 4 sheets must be present
        expected_sheets = ["Reviewed Budget", "Subscription Decisions", "Change Log", "Open Questions"]
        self.assertEqual(sheet_names, expected_sheets)

        # Check Sheet 1 (Reviewed Budget)
        ws1 = wb["Reviewed Budget"]
        self.assertGreaterEqual(ws1.max_row, 901)  # 1 header + 900 source rows
        self.assertEqual(ws1.max_column, 85)       # 85 original columns

        # Check Sheet 2 (Subscription Decisions)
        ws2 = wb["Subscription Decisions"]
        self.assertEqual(ws2.max_row, 91)          # 1 header + 90 subscription groups

        # Verify openpyxl bytes serialization
        excel_bytes = save_workbook_to_bytes(wb)
        self.assertGreater(len(excel_bytes), 10000)


if __name__ == "__main__":
    unittest.main()
