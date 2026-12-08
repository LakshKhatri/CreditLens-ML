"""Regression checks for hypothetical comparisons; no fitting or evaluation."""

from copy import deepcopy
from fractions import Fraction
import json
import unittest

import numpy as np
import pandas as pd

from predict import _ARTIFACT, explain_application, predict_application, what_if_application


class WhatIfApplicationTests(unittest.TestCase):
    def setUp(self):
        # Existing training example at CSV index 647, not a selected test scenario.
        self.applicant = {
            "reports": 2, "age": 30.75, "income": 2.315, "owner": "no",
            "selfemp": "no", "dependents": 1, "months": 17,
            "majorcards": 1, "active": 8
        }

    def test_empty_changes(self):
        result = what_if_application(self.applicant, {})
        self.assertEqual(result["original"], predict_application(self.applicant))
        self.assertEqual(result["original"], result["updated"])
        self.assertEqual(result["changes"], {})
        self.assertEqual(result["probability_change_percentage_points"], 0.0)
        self.assertFalse(result["label_changed"])
        self.assertEqual(result["threshold"], _ARTIFACT["threshold"])

    def test_income_scenario_matches_direct_prediction_without_mutation(self):
        before = deepcopy(self.applicant)
        changes = {"income": 3.0}
        result = what_if_application(self.applicant, changes)
        modified = {**self.applicant, **changes}
        self.assertEqual(result["original"], predict_application(self.applicant))
        self.assertEqual(result["updated"], predict_application(modified))
        self.assertEqual(result["changes"], {"income": {"original": 2.315, "updated": 3.0}})
        self.assertEqual(result["probability_change_percentage_points"],
                         (result["updated"]["approval_probability"] -
                          result["original"]["approval_probability"]) * 100)
        self.assertEqual(result["label_changed"],
                         result["original"]["predicted_label"] !=
                         result["updated"]["predicted_label"])
        self.assertEqual(self.applicant, before)
        self.assertEqual(changes, {"income": 3.0})
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_invalid_changes_are_rejected(self):
        cases = [
            ({"income": "3.0"}, "income"),
            ({"income": True}, "income"),
            ({"income": float("inf")}, "income"),
            ({"reports": -1}, "reports"),
            ({"dependents": 1.5}, "dependents"),
            ({"majorcards": 2}, "majorcards"),
            ({"owner": "YES"}, "owner"),
            ({"selfemp": None}, "selfemp"),
            ({"inocme": 3.0}, "Unexpected change fields.*inocme"),
            ({"income": 3.0, "typo": 1}, "Unexpected change fields.*typo"),
        ]
        before = deepcopy(self.applicant)
        for changes, message in cases:
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ValueError, message):
                    what_if_application(self.applicant, changes)
                self.assertEqual(self.applicant, before)

    def test_original_must_be_valid_even_if_changes_would_repair_it(self):
        invalid = {**self.applicant, "owner": "YES"}
        with self.assertRaisesRegex(ValueError, "owner"):
            what_if_application(invalid, {"owner": "yes"})
        missing = self.applicant.copy()
        del missing["income"]
        with self.assertRaisesRegex(ValueError, "Missing required fields.*income"):
            what_if_application(missing, {"income": 3.0})
        with self.assertRaisesRegex(ValueError, "Unexpected fields"):
            what_if_application({**self.applicant, "typo": 1}, {})

    def test_dictionary_types_required(self):
        with self.assertRaisesRegex(TypeError, "applicant must be a dictionary"):
            what_if_application([], {})
        for changes in [None, [], [("income", 3.0)]]:
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(TypeError, "changes must be a dictionary"):
                    what_if_application(self.applicant, changes)

    def test_missing_values_and_age_cleaning_are_flagged_and_json_safe(self):
        for missing in [None, float("nan"), pd.NA, np.float64("nan")]:
            with self.subTest(missing=missing):
                applicant = {**self.applicant, "income": missing}
                result = what_if_application(applicant, {"income": np.float64(3.0), "age": 0.5})
                self.assertIsNone(result["changes"]["income"]["original"])
                self.assertEqual(result["imputed_fields"],
                                 {"original": ["income"], "updated": ["age"]})
                self.assertEqual(result["updated"], predict_application(
                    {**applicant, "income": 3.0, "age": 0.5}))
                json.dumps(result, allow_nan=False)
                self.assertIs(applicant["income"], missing)
                self.assertEqual(applicant["age"], 30.75)
        result = what_if_application(self.applicant, {"income": None})
        self.assertEqual(result["imputed_fields"]["updated"], ["income"])
        self.assertIsNone(result["changes"]["income"]["updated"])
        json.dumps(result, allow_nan=False)

    def test_supported_numeric_types_and_multiple_changes(self):
        changes = {"income": Fraction(3, 1), "reports": np.int64(1), "owner": "yes"}
        result = what_if_application(self.applicant, changes)
        self.assertEqual(result["updated"], predict_application({**self.applicant, **changes}))
        self.assertEqual(list(result["changes"]), ["reports", "income", "owner"])
        json.dumps(result, allow_nan=False)
        same = what_if_application(self.applicant, {"income": self.applicant["income"]})
        self.assertEqual(same["probability_change_percentage_points"], 0.0)
        self.assertIn("income", same["changes"])

    def test_existing_explanation_still_agrees_with_prediction(self):
        explanation = explain_application(self.applicant)
        self.assertEqual(explanation["prediction"], predict_application(self.applicant))
        self.assertTrue(all(explanation["verification"].values()))


if __name__ == "__main__":
    unittest.main()
