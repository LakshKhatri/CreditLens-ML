import { switchIncome } from './income.js';

export function searchDefaults(baseline, mode, settings) {
  const base = baseline.income;
  const minimum = Number(switchIncome(settings.training_income_usd_min, 'usd', mode, settings.ppp));
  const maximum = Number(switchIncome(settings.training_income_usd_max, 'usd', mode, settings.ppp));
  const lower = Math.min(minimum, base ?? minimum);
  const upper = Math.max(maximum, base ?? maximum);
  // Defaults are a grid, never claims of income recommendations or input limits.
  return { lower: String(lower), upper: String(upper), step: String((upper - lower) / settings.default_intervals || (mode === 'usd' ? 1000 : .1)), direction: 'either' };
}

export const initialLab = () => ({ search: null, selectedId: null, comparison: null,
  pendingSearch: null, pendingComparison: null, searchError: '', comparisonError: '' });

export function labReducer(state, action) {
  switch (action.type) {
    case 'CANCEL': return { ...state, pendingSearch: null, pendingComparison: null };
    case 'SEARCH_START': return { ...initialLab(), pendingSearch: action.id };
    case 'SEARCH_SUCCESS':
      return state.pendingSearch === action.id ? { ...state, search: action.result, pendingSearch: null } : state;
    case 'SEARCH_ERROR':
      return action.id == null || state.pendingSearch === action.id ? { ...state, pendingSearch: null, searchError: action.message } : state;
    case 'SELECT_POINT':
      return { ...state, selectedId: action.id, comparison: null, pendingComparison: null, comparisonError: '' };
    case 'COMPARE_START': return { ...state, pendingComparison: action.id, comparison: null, comparisonError: '' };
    case 'COMPARE_SUCCESS':
      return state.pendingComparison === action.id ? { ...state, pendingComparison: null, comparison: action.result } : state;
    case 'COMPARE_ERROR':
      return action.id == null || state.pendingComparison === action.id ? { ...state, pendingComparison: null, comparisonError: action.message } : state;
    default: return state;
  }
}

export function selectedApplicant(baseline, search, selectedId) {
  const point = search?.points.find(p => p.id === selectedId);
  return point && !point.is_baseline ? { ...baseline, income: point.income } : { ...baseline };
}

export function parseSearch(draft) {
  const parsed = {};
  for (const name of ['lower', 'upper', 'step']) {
    if (String(draft[name] ?? '').trim() === '') throw new Error(`Enter the search ${name}.`);
    parsed[name] = Number(draft[name]);
    if (!Number.isFinite(parsed[name])) throw new Error(`Enter a finite search ${name}.`);
  }
  if (parsed.lower < 0 || parsed.upper < parsed.lower || parsed.step <= 0) throw new Error('Use nonnegative bounds, upper at least lower, and a positive step.');
  return { ...parsed, direction: draft.direction };
}
