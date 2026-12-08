"""Audit saved evaluation evidence without fitting or re-evaluating the test set."""
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, balanced_accuracy_score, roc_auc_score
import predict

ROOT = Path(__file__).resolve().parent


class DatasetLineageTests(unittest.TestCase):
    def test_missing_lineage_blocks_training_before_fit(self):
        from train import load_dataset
        d = pd.read_csv((ROOT / 'AER_CreditCard_15000.csv' if (ROOT / 'AER_CreditCard_15000.csv').exists() else ROOT / 'data/original_applications.csv'), dtype=str)
        missing = set(d.source_application_id) - set(d.loc[d.row_origin.eq('original'), 'source_application_id'])
        if missing and not (ROOT / 'synthetic_source_mapping.csv').exists():
            with self.assertRaisesRegex(ValueError, 'synthetic source IDs have no original parent'):
                load_dataset((ROOT / 'AER_CreditCard_15000.csv' if (ROOT / 'AER_CreditCard_15000.csv').exists() else ROOT / 'data/original_applications.csv'), originals_only=False)


@unittest.skipUnless(predict._ARTIFACT['metadata']['dataset']['rows'] == 15000,
                     'New evaluation awaits real synthetic parent mapping; previous model retained')
class TrainingAuditTests(unittest.TestCase):
    def test_split_and_fold_source_isolation(self):
        d = pd.read_csv((ROOT / 'AER_CreditCard_15000.csv' if (ROOT / 'AER_CreditCard_15000.csv').exists() else ROOT / 'data/original_applications.csv'), dtype={'source_application_id': str})
        self.assertFalse(set(d.loc[d.split.eq('train'), 'source_application_id']) &
                         set(d.loc[d.split.eq('test'), 'source_application_id']))
        folds = pd.read_csv(ROOT / 'models/training_folds.csv', dtype={'source_application_id': str})
        used = d.split.eq('train') & d.row_origin.eq('original')
        self.assertEqual(len(folds), int(used.sum()))
        self.assertTrue(folds.row_origin.eq('original').all())
        self.assertEqual(set(folds.fold), set(range(5)))
        self.assertTrue(folds.groupby('source_application_id').fold.nunique().eq(1).all())
        original = folds[folds.row_origin.eq('original')]
        self.assertEqual(len(original), 1055)
        self.assertFalse(original.source_application_id.duplicated().any())

    def test_original_validation_metrics_and_threshold_optimality(self):
        oof = pd.read_csv(ROOT / 'models/validation_predictions.csv')
        self.assertEqual(len(oof), 1055)
        y = oof.card.map({'no': 0, 'yes': 1}).to_numpy()
        comparison = predict._ARTIFACT['metadata']['validation_comparison']
        self.assertEqual(len(comparison), 6)
        for result in comparison:
            p = oof[result['model']].to_numpy()
            pred = p >= result['threshold'] - 1e-14  # CSV float round-trip tolerance
            self.assertAlmostEqual(accuracy_score(y, pred), result['accuracy'])
            self.assertAlmostEqual(balanced_accuracy_score(y, pred), result['balanced_accuracy'])
            self.assertAlmostEqual(roc_auc_score(y, p), result['roc_auc'])
            best = max(balanced_accuracy_score(y, p >= t) for t in np.unique(p))
            self.assertAlmostEqual(best, result['balanced_accuracy'])
        selected = max(comparison, key=lambda r: (r['balanced_accuracy'], r['roc_auc']))
        self.assertEqual(selected['model'], predict._ARTIFACT['metadata']['model_name'])
        self.assertEqual(selected['threshold'], predict._ARTIFACT['threshold'])

    def test_feature_contract_and_explanation_additivity(self):
        self.assertEqual(predict._EXPECTED_FEATURES,
                         ['reports', 'age', 'income', 'dependents', 'months', 'majorcards', 'active', 'owner', 'selfemp'])
        a = dict(reports=2, age=30.75, income=2.315, dependents=1, months=17,
                 majorcards=1, active=8, owner='no', selfemp='no')
        for applicant in [a, {**a, 'age': .5, 'income': None}]:
            explanation = predict.explain_application(applicant)
            self.assertEqual(len(explanation['contributions']), 9)
            self.assertAlmostEqual(explanation['intercept'] + sum(r['contribution'] for r in explanation['contributions']),
                                   explanation['prediction']['approval_probability'] * 100, places=7)

    def test_saved_threshold_boundary(self):
        a = dict(reports=2, age=30.75, income=2.315, dependents=1, months=17,
                 majorcards=1, active=8, owner='no', selfemp='no')
        t = predict._ARTIFACT['threshold']
        for p, label in [(t, 1), (np.nextafter(t, 0), 0)]:
            with patch.object(predict._PIPELINE, 'predict_proba', return_value=np.array([[1-p, p]])):
                self.assertEqual(predict.predict_application(a)['predicted_label'], label)


if __name__ == '__main__':
    unittest.main()
