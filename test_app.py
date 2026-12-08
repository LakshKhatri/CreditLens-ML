"""Session-level integration tests with the actual saved backend, no retraining."""
from copy import deepcopy
from pathlib import Path
import json
import unittest

from streamlit.testing.v1 import AppTest

from predict import predict_application, what_if_application


class StreamlitWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=30).run()
        self.assertFalse(self.app.exception)

    def submit(self):
        self.app.button(key="FormSubmitter:applicant_form-Predict application").click().run()
        self.assertFalse(self.app.exception)

    def example(self):
        self.app.button[0].click().run()
        self.submit()
        self.assertFalse(self.app.error)

    def compare(self):
        self.app.button(key="FormSubmitter:scenario_form-Compare scenario").click().run()
        self.assertFalse(self.app.exception)

    def test_example_prediction_explanation_and_income_comparison(self):
        self.example()
        baseline = deepcopy(self.app.session_state["baseline"])
        self.assertEqual(baseline["income"], 2.315)
        prediction = self.app.session_state["prediction"]
        self.assertEqual(prediction, predict_application(baseline))
        self.assertEqual(self.app.session_state["explanation"]["prediction"], prediction)
        self.assertIn(f"{prediction['approval_probability']:.4%}", [m.value for m in self.app.metric])
        charts = self.app.get("vega_lite_chart")
        self.assertEqual(len(charts), 1)
        spec = json.loads(charts[0].proto.spec)
        self.assertEqual(spec["layer"][0]["mark"]["type"], "bar")
        self.assertIn("percentage points", spec["layer"][0]["encoding"]["x"]["title"])
        self.assertEqual(spec["layer"][0]["encoding"]["y"]["field"], "Input")
        self.app.multiselect(key="scenario_selected").set_value(["income"]).run()
        self.app.number_input(key="scenario_income").set_value(30000.0)
        self.compare()
        result = self.app.session_state["scenario_result"]
        self.assertEqual(result, what_if_application(baseline, {"income": 3.0}))
        self.assertEqual(result["updated"], predict_application({**baseline, "income": 3.0}))
        self.assertAlmostEqual(result["probability_change_percentage_points"],
                               (result["updated"]["approval_probability"] - prediction["approval_probability"]) * 100)
        self.assertEqual(result["label_changed"], prediction["predicted_label"] != result["updated"]["predicted_label"])
        self.assertEqual(self.app.session_state["baseline"], baseline)
        self.assertIn(f"{result['probability_change_percentage_points']:+.4f}", [m.value for m in self.app.metric])
        table = self.app.table[-1].value
        self.assertIn("USD 23,150.00 / year", table["Original"].tolist())
        self.assertIn("USD 30,000.00 / year", table["Hypothetical"].tolist())

    def test_new_successful_baseline_clears_scenario_and_resets_editor(self):
        self.example()
        self.app.multiselect(key="scenario_selected").set_value(["income"]).run()
        self.app.number_input(key="scenario_income").set_value(30000.0)
        self.compare()
        self.app.number_input(key="applicant_income").set_value(40000.0)
        self.submit()
        self.assertEqual(self.app.session_state["baseline"]["income"], 4.0)
        self.assertNotIn("scenario_result", self.app.session_state)
        self.assertEqual(self.app.multiselect(key="scenario_selected").value, [])
        self.app.multiselect(key="scenario_selected").set_value(["income"]).run()
        self.assertEqual(self.app.number_input(key="scenario_income").value, 40000.0)

    def test_invalid_baseline_preserves_last_successful_application(self):
        self.example()
        baseline = deepcopy(self.app.session_state["baseline"])
        self.app.number_input(key="applicant_reports").set_value(-1.0)
        self.submit()
        self.assertTrue(self.app.error)
        self.assertIn("nonnegative whole number", self.app.error[0].value)
        self.assertEqual(self.app.session_state["baseline"], baseline)
        self.assertEqual(self.app.session_state["prediction"], predict_application(baseline))

    def test_invalid_scenario_drops_previous_result_without_changing_baseline(self):
        self.example()
        baseline = deepcopy(self.app.session_state["baseline"])
        self.app.multiselect(key="scenario_selected").set_value(["reports"]).run()
        self.compare()
        self.app.number_input(key="scenario_reports").set_value(1.5)
        self.compare()
        self.assertTrue(self.app.error)
        self.assertNotIn("scenario_result", self.app.session_state)
        self.assertEqual(self.app.session_state["baseline"], baseline)

    def test_missing_values_and_age_imputation_are_explained(self):
        self.example()
        self.app.number_input(key="applicant_income").set_value(None)
        self.app.number_input(key="applicant_age").set_value(0.5)
        self.submit()
        self.assertFalse(self.app.error)
        infos = " ".join(i.value for i in self.app.info)
        self.assertIn("Age below 1 was treated as missing", infos)
        self.assertIn("Annual income (USD) was not provided", infos)
        self.assertIn("saved training median", infos)
        self.assertIsNone(self.app.session_state["baseline"]["income"])
        self.app.multiselect(key="scenario_selected").set_value(["income"]).run()
        self.app.number_input(key="scenario_income").set_value(30000.0)
        self.compare()
        self.assertEqual(self.app.session_state["scenario_result"]["imputed_fields"],
                         {"original": ["age", "income"], "updated": ["age"]})

    def test_multiple_changes_and_empty_comparison(self):
        self.example()
        self.compare()
        self.assertEqual(self.app.session_state["scenario_result"]["probability_change_percentage_points"], 0.0)
        self.app.multiselect(key="scenario_selected").set_value(["income", "owner", "majorcards"]).run()
        self.app.number_input(key="scenario_income").set_value(30000.0)
        self.app.selectbox(key="scenario_owner").select("yes")
        self.app.selectbox(key="scenario_majorcards").select(0)
        self.compare()
        baseline = self.app.session_state["baseline"]
        self.assertEqual(self.app.session_state["scenario_result"], what_if_application(
            baseline, {"income": 3.0, "owner": "yes", "majorcards": 0}))

    def test_initial_state_validation_and_independent_sessions(self):
        self.assertNotIn("baseline", self.app.session_state)
        self.assertEqual(len(self.app.number_input) + len(self.app.selectbox), 9)
        self.submit()
        self.assertTrue(self.app.error)
        self.assertNotIn("baseline", self.app.session_state)
        self.example()
        other = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=30).run()
        self.assertFalse(other.exception)
        self.assertNotIn("baseline", other.session_state)
        self.assertIsNone(other.number_input(key="applicant_income").value)


if __name__ == "__main__":
    unittest.main()
