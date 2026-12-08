"""Batch income exploration and comparisons of independently fitted pipelines."""
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING
from functools import lru_cache
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import predict as backend
from income_conversion import model_units, HOUSEHOLD_PPP

ROOT = Path(__file__).resolve().parent
MAX_POINTS = 2001
MODEL_NAMES = [r['model'] for r in backend._ARTIFACT['metadata']['validation_comparison']]


def artifact_contract(artifact):
    features = artifact['feature_columns']
    if features != backend._EXPECTED_FEATURES:
        raise ValueError('Incompatible feature order')
    pipeline = artifact['model']
    if list(pipeline.feature_names_in_) != features:
        raise ValueError('Pipeline preprocessing does not match saved feature order')
    if list(pipeline.named_steps['preprocessor'].feature_names_in_) != features:
        raise ValueError('Preprocessor feature order mismatch')
    expected_types = {'Logistic Regression': 'LogisticRegression', 'Decision Tree': 'DecisionTreeClassifier',
                      'Random Forest': 'RandomForestClassifier', 'Extra Trees': 'ExtraTreesClassifier',
                      'XGBoost': 'XGBClassifier', 'CatBoost': 'CatBoostClassifier'}
    metadata = artifact['metadata']
    if type(pipeline.named_steps['classifier']).__name__ != expected_types[metadata['model_name']]:
        raise ValueError('Classifier identity does not match saved model name')
    actual_settings = pipeline.named_steps['classifier'].get_params()
    for key, saved in metadata['settings'].items():
        actual = actual_settings[key]
        both_nan = isinstance(saved, float) and isinstance(actual, float) and math.isnan(saved) and math.isnan(actual)
        if not both_nan and actual != saved:
            raise ValueError('Classifier settings do not match metadata')
    labels = artifact['class_labels']
    classes = list(pipeline.classes_)
    approval = [c for c in classes if labels.get(c, labels.get(str(c))) == 'Approved']
    rejection = [c for c in classes if labels.get(c, labels.get(str(c))) == 'Rejected']
    if len(approval) != 1 or len(rejection) != 1 or len(classes) != 2:
        raise ValueError('Missing or ambiguous approval-class mapping')
    threshold = float(artifact['threshold'])
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError('Invalid saved threshold')
    if threshold != float(metadata['threshold']):
        raise ValueError('Threshold does not match metadata')
    return classes.index(approval[0]), threshold, approval[0], rejection[0]


@lru_cache(maxsize=6)
def comparison_artifact(name):
    if name == backend._ARTIFACT['metadata']['model_name']:
        artifact = backend._ARTIFACT
    else:
        slug = name.lower().replace(' ', '_')
        artifact = joblib.load(ROOT / 'models/comparison' / f'{slug}.joblib')
    artifact_contract(artifact)
    if artifact['metadata']['model_name'] != name:
        raise ValueError('Model identity does not match artifact')
    return artifact


def prediction_record(score, artifact):
    _, threshold, approval, rejection = artifact_contract(artifact)
    approved = float(score) >= threshold
    label = approval if approved else rejection
    labels = artifact['class_labels']
    return {'approval_probability': float(score), 'threshold': threshold,
            'predicted_label': label.item() if isinstance(label, np.generic) else label,
            'predicted_outcome': labels.get(label, labels.get(str(label))),
            'margin_percentage_points': (float(score) - threshold) * 100}


@lru_cache(maxsize=1)
def exploration_settings():
    # Original training income only; neither synthetic nor test distributions.
    dataset = ROOT / backend._ARTIFACT['metadata']['dataset']['name']
    d = pd.read_csv(dataset if dataset.exists() else ROOT / 'data/original_applications.csv')
    incomes = d.loc[d.split.eq('train') & d.row_origin.eq('original'), 'income'].dropna() * 10000
    return {'max_points': MAX_POINTS, 'training_income_usd_min': float(incomes.min()),
            'training_income_usd_max': float(incomes.max()), 'default_intervals': 100,
            'active_model': backend._ARTIFACT['metadata']['model_name'],
            'threshold': float(backend._ARTIFACT['threshold']),
            'income_modes': ['usd', 'inr_lakh'], 'ppp': HOUSEHOLD_PPP}


