import test from 'node:test';
import assert from 'node:assert/strict';
import { initialState, reducer } from '../src/state.js';
import { parseDraft, draftFrom } from '../src/fields.js';

// Use applicant values, never fabricated model outputs. Reducer treats responses as opaque.
const applicant = { age: 30.75, income: 23150, selfemp: 'no', reports: 2, active: 8,
  majorcards: 1, owner: 'no', months: 17, dependents: 1 };
function submitted() {
  let state = reducer(initialState(), { type: 'LOAD', example: applicant });
  state = reducer(state, { type: 'ANALYSE_START', id: 1, applicant });
  return reducer(state, { type: 'ANALYSE_SUCCESS', id: 1, data: Object.freeze({}) });
}

test('USD remains unconverted in browser requests; blank numerical values remain null', () => {
  assert.deepEqual(parseDraft(draftFrom(applicant)), applicant);
  assert.deepEqual(parseDraft({ income: '30000', age: '' }, ['income', 'age']), { income: 30000, age: null });
  assert.throws(() => parseDraft({ income: 'Infinity' }, ['income']), /finite number/);
  assert.throws(() => parseDraft({ owner: '' }, ['owner']), /Choose Yes or No/);
});

test('draft edits and Load example do not overwrite submitted results or baseline', () => {
  const before = submitted();
  const edited = reducer(before, { type: 'EDIT', key: 'income', value: '30000' });
  assert.equal(edited.baseline.income, 23150);
  assert.equal(edited.analysis, before.analysis);
  assert.equal(reducer(edited, { type: 'LOAD', example: applicant }).analysis, before.analysis);
});

test('scenario selection defaults to baseline and successful scenarios preserve it', () => {
  let state = submitted();
  const baseline = state.baseline;
  state = reducer(state, { type: 'SELECT', key: 'income' });
  assert.equal(state.scenarioDraft.income, '23150');
  state = reducer(state, { type: 'SCENARIO_EDIT', key: 'income', value: '30000' });
  state = reducer(state, { type: 'SCENARIO_START', id: 2, changes: { income: 30000 } });
  state = reducer(state, { type: 'SCENARIO_SUCCESS', id: 2, data: Object.freeze({}) });
  assert.equal(state.baseline, baseline);
  assert.deepEqual(state.comparison.submittedChanges, { income: 30000 });
});

test('new successful baseline clears scenario results, selection and values', () => {
  let state = submitted();
  state = reducer(state, { type: 'SELECT', key: 'income' });
  state = reducer(state, { type: 'SCENARIO_START', id: 2, changes: { income: 30000 } });
  state = reducer(state, { type: 'SCENARIO_SUCCESS', id: 2, data: {} });
  state = reducer(state, { type: 'ANALYSE_START', id: 3, applicant: { ...applicant, income: 40000 } });
  state = reducer(state, { type: 'ANALYSE_SUCCESS', id: 3, data: {} });
  assert.equal(state.baseline.income, 40000);
  assert.equal(state.comparison, null);
  assert.deepEqual(state.selected, []);
  assert.deepEqual(state.scenarioDraft, {});
});

test('late responses cannot restore a reset application or stale scenario', () => {
  let state = submitted();
  state = reducer(state, { type: 'SCENARIO_START', id: 2, changes: {} });
  state = reducer(state, { type: 'ANALYSE_START', id: 3, applicant });
  assert.equal(reducer(state, { type: 'SCENARIO_SUCCESS', id: 2, data: {} }), state);
  state = reducer(state, { type: 'RESET' });
  assert.equal(reducer(state, { type: 'ANALYSE_SUCCESS', id: 3, data: {} }), state);
  assert.equal(state.baseline, null);
});

test('a failed new baseline preserves the last valid baseline; scenario errors clear stale results', () => {
  let state = submitted();
  const baseline = state.baseline;
  state = reducer(state, { type: 'ANALYSE_START', id: 2, applicant: { ...applicant, reports: -1 } });
  state = reducer(state, { type: 'ANALYSE_ERROR', id: 2, message: 'Invalid reports' });
  assert.equal(state.baseline, baseline);
  state = reducer(state, { type: 'SCENARIO_START', id: 3, changes: {} });
  state = reducer(state, { type: 'SCENARIO_SUCCESS', id: 3, data: {} });
  state = reducer(state, { type: 'SCENARIO_ERROR', message: 'Invalid scenario' });
  assert.equal(state.comparison, null);
  assert.equal(state.baseline, baseline);
});
