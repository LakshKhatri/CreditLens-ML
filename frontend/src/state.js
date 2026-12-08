import { emptyDraft, draftFrom } from './fields.js';
import { switchIncome } from './income.js';

export const initialState = () => ({ draft: emptyDraft(), baseline: null, analysis: null,
  analysisVersion: 0,
  incomeMode: 'usd', baselineIncomeMode: 'usd', scenarioIncomeMode: 'usd',
  selected: [], scenarioDraft: {}, comparison: null,
  pendingAnalysis: null, pendingScenario: null, analysisError: '', scenarioError: '' });

export function reducer(state, action) {
  switch (action.type) {
    case 'EDIT': return { ...state, draft: { ...state.draft, [action.key]: action.value } };
    case 'LOAD': return { ...state, draft: draftFrom(action.example), incomeMode: 'usd', analysisError: '' };
    case 'INCOME_MODE':
    case 'SCENARIO_INCOME_MODE': {
      const scenario = action.type === 'SCENARIO_INCOME_MODE';
      const modeKey = scenario ? 'scenarioIncomeMode' : 'incomeMode';
      const draftKey = scenario ? 'scenarioDraft' : 'draft';
      const errorKey = scenario ? 'scenarioError' : 'analysisError';
      try {
        const income = switchIncome(state[draftKey].income, state[modeKey], action.mode, action.ppp);
        return { ...state, [modeKey]: action.mode,
          [draftKey]: { ...state[draftKey], income }, [errorKey]: '' };
      } catch (error) { return { ...state, [errorKey]: error.message }; }
    }
    case 'RESET': return initialState();
    case 'ANALYSE_START': return { ...state, pendingAnalysis: { id: action.id, applicant: action.applicant, incomeMode: action.incomeMode ?? state.incomeMode }, pendingScenario: null, analysisError: '' };
    case 'ANALYSE_SUCCESS':
      if (state.pendingAnalysis?.id !== action.id) return state;
      return { ...state, baseline: { ...state.pendingAnalysis.applicant }, analysis: action.data,
        analysisVersion: action.id,
        baselineIncomeMode: state.pendingAnalysis.incomeMode, scenarioIncomeMode: state.pendingAnalysis.incomeMode,
        pendingAnalysis: null, comparison: null, selected: [], scenarioDraft: {}, scenarioError: '' };
    case 'ANALYSE_ERROR':
      if (action.id != null && state.pendingAnalysis?.id !== action.id) return state;
      return { ...state, pendingAnalysis: null, analysisError: action.message };
    case 'SELECT': {
      const selected = state.selected.includes(action.key) ? state.selected.filter(k => k !== action.key) : [...state.selected, action.key];
      const defaults = draftFrom(state.baseline);
      defaults.income = switchIncome(defaults.income, state.baselineIncomeMode, state.scenarioIncomeMode, action.ppp);
      return { ...state, selected, scenarioDraft: { ...defaults, ...state.scenarioDraft }, scenarioError: '' };
    }
    case 'SCENARIO_EDIT': return { ...state, scenarioDraft: { ...state.scenarioDraft, [action.key]: action.value } };
    case 'SCENARIO_START': return { ...state, pendingScenario: { id: action.id, changes: action.changes }, comparison: null, scenarioError: '' };
    case 'SCENARIO_SUCCESS':
      if (state.pendingScenario?.id !== action.id) return state;
      return { ...state, comparison: { result: action.data, submittedChanges: state.pendingScenario.changes }, pendingScenario: null };
    case 'SCENARIO_ERROR':
      if (action.id != null && state.pendingScenario?.id !== action.id) return state;
      return { ...state, comparison: null, pendingScenario: null, scenarioError: action.message };
    default: return state;
  }
}
