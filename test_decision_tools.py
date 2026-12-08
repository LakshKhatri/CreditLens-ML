"""Search edge cases with controlled scores; integration with all real pipelines."""
from copy import deepcopy
from unittest.mock import patch
import unittest

import numpy as np
from fastapi.testclient import TestClient
import api
import predict
import decision_tools as tools
import income_conversion

EXAMPLE = dict(reports=0, age=30.75, income=23150, dependents=1, months=17,
               majorcards=1, active=8, owner='no', selfemp='no')


class SearchTests(unittest.TestCase):
    def controlled(self, baseline, lower, upper, step, fn, direction='either'):
        a = {**EXAMPLE, 'income': baseline}
        threshold = predict._ARTIFACT['threshold']
        def scores(frame):
            p = np.array([fn(v * 10000, threshold) for v in frame.income])
            return np.column_stack([1-p, p])
        with patch.object(predict._PIPELINE, 'predict_proba', side_effect=scores) as mock:
            result = tools.income_search(a, 'usd', lower, upper, step, direction)
            self.assertEqual(mock.call_count, 1, 'Search must batch the entire grid')
            seen = mock.call_args.args[0]
            for feature in predict._EXPECTED_FEATURES:
                if feature != 'income':
                    self.assertTrue(seen[feature].eq(a[feature]).all())
            return result

    def test_nonmonotonic_crossings_tied_nearest_and_off_grid_original(self):
        # Off-grid original 15; four crossings. Both nearest flips must survive.
        result = self.controlled(15, 0, 30, 2, lambda income,t: t+.01 if int(round(income)) in [2, 14, 16, 26] else t-.01)
        self.assertEqual([p['income'] for p in result['nearest']], [14, 16])
        self.assertEqual(result['baseline']['income'], 15)
        self.assertTrue(result['baseline']['is_baseline'])
        self.assertEqual(result['point_count'], 17)
        self.assertEqual(result['baseline']['predicted_outcome'], 'Rejected')

    def test_both_directions_and_no_flip(self):
        fn = lambda income,t: t+.01 if int(round(income)) in [14, 16] else t-.01
        for direction, expected in [('higher',[16]),('lower',[14]),('either',[14,16])]:
            result = self.controlled(15,0,30,2,fn,direction)
            self.assertEqual([p['income'] for p in result['nearest']],expected)
            self.assertTrue(all(p['income'] >= 15 for p in result['points']) if direction=='higher' else
                            all(p['income'] <= 15 for p in result['points']) if direction=='lower' else True)
        result = self.controlled(15,0,30,2,lambda income,t:t+.01)
        self.assertFalse(result['nearest'])
        self.assertEqual(result['target_outcome'], 'Rejected')
        self.assertEqual(len(result['points']),17)

    def test_full_precision_threshold_and_single_point(self):
        result = self.controlled(2,1,3,1,lambda income,t: np.nextafter(t,0) if income <= 2 else t)
        self.assertEqual(result['baseline']['predicted_outcome'],'Rejected')
        self.assertEqual(result['nearest'][0]['predicted_outcome'],'Approved')
        self.assertEqual(result['nearest'][0]['approval_probability'],predict._ARTIFACT['threshold'])
        result = self.controlled(2,2,2,1,lambda income,t:t)
        self.assertEqual(result['point_count'],1)

    def test_invalid_ranges_missing_income_and_size_limit(self):
        for lower,upper,step in [(-1,100000,1),(30000,20000,1),(0,100000,0),(0,100000,-1),
                                 (0,100000,float('inf')),(0,100000,.00001),(0,1e308,1e-300),
                                 (0,20000,1000)]:
            with self.subTest(lower=lower,upper=upper,step=step), self.assertRaises(ValueError):
                tools.income_search(EXAMPLE,'usd',lower,upper,step,'either')
        with self.assertRaisesRegex(ValueError,'known annual income'):
            tools.income_search({**EXAMPLE,'income':None},'usd',0,100,1,'either')
        # 2001 grid points + off-grid original is rejected; inclusive grid alone is accepted.
        with self.assertRaisesRegex(ValueError,'2001'):
            tools.income_search({**EXAMPLE,'income':1000.5},'usd',0,2000,1,'either')

    def test_real_baseline_scenario_and_income_units_once(self):
        before = deepcopy(EXAMPLE)
        for mode, a, lower,upper,step in [('usd',EXAMPLE,2100,135000,1000),
                                       ('inr_lakh',{**EXAMPLE,'income':15},1,30,.5)]:
            result = tools.income_search(a,mode,lower,upper,step,'either')
            expected = predict.predict_application(income_conversion.model_units(a,mode))
            for key in expected:
                self.assertEqual(result['baseline'][key],expected[key])
            for point in [result['points'][0], result['points'][-1], *result['nearest']]:
                scenario = {**a,'income':point['income']}
                direct = predict.predict_application(income_conversion.model_units(scenario,mode))
                self.assertEqual(point['approval_probability'],direct['approval_probability'])
                self.assertEqual(point['predicted_outcome'],direct['predicted_outcome'])
        self.assertEqual(EXAMPLE,before)


