"""
Unit Tests for Local Persistence (db_store.py)
================================================
"""

import unittest
import os
import tempfile
from decimal import Decimal
import db_store


class TestDbStore(unittest.TestCase):

    def setUp(self):
        # Use an isolated temporary database for testing
        fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        db_store.init_db(self.temp_db_path)
        self.dataset_hash = "test_hash_12345"
        self.owner_id = "BO001"

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except PermissionError:
                pass

    def test_session_lifecycle(self):
        # Save session
        db_store.save_session(
            self.dataset_hash, self.owner_id, "location", ["welcome"],
            status="Saved draft", db_path=self.temp_db_path
        )
        session = db_store.get_session(self.dataset_hash, self.owner_id, db_path=self.temp_db_path)
        self.assertIsNotNone(session)
        self.assertEqual(session["current_stage"], "location")
        self.assertEqual(session["completed_stages"], ["welcome"])
        self.assertEqual(session["status"], "Saved draft")

        # Try to save as Finance approved -> should be capped at Ready for Finance review
        db_store.save_session(
            self.dataset_hash, self.owner_id, "export", ["welcome", "location"],
            status="Finance approved", db_path=self.temp_db_path
        )
        session2 = db_store.get_session(self.dataset_hash, self.owner_id, db_path=self.temp_db_path)
        self.assertEqual(session2["status"], "Ready for Finance review")

    def test_invalidation_cascade_on_entity_change(self):
        """
        Acceptance requirement:
        'If a change would move a subscription between company groups,
        invalidate the affected group decision and ask for reconfirmation.'
        """
        group_id = "SUB-FR01-MS-M365-E3-EUR"
        db_store.save_subscription_group_decision(
            self.dataset_hash, group_id, "Yes", 500, 29.87, "Month", 12,
            179220.0, self.owner_id, "EUR",
            allocations={"B26-IT-00001": 179220.0},
            weights={"B26-IT-00001": 500},
            db_path=self.temp_db_path
        )

        sub_data = db_store.get_subscription_decisions(self.dataset_hash, db_path=self.temp_db_path)
        self.assertEqual(sub_data["groups"][group_id]["is_valid"], 1)

        # Now change legal entity for B26-IT-00001 from FR01 to FR02
        db_store.save_legal_entity_decision(
            self.dataset_hash, "B26-IT-00001", "FR-PAR-01", "FR02",
            "Moved entity to FR02", self.owner_id, "FR01",
            subscription_group_id=group_id, db_path=self.temp_db_path
        )

        # Group decision MUST be invalidated!
        sub_data_after = db_store.get_subscription_decisions(self.dataset_hash, db_path=self.temp_db_path)
        self.assertEqual(sub_data_after["groups"][group_id]["is_valid"], 0)
        self.assertIn("Invalidated", sub_data_after["groups"][group_id]["invalidation_reason"])

    def test_new_need_sequential_id(self):
        new_id1 = db_store.save_new_need(self.dataset_hash, {
            "owner_id": self.owner_id,
            "location_id": "FR-PAR-01",
            "legal_entity_code": "FR01",
            "supplier": "New AI Vendor",
            "description": "Copilot licence add-on",
            "cost_category": "Software licences",
            "currency": "EUR",
            "quantity": 10,
            "unit_rate": 30.0,
            "amount": 300.0
        }, db_path=self.temp_db_path)
        self.assertEqual(new_id1, "B27-NEW-00001")

        new_id2 = db_store.save_new_need(self.dataset_hash, {
            "owner_id": self.owner_id,
            "location_id": "FR-PAR-01",
            "legal_entity_code": "FR01",
            "supplier": "Cisco",
            "description": "Branch router replacement",
            "cost_category": "IT hardware",
            "currency": "EUR",
            "quantity": 1,
            "unit_rate": 4500.0,
            "amount": 4500.0
        }, db_path=self.temp_db_path)
        self.assertEqual(new_id2, "B27-NEW-00002")

    def test_dataset_scoping(self):
        """Old decisions must not show up for a different dataset hash."""
        db_store.save_location_decision(
            "HASH_A", "FR-PAR-01", "Continue", None, "HQ is active", self.owner_id, ["B26-IT-00001"], db_path=self.temp_db_path
        )
        decisions_a = db_store.get_location_decisions("HASH_A", db_path=self.temp_db_path)
        decisions_b = db_store.get_location_decisions("HASH_B", db_path=self.temp_db_path)

        self.assertIn("FR-PAR-01", decisions_a)
        self.assertNotIn("FR-PAR-01", decisions_b)

    def test_location_closure_transfer_and_cancellation(self):
        actions = [
            {
                "budget_id": "B26-IT-00034",
                "action": "TRANSFER",
                "target_location_id": "FR-PAR-01",
                "target_location_name": "Paris Group Headquarters",
                "reason": "Transfer backup capacity to HQ",
            },
            {
                "budget_id": "B26-IT-00038",
                "action": "FLAG_COMMITMENT",
                "target_location_id": None,
                "target_location_name": None,
                "reason": "Active internet circuit past closure",
            },
            {
                "budget_id": "B26-IT-00049",
                "action": "CANCEL",
                "target_location_id": None,
                "target_location_name": None,
                "reason": "Canceled local one-off",
            },
        ]
        db_store.save_location_closure_actions(
            self.dataset_hash, "FR-LYO-01", actions, self.owner_id, db_path=self.temp_db_path
        )
        transfers = db_store.get_location_transfers(self.dataset_hash, db_path=self.temp_db_path)
        self.assertEqual(transfers["B26-IT-00034"]["action"], "TRANSFER")
        self.assertEqual(transfers["B26-IT-00034"]["target_location_id"], "FR-PAR-01")
        row_decs = db_store.get_row_decisions(self.dataset_hash, db_path=self.temp_db_path)
        self.assertEqual(row_decs["B26-IT-00049"]["decision"], "End")
        self.assertEqual(row_decs["B26-IT-00038"]["review_status"], "Flagged for review")


if __name__ == "__main__":
    unittest.main()
