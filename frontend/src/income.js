// Preview and display-mode conversion only. Model scaling happens once in Python.
export function incomeEquivalent(value, mode, ppp) {
  if (value == null || String(value).trim() === '') return null;
  const amount = Number(value);
  if (!Number.isFinite(amount)) throw new Error('Enter a finite annual income.');
  if (mode === 'usd') return amount;
  if (mode !== 'inr_lakh') throw new Error('Choose an income mode.');
  if (!Number.isFinite(ppp?.value) || ppp.value <= 0) throw new Error('The saved PPP factor is unavailable.');
  const equivalent = amount * 100000 / ppp.value;
  if (!Number.isFinite(equivalent)) throw new Error('Annual income is outside the supported range.');
  return equivalent;
}

export function switchIncome(value, from, to, ppp) {
  if (from === to) return value ?? '';
  const equivalent = incomeEquivalent(value, from, ppp);
  if (equivalent == null) return '';
  const converted = to === 'usd' ? equivalent : equivalent * ppp.value / 100000;
  if (!Number.isFinite(converted)) throw new Error('Annual income is outside the supported range.');
  return String(converted); // Keep full precision; round only the preview.
}

export function incomePreview(value, mode, ppp) {
  const equivalent = incomeEquivalent(value, mode, ppp);
  if (equivalent == null) return '';
  const rupees = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(Number(value) * 100000);
  const formatted = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(equivalent);
  return `₹${rupees} / year ≈ ${formatted} international dollars / year (PPP ${ppp.year})`;
}

export function analysisPayload(state) {
  return { applicant: state.applicant, income_mode: state.incomeMode ?? 'usd' };
}

export function scenarioPayload(state, changes) {
  return { applicant: state.baseline, income_mode: state.baselineIncomeMode,
    changes, changes_income_mode: state.scenarioIncomeMode };
}
