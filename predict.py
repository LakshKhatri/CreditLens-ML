"""Predict one applicant using the saved pipeline and its saved threshold.

Use raw values in the same units and coding as AER_CreditCard_15000.csv.
Income is annual income in USD 10,000 units (2.315 = USD 23,150/year).
See documentation/PROJECT_STATUS_HISTORY.md for verified definitions and source references.
Dependents interpretation and majorcards count semantics remain unresolved;
keep the existing encoding, including majorcards restricted to 0/1.
Numerical missing values may be None or NaN; categories must match exactly.
"""

from pathlib import Path
from numbers import Real
import json
import argparse

import joblib
import numpy as np
import pandas as pd


# Resolve relative to this file, independently of the terminal directory.
_MODEL_PATH = Path(__file__).resolve().parent / "models" / "credit_card_approval.joblib"
_ARTIFACT = joblib.load(_MODEL_PATH)
_PIPELINE = _ARTIFACT["model"]
_EXPECTED_FEATURES = list(_ARTIFACT["feature_columns"])
_PREPROCESSOR = _PIPELINE.named_steps["preprocessor"]
_NUMERIC_FEATURES = list(next(
    columns for name, transformer, columns in _PREPROCESSOR.transformers_
    if name == "numeric"
))
_CATEGORICAL_FEATURES = list(next(
    columns for name, transformer, columns in _PREPROCESSOR.transformers_
    if name == "categorical"
))
_ENCODER = _PREPROCESSOR.named_transformers_["categorical"].named_steps["encoder"]
_CATEGORY_VALUES = {
    feature: categories.tolist()
    for feature, categories in zip(_CATEGORICAL_FEATURES, _ENCODER.categories_)
}
# Keep the installed historical artifact usable until verified lineage permits
# retraining. New artifacts carry these facts directly; this fallback describes
# only the existing, previously evaluated logistic artifact.
if 'metadata' not in _ARTIFACT:
    _ARTIFACT['metadata'] = {
        'model_name': type(_PIPELINE.named_steps['classifier']).__name__,
        'evaluation': {'accuracy': .754, 'balanced_accuracy': .733, 'roc_auc': .793},
        'dataset': {'name': 'AER_credit_card_data.csv (previous model)', 'rows': 1319,
                    'training_rows': 1055, 'test_rows': 264, 'original_test_rows': 264},
        'feature_columns': _EXPECTED_FEATURES,
        'class_labels': _ARTIFACT['class_labels'],
        'confusion_matrix': [[41, 18], [47, 158]],
        'validation_comparison': [],
        'explanation_reference': {
            **dict(zip(_NUMERIC_FEATURES,
                       map(float, _PREPROCESSOR.named_transformers_['numeric'].named_steps['imputer'].statistics_))),
            **{feature: str(categories[0]) for feature, categories in zip(_CATEGORICAL_FEATURES, _ENCODER.categories_)}
        }
    }
# Integer-valued, nonnegative coding in the existing CSV; majorcards is binary.
_INTEGER_FEATURES = {"reports", "dependents", "months", "majorcards", "active"}


def _prepare_application(applicant):
    """Share the original validation and cleaning without changing its rules."""
    if not isinstance(applicant, dict):
        raise TypeError("applicant must be a dictionary of raw input features.")

    missing = [feature for feature in _EXPECTED_FEATURES if feature not in applicant]
    unexpected = [feature for feature in applicant if feature not in _EXPECTED_FEATURES]
    field_errors = []
    if missing:
        field_errors.append("Missing required fields: " + ", ".join(missing))
    if unexpected:
        field_errors.append("Unexpected fields: " + ", ".join(repr(key) for key in unexpected))
    if field_errors:
        raise ValueError("Invalid applicant fields. " + "; ".join(field_errors) + ".")

    # Copy values so age cleaning never modifies the caller's dictionary.
    cleaned = dict(applicant)
    for feature in _NUMERIC_FEATURES:
        value = cleaned[feature]
        if value is None or value is pd.NA:
            cleaned[feature] = np.nan
            continue
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
            raise ValueError(f"{feature}: expected a number or None/NaN, got {value!r}.")
        try:
            value = float(value)
        except (OverflowError, ValueError):
            raise ValueError(f"{feature}: number is outside the supported range.") from None
        if np.isnan(value):
            cleaned[feature] = np.nan
            continue
        if not np.isfinite(value):
            raise ValueError(f"{feature}: infinite values are not allowed.")
        if feature == "age" and value < 1:
            cleaned[feature] = np.nan
            continue
        if feature in _INTEGER_FEATURES and (value < 0 or not value.is_integer()):
            raise ValueError(f"{feature}: expected a nonnegative whole number or None/NaN.")
        if feature == "majorcards" and value not in (0, 1):
            raise ValueError("majorcards: expected 0 or 1, or None/NaN.")
        cleaned[feature] = value

    for feature, allowed in _CATEGORY_VALUES.items():
        value = cleaned[feature]
        if not isinstance(value, str) or value not in allowed:
            raise ValueError(
                f"{feature}: expected one of {allowed!r} exactly; got {value!r}."
            )

    return pd.DataFrame([cleaned], columns=_EXPECTED_FEATURES)


