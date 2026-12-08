// Presentation metadata only. Python remains the source of validation and model behavior.
export const fields = [
  { key: 'age', label: 'Age', unit: 'years', group: 'Applicant profile', help: 'Age in years, including fractions (30.75 = 30 years, 9 months). Ages below 1 are treated as missing.' },
  { key: 'income', label: 'Annual income', unit: 'USD / year', group: 'Applicant profile', help: 'Actual annual US dollars, not monthly income. Gross/net and household/individual basis are unspecified. Conversion happens once in Python.' },
  { key: 'selfemp', label: 'Self-employed', group: 'Applicant profile', options: [['no', 'No'], ['yes', 'Yes']], help: 'Recorded self-employment category.' },
  { key: 'reports', label: 'Derogatory credit reports', group: 'Credit record', help: 'Count of major derogatory credit-history reports. Nonnegative whole number; the source does not establish a lookback period.' },
  { key: 'active', label: 'Active credit accounts', group: 'Credit record', help: 'Nonnegative whole count of active credit accounts. Not documented as exclusively credit cards.' },
  { key: 'majorcards', label: 'Major cards (recorded code)', group: 'Credit record', options: [['0', '0 (recorded code)'], ['1', '1 (recorded code)']], help: 'Preserve the dataset\'s 0/1 encoding. Documentation calls it a count, but whether 1 means exactly one or at least one is unresolved. Blank uses saved imputation.' },
  { key: 'owner', label: 'Owns their home', group: 'Household & residence', options: [['no', 'No'], ['yes', 'Yes']], help: 'Whether the applicant owns their home, using the recorded yes/no category.' },
  { key: 'months', label: 'Time at current address', unit: 'months', group: 'Household & residence', help: 'Nonnegative whole months at the current residential address. Not employment duration or credit-history length.' },
  { key: 'dependents', label: 'Dependents (recorded value)', group: 'Household & residence', help: 'Nonnegative whole recorded value. Sources disagree about an offset of one. Do not add or subtract one.' },
];
export const labels = Object.fromEntries(fields.map(f => [f.key, f.label]));
export const groups = [...new Set(fields.map(f => f.group))];
export const emptyDraft = () => Object.fromEntries(fields.map(f => [f.key, '']));
export const draftFrom = values => Object.fromEntries(fields.map(f => [f.key, values[f.key] == null ? '' : String(values[f.key])]));

export function parseDraft(draft, keys = fields.map(f => f.key)) {
  return Object.fromEntries(keys.map(key => {
    const text = String(draft[key] ?? '').trim();
    if (key === 'owner' || key === 'selfemp') {
      if (!text) throw new Error(`Choose Yes or No for ${labels[key].toLowerCase()}.`);
      return [key, text];
    }
    if (!text) return [key, null];
    const value = Number(text);
    if (!Number.isFinite(value)) throw new Error(`Enter a finite number for ${labels[key].toLowerCase()}.`);
    return [key, value]; // Raw income travels with an explicit envelope income_mode.
  }));
}
export const percent = value => `${(value * 100).toFixed(2)}%`;
export const signed = (value, digits = 2) => `${value > 0 ? '+' : ''}${value.toFixed(digits)}`;
export function displayValue(key, value, modelUnits = false, incomeMode = 'usd') {
  if (value == null) return 'Missing (saved median)';
  if (key === 'income') {
    if (!modelUnits && incomeMode === 'inr_lakh') return `₹${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value)} lakh / year`;
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 }).format(value * (modelUnits ? 10000 : 1)) + ' / year' + (modelUnits ? ' (model equivalent)' : '');
  }
  if (typeof value === 'number') return new Intl.NumberFormat('en-US', { maximumFractionDigits: 6 }).format(value);
  return value === 'yes' ? 'Yes' : value === 'no' ? 'No' : value;
}
