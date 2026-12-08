import test from 'node:test';
import assert from 'node:assert/strict';
import { incomeEquivalent, incomePreview, switchIncome, analysisPayload, scenarioPayload } from '../src/income.js';
import { initialState, reducer } from '../src/state.js';
import { parseDraft, draftFrom, displayValue } from '../src/fields.js';

const ppp = { value: 19.90, year: 2024, source_url: 'https://data.worldbank.org/indicator/PA.NUS.PRVT.PP?locations=IN' };
const applicant = { age: 30.75, income: 23150, selfemp: 'no', reports: 2, active: 8, majorcards: 1, owner: 'no', months: 17, dependents: 1 };

test('15 lakh means 1,500,000 INR and previews about 75,400 international dollars with year', () => {
  assert.ok(Math.abs(incomeEquivalent('15', 'inr_lakh', ppp) - 75376.88442211055) < 1e-8);
  assert.match(incomePreview('15', 'inr_lakh', ppp), /₹15,00,000/);
  assert.match(incomePreview('15', 'inr_lakh', ppp), /75,377 international dollars.*2024/);
  assert.equal(incomeEquivalent('15', 'usd', ppp), 15);
  assert.equal(incomeEquivalent('', 'inr_lakh', ppp), null);
  assert.throws(() => incomeEquivalent('15', 'inr_lakh', {value: 0}), /unavailable/);
});

test('INR form sends raw lakh plus mode, never scaled model units', () => {
  let state = reducer(initialState(), {type:'LOAD', example: applicant});
  state = reducer(state, {type:'INCOME_MODE', mode:'inr_lakh', ppp});
  state = reducer(state, {type:'EDIT', key:'income', value:'15'});
  const body = analysisPayload({applicant: parseDraft(state.draft), incomeMode: state.incomeMode});
  assert.equal(body.applicant.income, 15);
  assert.equal(body.income_mode, 'inr_lakh');
});

test('switching modes converts the amount and preserves purchasing power, baseline and original response', () => {
  let state = reducer(initialState(), {type:'LOAD', example: applicant});
  state = reducer(state, {type:'INCOME_MODE', mode:'inr_lakh', ppp});
  state = reducer(state, {type:'EDIT', key:'income', value:'15'});
  const submitted = parseDraft(state.draft);
  state = reducer(state, {type:'ANALYSE_START', id:1, applicant:submitted});
  state = reducer(state, {type:'ANALYSE_SUCCESS', id:1, data:{}});
  const baseline = state.baseline;
  state = reducer(state, {type:'INCOME_MODE', mode:'usd', ppp});
  assert.ok(Math.abs(Number(state.draft.income) - 75376.88442211055) < 1e-8);
  assert.notEqual(Number(state.draft.income), 15);
  assert.equal(state.baseline, baseline);
  assert.equal(state.baselineIncomeMode, 'inr_lakh');
  state = reducer(state, {type:'INCOME_MODE', mode:'inr_lakh', ppp});
  assert.ok(Math.abs(Number(state.draft.income) - 15) < 1e-12);
  assert.equal(switchIncome('', 'inr_lakh', 'usd', ppp), '');
  assert.match(displayValue('income', 15, false, 'inr_lakh'), /₹15 lakh/);
});

test('What-if keeps independent baseline/scenario units and source defaults after switching', () => {
  let state = reducer(initialState(), {type:'LOAD', example: applicant});
  state = reducer(state, {type:'ANALYSE_START', id:1, applicant});
  state = reducer(state, {type:'ANALYSE_SUCCESS', id:1, data:{}});
  state = reducer(state, {type:'SELECT', key:'income', ppp});
  state = reducer(state, {type:'SCENARIO_INCOME_MODE', mode:'inr_lakh', ppp});
  assert.ok(Math.abs(Number(state.scenarioDraft.income) - 23150 * 19.90 / 100000) < 1e-12);
  state = reducer(state, {type:'SCENARIO_EDIT', key:'income', value:'15'});
  const body = scenarioPayload(state, parseDraft(state.scenarioDraft, state.selected));
  assert.equal(body.applicant.income, 23150);
  assert.equal(body.income_mode, 'usd');
  assert.equal(body.changes_income_mode, 'inr_lakh');
  assert.equal(body.changes.income, 15);
  state = reducer(state, {type:'SELECT', key:'age', ppp});
  assert.equal(state.scenarioDraft.income, '15');
  assert.equal(state.baseline.income, 23150);
});

test('Load example and reset explicitly restore USD; pending baseline captures submitted mode', () => {
  let state = reducer(initialState(), {type:'INCOME_MODE', mode:'inr_lakh', ppp});
  state = reducer(state, {type:'ANALYSE_START', id:1, applicant:{...applicant,income:15}});
  state = reducer(state, {type:'INCOME_MODE', mode:'usd', ppp});
  state = reducer(state, {type:'ANALYSE_SUCCESS', id:1, data:{}});
  assert.equal(state.baselineIncomeMode, 'inr_lakh');
  assert.equal(state.scenarioIncomeMode, 'inr_lakh');
  state = reducer(state, {type:'LOAD', example:applicant});
  assert.equal(state.incomeMode, 'usd');
  assert.deepEqual(state.draft, draftFrom(applicant));
  assert.equal(reducer(state, {type:'RESET'}).incomeMode, 'usd');
});
