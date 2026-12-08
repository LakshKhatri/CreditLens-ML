"""Reproducible grouped training. Run using .venv/Scripts/python.exe train.py."""
from pathlib import Path
from datetime import datetime, timezone
from importlib.metadata import version
import argparse
import hashlib
import json
import shutil
import sys
import math

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import accuracy_score, balanced_accuracy_score, roc_auc_score, confusion_matrix, roc_curve
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from xgboost import XGBClassifier
from catboost import CatBoostClassifier

ROOT = Path(__file__).resolve().parent
SEED = 42
NUMERIC = ['reports', 'age', 'income', 'dependents', 'months', 'majorcards', 'active']
FEATURES = NUMERIC + ['owner', 'selfemp']


def json_safe(value):
    """Keep non-finite estimator parameter defaults explicit in valid JSON."""
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def metrics(y, p, threshold):
    labels = p >= threshold
    return dict(accuracy=float(accuracy_score(y, labels)),
                balanced_accuracy=float(balanced_accuracy_score(y, labels)),
                roc_auc=float(roc_auc_score(y, p)))


def choose_threshold(y, p):
    fpr, tpr, thresholds = roc_curve(y, p, drop_intermediate=False)
    valid = np.flatnonzero(np.isfinite(thresholds) & (thresholds <= 1))
    # Equal weight for both outcomes; ties prefer the cutoff nearest 0.5.
    best = max(valid, key=lambda i: ((tpr[i] + 1 - fpr[i]) / 2,
                                    -abs(thresholds[i] - .5), -thresholds[i]))
    return float(thresholds[best])


def load_dataset(dataset, source_map=None, originals_only=True):
    """Require real lineage; never infer synthetic parents from feature similarity."""
    dataset = Path(dataset)
    d = pd.read_csv(dataset, dtype={'source_application_id': str})
    assert set(d.card) == {'yes', 'no'}
    assert set(d.split) == {'train', 'test'}
    assert set(d.row_origin) <= {'original', 'synthetic'} and 'original' in set(d.row_origin)
    assert d.source_application_id.notna().all()
    originals = d[d.row_origin.eq('original')]
    assert not originals.source_application_id.duplicated().any()
    counts = d.groupby(['split', 'row_origin', 'card']).size().rename('rows').reset_index()
    print('Actual row count:', len(d), flush=True)
    print('Approved (yes):', int(d.card.eq('yes').sum()), 'Rejected (no):', int(d.card.eq('no').sum()))
    print(counts.to_string(index=False), flush=True)
    raw_train = set(d.loc[d.split.eq('train'), 'source_application_id'])
    raw_test = set(d.loc[d.split.eq('test'), 'source_application_id'])
    assert not raw_train & raw_test, 'Test source leakage'
    d['row_id'] = d.source_application_id
    if originals_only:
        print(f'Using original rows only: {len(originals):,} applications; synthetic rows excluded:',
              int(d.row_origin.eq('synthetic').sum()), flush=True)
        return d.loc[d.row_origin.eq('original')].copy(), counts
    mapping_path = Path(source_map) if source_map else ROOT / 'synthetic_source_mapping.csv'
    if mapping_path.exists():
        mapping = pd.read_csv(mapping_path, dtype=str)
        required = {'source_application_id', 'parent_source_application_id'}
        if not required <= set(mapping.columns) or mapping.source_application_id.duplicated().any():
            raise ValueError('Mapping requires unique source_application_id and parent_source_application_id columns.')
        parents = mapping.set_index('source_application_id').parent_source_application_id
        synthetic = d.row_origin.eq('synthetic')
        assigned = d.loc[synthetic, 'source_application_id'].map(parents)
        if assigned.isna().any() or not set(assigned) <= set(originals.source_application_id):
            raise ValueError('Every synthetic row must map to an existing original application.')
        d.loc[synthetic, 'source_application_id'] = assigned
    unresolved = set(d.source_application_id) - set(originals.source_application_id)
    if unresolved:
        raise ValueError(
            f'Cannot run fair grouped evaluation: {len(unresolved)} synthetic source IDs have no original parent. '
            'Provide synthetic_source_mapping.csv with source_application_id,parent_source_application_id '
            'or use --source-map PATH. No models have been fitted or replaced.')
    assert d.groupby('source_application_id').card.nunique().max() == 1
    return d, counts