def predict_application(applicant):
    """Return an approval probability and threshold-based prediction.

    applicant must contain exactly the artifact's feature_columns.
    Numeric inputs must be real numbers, None, or NaN (not booleans or
    numeric strings). Infinite numbers are invalid. Integer-coded features
    must be nonnegative whole numbers; majorcards must be 0 or 1.
    Ages below 1 become NaN, matching the original cleaning step.
    owner and selfemp must match the fitted categories exactly.
    """
    inputs = _prepare_application(applicant)
    approval_column = _PIPELINE.classes_.tolist().index(1)
    probability = float(_PIPELINE.predict_proba(inputs)[0, approval_column])
    threshold = float(_ARTIFACT["threshold"])
    predicted_label = int(probability >= threshold)
    return {
        "approval_probability": probability,
        "predicted_label": predicted_label,
        "predicted_outcome": _ARTIFACT["class_labels"][predicted_label],
        "threshold": threshold
    }


def _explanation_value(value):
    """Represent missing raw values explicitly as None in explanation data."""
    if value is None or value is pd.NA:
        return None
    if isinstance(value, Real) and np.isnan(float(value)):
        return None
    return value.item() if isinstance(value, np.generic) else value


def what_if_application(applicant, changes):
    """Compare hypothetical inputs using the saved prediction rules.

    changes must be a dictionary containing only saved input feature names.
    Both applications pass existing validation, even when changes is empty.
    Supplied fields (including equal values) are reported in artifact order.
    Probability change is (updated - original) * 100 percentage points.
    Raw missing values are returned as JSON null; imputed fields are flagged.
    The caller's dictionaries are never modified. No model is fitted here.
    """
    if not isinstance(changes, dict):
        raise TypeError("changes must be a dictionary of raw input features.")
    unexpected = [feature for feature in changes if feature not in _EXPECTED_FEATURES]
    if unexpected:
        raise ValueError(
            "Unexpected change fields: " + ", ".join(repr(key) for key in unexpected) + "."
        )

    # Validate the original before applying changes; changes cannot repair it.
    original_inputs = _prepare_application(applicant)
    modified = applicant.copy()
    modified.update(changes)
    updated_inputs = _prepare_application(modified)
    original = predict_application(applicant)
    updated = predict_application(modified)

    def json_value(value):
        value = _explanation_value(value)
        # Existing validation also accepts Real types such as numpy scalars
        # and Fraction; convert them to JSON-compatible Python numbers.
        if isinstance(value, Real) and not isinstance(value, (int, float)):
            return float(value)
        return value

    return {
        "changes": {
            feature: {
                "original": json_value(applicant[feature]),
                "updated": json_value(modified[feature])
            }
            for feature in _EXPECTED_FEATURES if feature in changes
        },
        "original": original,
        "updated": updated,
        "probability_change_percentage_points": (
            updated["approval_probability"] - original["approval_probability"]
        ) * 100,
        "label_changed": original["predicted_label"] != updated["predicted_label"],
        "threshold": original["threshold"],
        "imputed_fields": {
            "original": [feature for feature in _NUMERIC_FEATURES
                         if pd.isna(original_inputs.iloc[0][feature])],
            "updated": [feature for feature in _NUMERIC_FEATURES
                        if pd.isna(updated_inputs.iloc[0][feature])]
        },
        "interpretation": (
            "Hypothetical changes in the model's prediction, not causal effects, "
            "financial advice, or guaranteed real-world approval. Imputed fields "
            "use saved training medians, not known applicant facts."
        )
    }


