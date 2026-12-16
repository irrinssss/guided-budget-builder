"""
Unit Tests for ML Categorizer (test_ml_categorizer.py)
======================================================
"""

import unittest
from ml_categorizer import CategorizerService, RuleBasedCategorizer


class TestMLCategorizer(unittest.TestCase):

    def setUp(self):
        self.svc = CategorizerService()
        self.baseline = RuleBasedCategorizer()

    def test_baseline_predictions(self):
        # Software license pattern
        self.assertEqual(
            self.baseline.predict_one("Microsoft M365 E3 user licences"),
            "Software licences"
        )
        # Contractor pattern
        self.assertEqual(
            self.baseline.predict_one("TalentHarbor desktop support contractor resource EXT-0014"),
            "External contractors"
        )
        # Hardware pattern
        self.assertEqual(
            self.baseline.predict_one("Lenovo ThinkPad laptop batch"),
            "IT hardware"
        )

    def test_ml_suggest_schema(self):
        res = self.svc.suggest("Microsoft", "Microsoft 365 E3 user licences")
        self.assertIn("suggested_category", res)
        self.assertIn("confidence", res)
        self.assertIn("is_uncertain", res)
        self.assertIn("top_candidates", res)
        self.assertEqual(res["suggested_category"], "Software licences")
        self.assertGreater(res["confidence"], 0.40)

    def test_uncertainty_flag(self):
        # Ambiguous input should flag uncertainty or low confidence
        res = self.svc.suggest("General Supplies", "Office stationery, coffee beans, and breakroom paper towels")
        self.assertTrue(res["is_uncertain"] or res["confidence"] < 0.50)


if __name__ == "__main__":
    unittest.main()
