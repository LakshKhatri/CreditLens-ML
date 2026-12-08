"""Rebuild the five unsaved pipelines, validating only original training OOF data.

Never modifies the active artifact or performs held-out evaluation.
"""
from pathlib import Path
import hashlib
import json
from importlib.metadata import version

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.pipeline import Pipeline
from sklearn.model_selection import StratifiedKFold
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from xgboost import XGBClassifier
from train import choose_threshold, metrics, json_safe

ROOT = Path(__file__).resolve().parent
TYPES = {'Logistic Regression': LogisticRegression, 'Decision Tree': DecisionTreeClassifier,
         'Random Forest': RandomForestClassifier, 'Extra Trees': ExtraTreesClassifier, 'XGBoost': XGBClassifier}


def build():
    active_path = ROOT / 'models/credit_card_approval.joblib'
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in
              [active_path, ROOT / 'models/credit_card_approval.metadata.json']}
    active = joblib.load(active_path)
    meta = active['metadata']
    dataset = ROOT / meta['dataset']['name']
    if dataset.exists():
        assert hashlib.sha256(dataset.read_bytes()).hexdigest() == meta['dataset']['sha256']
    else:
        dataset = ROOT / 'data/original_applications.csv'
        expected = (ROOT / 'data/original_applications.sha256').read_text().split()[0]
        assert hashlib.sha256(dataset.read_bytes()).hexdigest() == expected
    raw = pd.read_csv(dataset, dtype={'source_application_id': str})
    data = raw[raw.split.eq('train') & raw.row_origin.eq('original')].reset_index(drop=True)
    assert len(data) == meta['dataset']['training_rows'] == 1055
    assert not data.source_application_id.duplicated().any()
    assert not set(data.source_application_id) & set(raw.loc[raw.split.eq('test'), 'source_application_id'])
    X = data[active['feature_columns']].copy()
    X.loc[X.age < 1, 'age'] = np.nan
    y = data.card.map({'no': 0, 'yes': 1}).to_numpy()
    saved_folds = pd.read_csv(ROOT / 'models/training_folds.csv', dtype={'source_application_id': str})
    fold_map = saved_folds.set_index('source_application_id')['fold']
    fold_ids = data.source_application_id.map(fold_map).to_numpy()
    recreated = np.full(len(data), -1)
    for fold, (_, validation) in enumerate(StratifiedKFold(meta['folds'], shuffle=True, random_state=meta['seed']).split(X, y)):
        recreated[validation] = fold
    np.testing.assert_array_equal(fold_ids, recreated)
    saved_oof = pd.read_csv(ROOT / 'models/validation_predictions.csv', dtype={'source_application_id': str}, float_precision='round_trip').set_index('source_application_id')
    out = ROOT / 'models/comparison'
    out.mkdir(exist_ok=True)
    manifest = {'active_artifact_sha256': before[active_path], 'training_rows': len(data),
                'synthetic_rows_used': 0, 'test_rows_used': 0, 'models': []}
    for result in meta['validation_comparison']:
        name = result['model']
        if name == meta['model_name']:
            manifest['models'].append({'name': name, 'active': True, 'path': '../credit_card_approval.joblib',
                                       'source': 'Existing active artifact, preserved unchanged', 'threshold': active['threshold']})
            continue
        candidate = next(c for c in meta['search'] if c['model'] == name and c['candidate'] == result['candidate'])
        estimator = TYPES[name](**candidate['parameters'])
        pipeline = Pipeline([('preprocessor', clone(active['model'].named_steps['preprocessor'])), ('classifier', estimator)])
        oof = np.full(len(X), np.nan)
        for fold in range(meta['folds']):
            fit, validation = np.flatnonzero(fold_ids != fold), np.flatnonzero(fold_ids == fold)
            fitted = clone(pipeline).fit(X.iloc[fit], y[fit])
            oof[validation] = fitted.predict_proba(X.iloc[validation])[:, list(fitted.classes_).index(1)]
        threshold = choose_threshold(y, oof)
        original = saved_oof.loc[data.source_application_id, name].to_numpy()
        exact_threshold = threshold == result['threshold']
        source = ('Rebuilt from recorded settings; validation threshold reproduced exactly' if exact_threshold
                  else 'Rebuilt and newly validated; threshold differs from recorded value')
        provenance = dict(source=source, model_name=name, candidate=result['candidate'],
                          recorded_threshold=result['threshold'], threshold=threshold,
                          threshold_exact_match=exact_threshold, oof_exact_match=bool(np.array_equal(oof, original)),
                          max_oof_absolute_difference=float(np.max(np.abs(oof - original))),
                          validation=metrics(y, oof, threshold), recorded_validation=result,
                          training_rows=len(data), synthetic_rows_used=0, test_rows_used=0,
                          dataset_sha256=meta['dataset']['sha256'], seed=meta['seed'], folds=meta['folds'],
                          settings=estimator.get_params(), feature_columns=active['feature_columns'],
                          class_labels=active['class_labels'], approval_class=1,
                          versions={p: version(p) for p in meta['versions']})
        pipeline.fit(X, y)
        artifact = dict(model=pipeline, threshold=threshold, feature_columns=active['feature_columns'],
                        class_labels=active['class_labels'], metadata=provenance)
        slug = name.lower().replace(' ', '_')
        joblib.dump(artifact, out / f'{slug}.joblib')
        (out / f'{slug}.metadata.json').write_text(json.dumps(json_safe(provenance), indent=2, allow_nan=False), encoding='utf-8')
        # Parallel tree accumulation can vary by a few floating-point ulps.
        np.testing.assert_allclose(pipeline.predict_proba(X.head()), joblib.load(out / f'{slug}.joblib')['model'].predict_proba(X.head()), rtol=0, atol=1e-14)
        manifest['models'].append({'name': name, 'active': False, 'path': f'{slug}.joblib',
                                   'source': source, 'threshold': threshold,
                                   'threshold_exact_match': exact_threshold,
                                   'max_oof_absolute_difference': provenance['max_oof_absolute_difference']})
        print(name, source, 'threshold:', repr(threshold), 'max OOF difference:', provenance['max_oof_absolute_difference'], flush=True)
    for path, digest in before.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, 'Active artifact changed'
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Active artifact and metadata unchanged. No test evaluation performed.')


if __name__ == '__main__':
    build()