def explain_application(applicant):
    """Exact nine-input Shapley decomposition against one saved reference applicant.

    All 512 feature coalitions are scored in one batch by the fitted pipeline.
    Contributions are percentage points of approval probability, with no
    coefficient assumption or runtime fitting. This is a reference-dependent
    model explanation, not a causal or population-average SHAP estimate.
    """
    from math import factorial
    inputs = _prepare_application(applicant)
    prediction = predict_application(applicant)
    reference = _ARTIFACT['metadata']['explanation_reference']
    n = len(_EXPECTED_FEATURES)
    coalitions = pd.DataFrame([
        {feature: inputs.iloc[0][feature] if mask & (1 << i) else reference[feature]
         for i, feature in enumerate(_EXPECTED_FEATURES)}
        for mask in range(1 << n)
    ], columns=_EXPECTED_FEATURES)
    column = list(_PIPELINE.classes_).index(1)
    scores = _PIPELINE.predict_proba(coalitions)[:, column] * 100
    medians = _PREPROCESSOR.named_transformers_['numeric'].named_steps['imputer'].statistics_
    contributions = []
    for i, feature in enumerate(_EXPECTED_FEATURES):
        contribution = sum(
            factorial(mask.bit_count()) * factorial(n - mask.bit_count() - 1) / factorial(n)
            * (scores[mask | (1 << i)] - scores[mask])
            for mask in range(1 << n) if not mask & (1 << i)
        )
        imputed = feature in _NUMERIC_FEATURES and bool(pd.isna(inputs.iloc[0][feature]))
        raw = _explanation_value(applicant[feature])
        contributions.append({
            'feature': feature, 'input_feature': feature, 'raw_value': raw,
            'cleaned_value': _explanation_value(inputs.iloc[0][feature]),
            'imputed': imputed,
            'imputation_reason': ('age_below_1' if feature == 'age' and raw is not None
                                  else 'missing_input') if imputed else None,
            'value_after_imputation': float(medians[_NUMERIC_FEATURES.index(feature)])
                                      if imputed else _explanation_value(inputs.iloc[0][feature]),
            'reference': {'kind': 'saved_training_reference', 'value': reference[feature]},
            'contribution': float(contribution),
            'direction': 'increases_model_score' if contribution > 0 else
                         'decreases_model_score' if contribution < 0 else 'zero_at_this_input'
        })
    reconstructed = float(scores[0] + sum(row['contribution'] for row in contributions))
    np.testing.assert_allclose(reconstructed, prediction['approval_probability'] * 100, atol=1e-8)
    return {
        'prediction': prediction,
        'model_statement': 'model predicts ' + prediction['predicted_outcome'].lower(),
        'method': 'Exact single-reference Shapley values over nine raw inputs',
        'units': 'percentage points of approval probability',
        'raw_input': {f: _explanation_value(applicant[f]) for f in _EXPECTED_FEATURES},
        'intercept': float(scores[0]),
        'reference_applicant': reference,
        'contributions': contributions,
        'largest_positive_contributions': sorted(
            [r for r in contributions if r['contribution'] > 0], key=lambda r: -r['contribution'])[:3],
        'largest_negative_contributions': sorted(
            [r for r in contributions if r['contribution'] < 0], key=lambda r: r['contribution'])[:3],
        'reconstructed_score': reconstructed,
        'verification': {'reference_plus_contributions_matches_probability': True},
        'interpretation': (
            'Exact Shapley contributions in percentage points relative to one saved reference '
            'applicant (training numeric medians, owner=no, selfemp=no). Reference probability '
            'plus contributions equals this prediction. Correlated-feature combinations can be '
            'unusual. These are model associations, not causal effects or bank decision reasons. '
            'Imputed values are substitutes, not known applicant facts.'
        )
    }


if __name__ == "__main__":
    # Actual training applicant: CSV row index 647 under the original split.
    example_applicant = {
        "reports": 2,
        "age": 30.75,
        "income": 2.315,
        "owner": "no",
        "selfemp": "no",
        "dependents": 1,
        "months": 17,
        "majorcards": 1,
        "active": 8
    }
    parser = argparse.ArgumentParser(description="Predict, explain, or compare hypothetical saved model outputs.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--explain", action="store_true", help="Show individual score contributions.")
    modes.add_argument(
        "--what-if", action="store_true",
        help="Compare income 2.315 vs 3.0 (USD 23,150 vs 30,000 annually)."
    )
    args = parser.parse_args()
    result = (
        what_if_application(example_applicant, {"income": 3.0}) if args.what_if
        else explain_application(example_applicant) if args.explain
        else predict_application(example_applicant)
    )
    print(json.dumps(result, indent=2))