def train(dataset=None, source_map=None, originals_only=True):
    if dataset is None:
        historical = ROOT / 'AER_CreditCard_15000.csv'
        dataset = historical if historical.exists() else ROOT / 'data/original_applications.csv'
    dataset = Path(dataset)
    raw = pd.read_csv(dataset)
    d, counts = load_dataset(dataset, source_map, originals_only)
    originals = d[d.row_origin.eq('original')]
    train_rows = d[d.split.eq('train')].copy().reset_index(drop=True)
    test_rows = d[d.split.eq('test')]
    assert not set(train_rows.source_application_id) & set(test_rows.source_application_id), 'Test source leakage'
    X = train_rows[FEATURES].copy()
    X.loc[X.age < 1, 'age'] = np.nan
    y = train_rows.card.map({'no': 0, 'yes': 1}).to_numpy()
    original_mask = train_rows.row_origin.eq('original').to_numpy()
    original_positions = np.flatnonzero(original_mask)
    fold_ids = np.full(len(train_rows), -1)
    # Stratify the original applications, then assign ALL variants to that fold.
    for fold, (_, val) in enumerate(StratifiedKFold(5, shuffle=True, random_state=SEED).split(
            original_positions, y[original_positions])):
        sources = train_rows.iloc[original_positions[val]].source_application_id
        fold_ids[train_rows.source_application_id.isin(sources)] = fold
    assert (fold_ids >= 0).all()
    folds = []
    for fold in range(5):
        fit = np.flatnonzero(fold_ids != fold)
        validation = np.flatnonzero((fold_ids == fold) & original_mask)
        assert not set(train_rows.iloc[fit].source_application_id) & set(train_rows.iloc[validation].source_application_id)
        folds.append((fit, validation))
    pre = ColumnTransformer([
        ('numeric', Pipeline([('imputer', SimpleImputer(strategy='median')), ('scaler', StandardScaler())]), NUMERIC),
        ('categorical', Pipeline([('encoder', OneHotEncoder(drop='if_binary', handle_unknown='error', sparse_output=False))]), ['owner', 'selfemp'])])
    candidates = {
        'Logistic Regression': [LogisticRegression(max_iter=2000, random_state=SEED)],
        'Decision Tree': [DecisionTreeClassifier(max_depth=5, min_samples_leaf=30, random_state=SEED)],
        'Random Forest': [RandomForestClassifier(n_estimators=250, max_depth=8, min_samples_leaf=10, n_jobs=4, random_state=SEED)],
        'Extra Trees': [ExtraTreesClassifier(n_estimators=250, max_depth=8, min_samples_leaf=10, n_jobs=4, random_state=SEED)],
        'XGBoost': [XGBClassifier(n_estimators=n, max_depth=depth, learning_rate=lr, min_child_weight=10,
                                subsample=.85, colsample_bytree=.9, reg_lambda=5, tree_method='hist',
                                n_jobs=4, random_state=SEED, eval_metric='logloss')
                    for n, depth, lr in [(150, 2, .05), (200, 3, .05), (200, 4, .03)]],
        'CatBoost': [CatBoostClassifier(iterations=n, depth=depth, learning_rate=.05, l2_leaf_reg=5,
                                       random_seed=SEED, thread_count=4, verbose=False, allow_writing_files=False)
                    for n, depth in [(150, 3), (200, 4), (200, 5)]]}
    out = ROOT / 'models'
    out.mkdir(exist_ok=True)
    comparisons, search, pipelines, probabilities = [], [], {}, {}
    for name, estimators in candidates.items():
        best = None
        for candidate, estimator in enumerate(estimators):
            pipeline = Pipeline([('preprocessor', clone(pre)), ('classifier', estimator)])
            oof = np.full(len(X), np.nan)
            for fit, validation in folds:
                fitted = clone(pipeline).fit(X.iloc[fit], y[fit])
                oof[validation] = fitted.predict_proba(X.iloc[validation])[:, list(fitted.classes_).index(1)]
            p = oof[original_mask]
            assert np.isfinite(p).all()
            threshold = choose_threshold(y[original_mask], p)
            result = dict(model=name, candidate=candidate, threshold=threshold,
                          **metrics(y[original_mask], p, threshold))
            search.append({**result, 'parameters': estimator.get_params()})
            print(result, flush=True)
            if best is None or (result['balanced_accuracy'], result['roc_auc']) > (best['balanced_accuracy'], best['roc_auc']):
                best = result
                pipelines[name] = pipeline
                probabilities[name] = p
        comparisons.append(best)
    comparison = pd.DataFrame(comparisons)
    winner = max(comparisons, key=lambda r: (r['balanced_accuracy'], r['roc_auc']))
    name, threshold = winner['model'], winner['threshold']
    print('\nValidation comparison (original applications only):\n', comparison.to_string(index=False), flush=True)
    print('Selected by validation balanced accuracy:', name, flush=True)
    final = pipelines[name].fit(X, y)
    # Only now access original test features/labels for the single final evaluation.
    test = test_rows[test_rows.row_origin.eq('original')]
    Xt = test[FEATURES].copy()
    Xt.loc[Xt.age < 1, 'age'] = np.nan
    yt = test.card.map({'no': 0, 'yes': 1}).to_numpy()
    pt = final.predict_proba(Xt)[:, list(final.classes_).index(1)]
    evaluation = metrics(yt, pt, threshold)
    matrix = confusion_matrix(yt, pt >= threshold, labels=[0, 1]).tolist()
    print('Final original-test evaluation:', evaluation)
    print('Rows = actual [Rejected, Approved]; columns = predicted [Rejected, Approved]:', matrix, flush=True)
    versions = {pkg: version(pkg) for pkg in ['numpy', 'pandas', 'scipy', 'scikit-learn', 'joblib', 'xgboost', 'catboost', 'nbclient', 'nbformat', 'ipykernel']}
    metadata = dict(model_name=name, threshold=threshold, feature_columns=FEATURES,
                    class_labels={0: 'Rejected', 1: 'Approved'}, evaluation=evaluation,
                    confusion_matrix=matrix, confusion_matrix_order=['Rejected', 'Approved'],
                    dataset=dict(name=dataset.name, sha256=hashlib.sha256(dataset.read_bytes()).hexdigest(),
                                 rows=len(raw), training_rows=len(train_rows), test_rows=len(test_rows),
                                 original_rows=int(raw.row_origin.eq('original').sum()),
                                 synthetic_rows=int(raw.row_origin.eq('synthetic').sum()),
                                 used_rows=len(d), excluded_synthetic_rows=int(raw.row_origin.eq('synthetic').sum()) if originals_only else 0,
                                 training_synthetic_rows=int(train_rows.row_origin.eq('synthetic').sum()),
                                 mode='originals_only' if originals_only else 'mapped_synthetic',
                                 original_test_rows=len(test), breakdown=counts.to_dict('records')),
                    seed=SEED, folds=5, fold_strategy='Stratified original applications; variants inherit source fold',
                    threshold_objective='Pooled original-only OOF balanced accuracy; ties nearest 0.5, then lower cutoff',
                    model_selection='Validation balanced accuracy; ties ROC-AUC, then declared model order',
                    validation_comparison=comparisons, search=search, versions=versions, python=sys.version,
                    settings=final.named_steps['classifier'].get_params(),
                    explanation_reference={f: float(train_rows[f].mask(train_rows[f].lt(1)).median()) if f == 'age'
                                           else float(train_rows[f].median()) if f in NUMERIC else 'no' for f in FEATURES})
    # Back up both current artifacts before either is replaced.
    backup = out / 'backups' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup.mkdir(parents=True)
    for filename in ['credit_card_approval.joblib', 'credit_card_approval.metadata.json']:
        if (out / filename).exists():
            shutil.copy2(out / filename, backup / filename)
    joblib.dump(dict(model=final, threshold=threshold, feature_columns=FEATURES,
                     class_labels={0: 'Rejected', 1: 'Approved'}, metadata=metadata), out / 'credit_card_approval.joblib')
    (out / 'credit_card_approval.metadata.json').write_text(json.dumps(json_safe(metadata), indent=2, allow_nan=False), encoding='utf-8')
    comparison.to_csv(out / 'validation_comparison.csv', index=False)
    assignment = train_rows[['row_id', 'source_application_id', 'row_origin']].copy()
    assignment['fold'] = fold_ids
    assignment.to_csv(out / 'training_folds.csv', index=False)
    oof_frame = train_rows.loc[original_mask, ['source_application_id', 'card']].copy()
    oof_frame['fold'] = fold_ids[original_mask]
    for model, p in probabilities.items():
        oof_frame[model] = p
    oof_frame.to_csv(out / 'validation_predictions.csv', index=False)
    pd.DataFrame({'source_application_id': test.source_application_id, 'actual': yt,
                  'approval_probability': pt, 'predicted': (pt >= threshold).astype(int)}).to_csv(out / 'final_test_predictions.csv', index=False)
    restored = joblib.load(out / 'credit_card_approval.joblib')
    np.testing.assert_array_equal(final.predict_proba(X.head()), restored['model'].predict_proba(X.head()))
    print('Artifact reload probabilities identical. Backup:', backup)
    return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path, default=(ROOT / 'AER_CreditCard_15000.csv' if (ROOT / 'AER_CreditCard_15000.csv').exists() else ROOT / 'data/original_applications.csv'))
    parser.add_argument('--source-map', type=Path, help='CSV mapping synthetic IDs to their original parent IDs')
    parser.add_argument('--include-synthetic', action='store_true', help='Requires verified parent mapping; default excludes synthetic rows')
    args = parser.parse_args()
    train(args.dataset, args.source_map, originals_only=not args.include_synthetic)
