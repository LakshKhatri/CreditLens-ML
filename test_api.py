"""Integration tests of the HTTP boundary with the real saved ML backend."""
from copy import deepcopy
import json
import unittest
import pandas as pd
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import app, model_units
from predict import predict_application, explain_application, what_if_application, _ARTIFACT


class CreditLensAPITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.example = self.client.get("/api/model").json()["example"]

    def test_example_and_explanation_match_existing_backend(self):
        before = deepcopy(self.example)
        response = self.client.post("/api/analyse", json={"applicant": self.example})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        applicant = model_units(self.example)
        self.assertEqual(applicant["income"], 2.315)
        self.assertEqual(result["prediction"], predict_application(applicant))
        self.assertEqual(result["explanation"], explain_application(applicant))
        direct = _ARTIFACT["model"].predict_proba(pd.DataFrame([applicant], columns=_ARTIFACT["feature_columns"]))[0, 1]
        self.assertAlmostEqual(result["prediction"]["approval_probability"], direct)
        self.assertEqual(result["prediction"]["threshold"], _ARTIFACT["threshold"])
        self.assertEqual(self.example, before)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("set-cookie", response.headers)
        json.dumps(result, allow_nan=False)

    def test_income_comparison_and_empty_changes(self):
        before = deepcopy(self.example)
        changes = {"income": 30000}
        response = self.client.post("/api/what-if", json={"applicant": self.example, "changes": changes})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result, what_if_application(model_units(self.example), {"income": 3.0}))
        expected = predict_application({**model_units(self.example), "income": 3.0})
        self.assertEqual(result["updated"], expected)
        self.assertAlmostEqual(result["probability_change_percentage_points"],
                               (expected["approval_probability"] - result["original"]["approval_probability"]) * 100)
        self.assertEqual(result["label_changed"], result["original"]["predicted_label"] != expected["predicted_label"])
        self.assertEqual(self.example, before)
        self.assertEqual(changes, {"income": 30000})
        empty = self.client.post("/api/what-if", json={"applicant": self.example, "changes": {}}).json()
        self.assertEqual(empty["original"], empty["updated"])
        self.assertEqual(empty["probability_change_percentage_points"], 0.0)

    def test_validation_preserves_raw_types_and_rejects_unknown_fields(self):
        for feature, value in [("income", "30000"), ("income", True), ("reports", -1),
                               ("dependents", 1.5), ("majorcards", 2), ("owner", "YES")]:
            with self.subTest(feature=feature, value=value):
                response = self.client.post("/api/analyse", json={"applicant": {**self.example, feature: value}})
                self.assertEqual(response.status_code, 422)
                self.assertIn(feature, response.json()["message"])
        for changes in [{"inocme": 30000}, {"income": "30000"}, {"majorcards": 2}]:
            with self.subTest(changes=changes):
                response = self.client.post("/api/what-if", json={"applicant": self.example, "changes": changes})
                self.assertEqual(response.status_code, 422)
        invalid = {**self.example, "owner": "YES"}
        response = self.client.post("/api/what-if", json={"applicant": invalid, "changes": {"owner": "yes"}})
        self.assertEqual(response.status_code, 422)
        self.assertIn("owner", response.json()["message"])

    def test_envelopes_and_malformed_json_return_safe_errors(self):
        for payload in [{}, {"applicant": []}, {"applicant": self.example, "unknown": "private value"}]:
            response = self.client.post("/api/analyse", json=payload)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn("private value", response.text)
        response = self.client.post("/api/analyse", content='{"applicant": "private value",',
                                    headers={"Content-Type": "application/json"})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("private value", response.text)
        self.assertNotIn("Traceback", response.text)

    def test_missing_values_and_age_imputation_remain_visible(self):
        applicant = {**self.example, "income": None, "age": 0.5}
        response = self.client.post("/api/analyse", json={"applicant": applicant})
        self.assertEqual(response.status_code, 200)
        rows = response.json()["explanation"]["contributions"]
        imputed = {row["input_feature"]: row for row in rows if row["imputed"]}
        self.assertEqual(set(imputed), {"income", "age"})
        self.assertEqual(imputed["age"]["imputation_reason"], "age_below_1")
        self.assertIsNone(imputed["income"]["raw_value"])
        json.dumps(response.json(), allow_nan=False)

    def test_only_local_frontend_origins_are_allowed(self):
        for origin in ["http://127.0.0.1:5173", "http://localhost:5173"]:
            response = self.client.options("/api/analyse", headers={"Origin": origin,
                "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Content-Type"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["access-control-allow-origin"], origin)
        response = self.client.post("/api/analyse", json={"applicant": self.example},
                                    headers={"Origin": "https://unrelated.example"})
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("access-control-allow-origin", response.headers)
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_internal_errors_are_generic_and_model_info_is_verified(self):
        with patch("api.backend.explain_application", side_effect=RuntimeError("private internal details")):
            response = self.client.post("/api/analyse", json={"applicant": self.example})
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private internal details", response.text)
        self.assertNotIn("Traceback", response.text)
        model = self.client.get("/api/model").json()
        self.assertEqual(model["threshold"], _ARTIFACT["threshold"])
        self.assertEqual(model["dataset"]["rows"], _ARTIFACT["metadata"]["dataset"]["rows"])
        self.assertEqual(model["name"], _ARTIFACT["metadata"]["model_name"])
        self.assertEqual(model["evaluation"], _ARTIFACT["metadata"]["evaluation"])
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