class ComparisonTests(unittest.TestCase):
    def test_all_models_same_canonical_input_and_individual_thresholds(self):
        for mode,a in [('usd',EXAMPLE),('inr_lakh',{**EXAMPLE,'income':15})]:
            result = tools.compare_models(a,mode)
            self.assertEqual(result['available_count'],6)
            canonical = predict._prepare_application(income_conversion.model_units(a,mode))
            for row in result['models']:
                artifact = tools.comparison_artifact(row['model_name'])
                column,threshold,_,_ = tools.artifact_contract(artifact)
                score = artifact['model'].predict_proba(canonical)[:,column][0]
                self.assertAlmostEqual(row['approval_probability'],score,places=13)
                self.assertEqual(row['threshold'],threshold)
                self.assertEqual(row['predicted_outcome'],'Approved' if score >= threshold else 'Rejected')
            active = next(r for r in result['models'] if r['active'])
            prediction = predict.predict_application(income_conversion.model_units(a,mode))
            for key in prediction:
                self.assertEqual(active[key],prediction[key])
            self.assertEqual(result['approved_count'],sum(r['predicted_outcome']=='Approved' for r in result['models']))

    def test_class_mapping_reversed_and_unavailable_model(self):
        artifact = deepcopy(predict._ARTIFACT)
        artifact['class_labels']={0:'Approved',1:'Rejected'}
        self.assertEqual(tools.artifact_contract(artifact)[0],0)
        self.assertEqual(tools.prediction_record(.9,artifact)['predicted_label'],0)
        load = tools.comparison_artifact
        def missing(name):
            if name == 'XGBoost':
                raise FileNotFoundError('fixture')
            return load(name)
        with patch.object(tools,'comparison_artifact',side_effect=missing):
            result=tools.compare_models(EXAMPLE,'usd')
        self.assertEqual(result['available_count'],5)
        missing_row=next(r for r in result['models'] if r['model_name']=='XGBoost')
        self.assertFalse(missing_row['available'])
        self.assertNotIn('approval_probability',missing_row)
        self.assertNotIn('threshold',missing_row)

    def test_api_validation_defaults_and_score_agreement(self):
        client=TestClient(api.app)
        body=dict(applicant=EXAMPLE,income_mode='usd',lower=2100,upper=135000,step=1000,direction='either')
        result=client.post('/api/income-search',json=body)
        self.assertEqual(result.status_code,200,result.text)
        normal=client.post('/api/analyse',json={'applicant':EXAMPLE}).json()['prediction']
        self.assertEqual(result.json()['baseline']['approval_probability'],normal['approval_probability'])
        comp=client.post('/api/compare-models',json={'applicant':EXAMPLE}).json()
        active=next(r for r in comp['models'] if r['active'])
        self.assertEqual(active['approval_probability'],normal['approval_probability'])
        for changes in [{'step':0},{'lower':None},{'upper':''},{'direction':'up'},{'step':True},{'step':.00001}]:
            response=client.post('/api/income-search',json={**body,**changes})
            self.assertEqual(response.status_code,422)
        self.assertEqual(client.get('/api/model').json()['exploration']['max_points'],2001)


if __name__ == '__main__':
    unittest.main()