def income_search(applicant, income_mode, lower, upper, step, direction):
    canonical = backend._prepare_application(model_units(applicant, income_mode))
    raw_income = applicant.get('income')
    if raw_income is None or not np.isfinite(canonical.iloc[0]['income']):
        raise ValueError('Provide a known annual income before searching; a missing baseline cannot define a nearest income.')
    if direction not in ('higher', 'lower', 'either'):
        raise ValueError('Direction must be higher, lower or either.')
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in [lower, upper, step]):
        raise ValueError('Enter finite numeric lower bound, upper bound and step size.')
    if lower < 0 or upper < lower or step <= 0:
        raise ValueError('Income bounds must be nonnegative, upper must be at least lower, and step must be positive.')
    base, low, high, stride = map(lambda v: Decimal(str(v)), [raw_income, lower, upper, step])
    if not low <= base <= high:
        raise ValueError('The search range must include the original income. Adjust the bounds to include it.')
    first = int(((base - low) / stride).to_integral_value(rounding=ROUND_CEILING)) if direction == 'higher' else 0
    last = int((((base if direction == 'lower' else high) - low) / stride).to_integral_value(rounding=ROUND_FLOOR))
    count = max(0, last - first + 1)
    if count > MAX_POINTS:
        raise ValueError(f'Search exceeds {MAX_POINTS} tested points including the baseline. Increase the step size or narrow the range.')
    position = int(((base - low) / stride).to_integral_value(rounding=ROUND_FLOOR))
    baseline_on_grid = first <= position <= last and low + position * stride == base
    if count + (not baseline_on_grid) > MAX_POINTS:
        raise ValueError(f'Search exceeds {MAX_POINTS} tested points including the baseline. Increase the step size or narrow the range.')
    values = sorted({low + i * stride for i in range(first, last + 1)} | {base})
    incomes = [float(value) for value in values]
    if len(set(incomes)) != len(incomes):
        raise ValueError('Step size is too small for numeric precision at this income. Increase the step.')
    model_incomes = [model_units({'income': value}, income_mode)['income'] for value in incomes]
    if not np.isfinite(model_incomes).all():
        raise ValueError('Converted income is outside the supported range. Reduce the bounds.')
    frame = pd.concat([canonical] * len(values), ignore_index=True)
    frame['income'] = model_incomes
    column, _, _, _ = artifact_contract(backend._ARTIFACT)
    probabilities = backend._PIPELINE.predict_proba(frame)[:, column]
    if not np.isfinite(probabilities).all() or (probabilities < 0).any() or (probabilities > 1).any():
        raise ValueError('The active model returned invalid scores.')
    base_index = values.index(base)
    baseline_score = float(probabilities[base_index])
    baseline_decision = baseline_score >= float(backend._ARTIFACT['threshold'])
    points = []
    opposite = []
    for i, (income, score) in enumerate(zip(incomes, probabilities)):
        record = prediction_record(score, backend._ARTIFACT)
        point = {'id': str(i), 'income': income, 'model_income': float(model_incomes[i]),
                 **record, 'is_baseline': i == base_index,
                 'income_change': float(values[i] - base),
                 'score_change_percentage_points': (float(score) - baseline_score) * 100}
        points.append(point)
        if (float(score) >= record['threshold']) != baseline_decision:
            opposite.append(i)
    nearest = []
    if opposite:
        distance = min(abs(values[i] - base) for i in opposite)
        nearest = [points[i] for i in opposite if abs(values[i] - base) == distance]
    return {'model_name': backend._ARTIFACT['metadata']['model_name'], 'income_mode': income_mode,
            'lower': lower, 'upper': upper, 'step': step, 'direction': direction,
            'point_count': len(points), 'baseline': points[base_index], 'points': points,
            'nearest': nearest, 'target_outcome': 'Rejected' if baseline_decision else 'Approved',
            'tested_min': min(incomes), 'tested_max': max(incomes),
            'interpretation': 'Closest tested income, not a continuous optimum or a recommended salary. Only income changes; the other eight inputs are fixed. Untested incomes were not evaluated.'}


def compare_models(applicant, income_mode):
    canonical = backend._prepare_application(model_units(applicant, income_mode))
    rows = []
    for name in MODEL_NAMES:
        active = name == backend._ARTIFACT['metadata']['model_name']
        try:
            artifact = comparison_artifact(name)
            column, _, _, _ = artifact_contract(artifact)
            score = float(artifact['model'].predict_proba(canonical[artifact['feature_columns']])[0, column])
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise ValueError('Invalid model score')
            rows.append({'model_name': name, 'available': True, 'active': active,
                         **prediction_record(score, artifact),
                         'source': artifact['metadata'].get('source', 'Existing active artifact, preserved unchanged')})
        except Exception:
            rows.append({'model_name': name, 'active': active, 'available': False,
                         'status': 'Model artifact unavailable or incompatible. No substitute score or cutoff was used.'})
    available = [row for row in rows if row['available']]
    approved = sum(row['predicted_outcome'] == 'Approved' for row in available)
    return {'models': rows, 'available_count': len(available), 'requested_count': len(MODEL_NAMES),
            'approved_count': approved, 'rejected_count': len(available) - approved,
            'interpretation': 'Model agreement, not approval confidence or a lending decision. CatBoost remains the active CreditLens model.'}
