"""Currency-tagged browser request -> API conversion -> existing fitted model."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import api
import income_conversion
import predict

ROOT = Path(__file__).resolve().parent


class IncomePathTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.example = self.client.get('/api/model').json()['example']
        self.fixture = {**income_conversion.HOUSEHOLD_PPP, 'value': 19.90, 'year': 2024}

    def test_browser_state_to_real_model_and_switching_with_test_factor(self):
        # These are the same reducer, parser, preview and payload helpers used by
        # the rendered React form. The browser itself is also checked live.
        javascript = '''
import {initialState, reducer} from './src/state.js';
import {parseDraft} from './src/fields.js';
import {incomePreview, analysisPayload} from './src/income.js';
const ppp = JSON.parse(process.argv[1]), example = JSON.parse(process.argv[2]);
let state = reducer(initialState(), {type:'LOAD', example});
state = reducer(state,{type:'INCOME_MODE',mode:'inr_lakh',ppp});
state = reducer(state,{type:'EDIT',key:'income',value:'15'});
const body = analysisPayload({applicant:parseDraft(state.draft),incomeMode:state.incomeMode});
const preview = incomePreview(state.draft.income,state.incomeMode,ppp);
state = reducer(state,{type:'INCOME_MODE',mode:'usd',ppp});
const switched = analysisPayload({applicant:parseDraft(state.draft),incomeMode:state.incomeMode});
console.log(JSON.stringify({body,preview,switched}));
'''
        completed = subprocess.run(['node', '--input-type=module', '-e', javascript,
                                    json.dumps(self.fixture), json.dumps(self.example)],
                                   cwd=ROOT / 'frontend', capture_output=True, text=True, encoding='utf-8', check=True)
        form = json.loads(completed.stdout)
        self.assertIn('₹15,00,000', form['preview'])
        self.assertIn('75,377 international dollars', form['preview'])
        self.assertIn('2024', form['preview'])
        self.assertEqual(form['body']['applicant']['income'], 15)
        self.assertEqual(form['body']['income_mode'], 'inr_lakh')
        self.assertAlmostEqual(form['switched']['applicant']['income'], 75376.88442211055)
        with patch.dict(income_conversion.HOUSEHOLD_PPP, self.fixture):
            with patch.object(api.backend, 'predict_application', wraps=predict.predict_application) as model:
                response = self.client.post('/api/analyse', json=form['body'])
                self.assertEqual(response.status_code, 200, response.text)
                self.assertTrue(model.call_args_list)
                for call in model.call_args_list:
                    self.assertAlmostEqual(call.args[0]['income'], 7.537688442211055)
            result = response.json()
            self.assertAlmostEqual(result['explanation']['raw_input']['income'], 7.537688442211055)
            switched = self.client.post('/api/analyse', json=form['switched'])
            self.assertEqual(switched.status_code, 200)
            self.assertEqual(switched.json()['prediction'], result['prediction'])
            self.assertEqual(result['prediction']['threshold'], predict._ARTIFACT['threshold'])

    def test_what_if_independent_income_modes_and_nulls(self):
        with patch.dict(income_conversion.HOUSEHOLD_PPP, self.fixture):
            for mode, value, expected in [('usd', 23150, 2.315), ('inr_lakh', 15, 7.537688442211055)]:
                applicant = {**self.example, 'income': value}
                body = dict(applicant=applicant, income_mode=mode,
                            changes={'income': 15}, changes_income_mode='inr_lakh')
                response = self.client.post('/api/what-if', json=body)
                self.assertEqual(response.status_code, 200, response.text)
                result = response.json()
                self.assertEqual(result['original'], predict.predict_application({**self.example, 'income': expected}))
                self.assertEqual(result['updated'], predict.predict_application({**self.example, 'income': 7.537688442211055}))
                self.assertAlmostEqual(result['changes']['income']['original'], expected)
                self.assertAlmostEqual(result['changes']['income']['updated'], 7.537688442211055)
                self.assertEqual(result['threshold'], predict._ARTIFACT['threshold'])
                # An absent scenario income is never reinterpreted in its mode.
                empty = self.client.post('/api/what-if', json={**body, 'changes': {}}).json()
                self.assertEqual(empty['original'], empty['updated'])
            missing = self.client.post('/api/analyse', json={'applicant': {**self.example, 'income': None}, 'income_mode': 'inr_lakh'})
            self.assertEqual(missing.status_code, 200)
            self.assertIsNone(missing.json()['explanation']['raw_input']['income'])

    def test_invalid_units_and_raw_types_do_not_reach_conversion_as_numbers(self):
        for mode in ['INR', 'model_units', '', None, 1]:
            self.assertEqual(self.client.post('/api/analyse', json={'applicant': self.example, 'income_mode': mode}).status_code, 422)
        for value in ['15', True]:
            response = self.client.post('/api/analyse', json={'applicant': {**self.example, 'income': value}, 'income_mode': 'inr_lakh'})
            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.post('/api/analyse', json={'applicant': self.example, 'income_mode':'inr_lakh','ppp_factor':19.90}).status_code, 422)

    def test_saved_factor_metadata_is_published_together(self):
        config = self.client.get('/api/model').json()['income_ppp']
        self.assertEqual(config, income_conversion.HOUSEHOLD_PPP)
        self.assertEqual(config['indicator'], 'PA.NUS.PRVT.PP')
        self.assertEqual(config['country_code'], 'IND')
        self.assertGreater(config['value'], 0)
        self.assertIsInstance(config['year'], int)
        self.assertIn('worldbank.org', config['source_url'])


if __name__ == '__main__':
    if '--serve-fixture' in sys.argv:
        # Real browser integration fixture on a separate port. It changes the
        # rate only in this process; the persisted production factor stays intact.
        import os
        import uvicorn
        print(f'Fixture server PID: {os.getpid()}', flush=True)
        with patch.dict(income_conversion.HOUSEHOLD_PPP, {'value': 19.90, 'year': 2024,
                                                        'source': 'TEST FIXTURE: factor 19.90'}):
            uvicorn.run(api.app, host='127.0.0.1', port=8001, access_log=False)
    else:
        unittest.main()
