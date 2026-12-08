import { useEffect, useReducer, useRef, useState } from 'react';
import { fields, labels, groups, parseDraft, draftFrom, percent, signed, displayValue } from './fields.js';
import { initialState, reducer } from './state.js';
import { request } from './api.js';
import { incomePreview, analysisPayload, scenarioPayload } from './income.js';
import DecisionLab from './DecisionLab.jsx';

function Icon({ name = 'lens', size = 20, ...props }) {
  const paths = {
    lens: <><circle cx="10" cy="10" r="6.8"/><path d="m15 15 6 6M6 11l3-3 3 2 3-4"/></>,
    arrow: <><path d="M4 12h15m-6-6 6 6-6 6"/></>,
    chevron: <path d="m6 9 6 6 6-6"/>,
    sliders: <><path d="M4 7h6m4 0h6M4 17h10m4 0h2"/><circle cx="12" cy="7" r="2"/><circle cx="16" cy="17" r="2"/></>,
    chart: <><path d="M4 3v17h17M8 15h4M8 10h10M8 5h6"/></>,
    check: <path d="m5 12 4 4L19 6"/>,
    minus: <path d="M6 12h12"/>,
    lock: <><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></>,
    refresh: <><path d="M20 7v5h-5M4 17v-5h5"/><path d="M6 7a7 7 0 0 1 12-1l2 6M4 12l2 6a7 7 0 0 0 12-1"/></>,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>{paths[name] || paths.lens}</svg>;
}

function Field({ field, value, onChange, prefix = 'base' }) {
  const id = `${prefix}-${field.key}`;
  const [open, setOpen] = useState(false);
  return <div className={`field field-${field.key}`}>
    <div className="field-label"><label htmlFor={id}>{field.label}</label>
      <div className="help-wrap" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
        <button type="button" className="help-button" aria-label={`About ${field.label}`} aria-expanded={open} aria-controls={`${id}-help`} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onKeyDown={e => { if (e.key === 'Escape') setOpen(false); }} onClick={() => setOpen(!open)}>?</button>
        <span role="tooltip" id={`${id}-help`} className={`tooltip ${open ? 'visible' : ''}`}>{field.help}</span>
      </div>
    </div>
    <div className="input-wrap">
      {field.options ? <select id={id} value={value ?? ''} onChange={e => onChange(e.target.value)} aria-describedby={`${id}-help`}>
        <option value="">{field.key === 'majorcards' ? 'Unknown (use saved median)' : 'Select an option'}</option>
        {field.options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
      </select> : <input id={id} type="number" step="any" inputMode="decimal" value={value ?? ''} onChange={e => onChange(e.target.value)} placeholder="Unknown" aria-describedby={`${id}-help`} />}
      {field.unit && <span className="input-unit">{field.unit}</span>}
    </div>
  </div>;
}
function ErrorNotice({ message }) {
  return message ? <div className="error-notice" role="alert"><strong>Let's check that.</strong><span>{message}</span></div> : null;
}
function IncomeField({ value, mode, ppp, onChange, onModeChange, prefix = 'base', disabled = false }) {
  const inr = mode === 'inr_lakh';
  let preview = '';
  try { if (inr && ppp) preview = incomePreview(value, mode, ppp); } catch { /* Existing form validation shows invalid values on submission. */ }
  const field = { ...fields.find(f => f.key === 'income'),
    label: inr ? 'Annual income (₹ lakh)' : 'Annual income',
    unit: inr ? 'lakh / year' : 'USD / year',
    help: inr ? 'Annual INR lakh: enter 15 for ₹15,00,000. Estimated purchasing power uses the saved World Bank household-consumption PPP factor.' : 'Annual US dollars. Enter 23150 for $23,150 per year.' };
  return <div className="field field-income income-controls">
    <label htmlFor={`${prefix}-income-mode`}>Income currency</label>
    <div className="input-wrap"><select id={`${prefix}-income-mode`} value={mode} disabled={disabled} onChange={e => onModeChange(e.target.value)}>
      <option value="usd">USD — annual US dollars</option><option value="inr_lakh" disabled={!ppp}>INR — annual ₹ lakh (PPP)</option>
    </select></div>
    <Field field={field} value={value} onChange={onChange} prefix={prefix}/>
    {inr && <p className="income-estimate" role="status" aria-live="polite" id={`${prefix}-income-estimate`}>{preview || `Enter annual income in lakh to estimate purchasing power (PPP ${ppp?.year ?? 'unavailable'}).`}</p>}
    <p className="small muted income-note">Switching currency keeps the estimated purchasing-power equivalent; it converts the amount shown.</p>
    {inr && <p className="small muted income-note">Approximate input for a historical US model, not a market exchange rate or an inflation adjustment. <a href={ppp?.source_url} target="_blank" rel="noreferrer">World Bank household-consumption PPP ({ppp?.year})</a>: ₹{ppp?.value.toFixed(4)} per international dollar.</p>}
  </div>;
}
function Imputations({ explanation }) {
  const imputed = explanation.contributions.filter(row => row.imputed);
  return imputed.length ? <div className="imputation-note"><strong>Some values were substituted</strong>{imputed.map(row => <p key={row.input_feature}>{labels[row.input_feature]}: {row.imputation_reason === 'age_below_1' ? 'age below 1 was treated as missing' : 'not provided'}. Saved training median: {displayValue(row.input_feature, row.value_after_imputation, true)}. This is a substitute, not a known applicant fact.</p>)}</div> : null;
}
function Overview({ prediction }) {
  const approved = prediction.predicted_label === 1;
  const probability = prediction.approval_probability;
  return <section className="panel overview" aria-labelledby="prediction-title">
    <div className="section-head"><div className="eyebrow">PREDICTION OVERVIEW</div><span className="small-tag">Saved model</span></div>
    <div className="decision-row"><div><p className="muted small">Model prediction</p><h2 id="prediction-title" className={approved ? 'positive-text' : 'negative-text'}>{prediction.predicted_outcome}</h2></div><span className={`decision-symbol ${approved ? 'positive' : 'negative'}`}><Icon name={approved ? 'check' : 'minus'} size={30}/></span></div>
    <div className="probability-row"><div><span className="probability">{percent(probability)}</span><p className="muted small">Model-estimated approval probability</p></div><div className="threshold-stat"><strong>{percent(prediction.threshold)}</strong><span>decision threshold</span></div></div>
    <div className="probability-scale" role="img" aria-label={`Approval probability ${percent(probability)}, decision threshold ${percent(prediction.threshold)}`}>
      <div className="probability-track"><div className={`probability-fill ${approved ? '' : 'below'}`} style={{ width: `${probability * 100}%` }}/><span className="threshold-marker" style={{ left: `${prediction.threshold * 100}%` }}><span>Threshold</span></span></div>
      <div className="scale-ticks"><span>0%</span><span>50%</span><span>100%</span></div>
    </div>
    <p className="result-note">The model labels an application approved when its probability meets or exceeds the saved threshold. This is an estimate, not a bank decision.</p>
    <p className="cutoff-distance">Approval-class score is {Math.abs((probability-prediction.threshold)*100).toFixed(4)} percentage points {probability >= prediction.threshold ? 'above or at' : 'below'} the cutoff. Decisions use full precision.</p>
  </section>;
}
function Explanation({ explanation }) {
  const rows = [...explanation.contributions].sort((a, b) => b.contribution - a.contribution);
  const max = Math.max(...rows.map(row => Math.abs(row.contribution)), 0.001);
  const strongestPositive = explanation.largest_positive_contributions[0];
  const strongestNegative = explanation.largest_negative_contributions[0];
  return <section className="panel explanation" aria-labelledby="explanation-title">
    <div className="section-head"><div><div className="eyebrow">BEHIND THE SCORE</div><h3 id="explanation-title">What shaped this prediction?</h3></div><Icon name="chart"/></div>
    <p className="muted small">Exact Shapley contributions to <strong>approval probability (percentage points)</strong>.</p>
    <div className="chart-directions"><span><Icon name="arrow" size={12} style={{ transform: 'rotate(180deg)' }}/>Toward rejection</span><span>Toward approval<Icon name="arrow" size={12}/></span></div>
    <div className="contribution-chart" role="list" aria-label="Feature contributions in probability percentage points">
      {rows.map(row => <div className="contribution-row" role="listitem" key={row.feature} title={`${labels[row.input_feature]}: ${signed(row.contribution, 6)} percentage points`}>
        <span className="contribution-label">{labels[row.input_feature]}{row.imputed && <span className="imputed-dot" title="Saved median substituted">*</span>}</span>
        <div className="contribution-track" aria-hidden="true"><span className="zero-axis"/><span className={`contribution-bar ${row.contribution >= 0 ? 'positive' : 'negative'}`} style={{ width: `${Math.abs(row.contribution) / max * 48}%`, left: row.contribution >= 0 ? '50%' : `${50 - Math.abs(row.contribution) / max * 48}%` }}/></div>
        <span className={`contribution-number ${row.contribution > 0 ? 'positive-text' : row.contribution < 0 ? 'negative-text' : ''}`}>{signed(row.contribution, 3)}</span>
      </div>)}
    </div>
    <div className="insight-grid"><div><span className="insight-dot positive"/><span>Strongest positive association</span><strong>{strongestPositive ? labels[strongestPositive.input_feature] : 'None at these inputs'}</strong>{strongestPositive && <small>{signed(strongestPositive.contribution, 4)} percentage points</small>}</div><div><span className="insight-dot negative"/><span>Strongest negative association</span><strong>{strongestNegative ? labels[strongestNegative.input_feature] : 'None at these inputs'}</strong>{strongestNegative && <small>{signed(strongestNegative.contribution, 4)} percentage points</small>}</div></div>
    <p className="result-note">{explanation.interpretation} Reference approval probability: {explanation.intercept.toFixed(4)}%.</p>
    <Imputations explanation={explanation}/>
  </section>;
}
function Comparison({ result }) {
  return <div className="comparison-result" aria-live="polite">
    <div className="comparison-metrics"><div><span>Submitted baseline</span><strong>{percent(result.original.approval_probability)}</strong><small>{result.original.predicted_outcome}</small></div><Icon name="arrow"/><div><span>Hypothetical scenario</span><strong>{percent(result.updated.approval_probability)}</strong><small>{result.updated.predicted_outcome}</small></div><div className="delta"><span>Probability change</span><strong>{signed(result.probability_change_percentage_points)} <small>percentage points</small></strong></div></div>
    <div className="comparison-meta"><span>Decision changed: <strong>{result.label_changed ? 'Yes' : 'No'}</strong></span><span>Threshold: <strong>{percent(result.threshold)}</strong></span></div>
    {Object.keys(result.changes).length ? <div className="table-scroll" role="region" aria-label="Comparison inputs" tabIndex={0}><table><caption>Inputs supplied in this comparison (income shown as the US-dollar model equivalent)</caption><thead><tr><th>Input</th><th>Original</th><th>Hypothetical</th></tr></thead><tbody>{Object.entries(result.changes).map(([key, value]) => <tr key={key}><th scope="row">{labels[key]}</th><td>{displayValue(key, value.original, true)}</td><td>{displayValue(key, value.updated, true)}{value.original === value.updated && <small className="unchanged">Unchanged value</small>}</td></tr>)}</tbody></table></div> : <p className="result-note">No inputs changed. The baseline was compared with itself.</p>}
    {['original', 'updated'].map(version => result.imputed_fields[version].length > 0 && <p className="imputation-note" key={version}>{version === 'original' ? 'Original' : 'Updated'} application used saved training medians for {result.imputed_fields[version].map(key => labels[key]).join(', ')}. These are substitutes, not known applicant facts.</p>)}
    <p className="result-note">This is the last submitted comparison. Draft edits do not update it. Hypothetical model changes are not causal effects, financial advice, or guaranteed approval.</p>
  </div>;
}
function Studio({ state, dispatch, onCompare, ppp, settings, dirty }) {
  const { baseline, selected, scenarioDraft, comparison, pendingScenario, pendingAnalysis } = state;
  return <section className="panel studio" aria-labelledby="studio-title">
    <div className="section-head"><div><div className="eyebrow">EXPLORE A SCENARIO</div><h3 id="studio-title">What-if studio</h3></div><span className="icon-tile"><Icon name="sliders"/></span></div>
    <p className="muted small">Change inputs to explore a hypothetical prediction. Your submitted baseline stays intact.</p>
    {!baseline ? <div className="studio-empty"><Icon name="sliders" size={25}/><span>Analyse an applicant to unlock the studio.</span></div> : <form onSubmit={onCompare}>
      <fieldset className="scenario-selector"><legend>Choose inputs to change</legend><div className="scenario-chips">{fields.map(field => <label key={field.key} className={`scenario-chip ${selected.includes(field.key) ? 'selected' : ''}`}><input type="checkbox" checked={selected.includes(field.key)} onChange={() => dispatch({ type: 'SELECT', key: field.key, ppp })}/><span>{field.label}</span></label>)}</div></fieldset>
      {selected.length > 0 && <div className="scenario-fields">{fields.filter(f => selected.includes(f.key)).map(field => field.key === 'income'
        ? <IncomeField key={field.key} value={scenarioDraft.income} mode={state.scenarioIncomeMode} ppp={ppp} prefix="scenario" disabled={!!pendingScenario || !!pendingAnalysis} onChange={value => dispatch({ type: 'SCENARIO_EDIT', key: 'income', value })} onModeChange={mode => dispatch({ type: 'SCENARIO_INCOME_MODE', mode, ppp })}/>
        : <Field key={field.key} field={field} value={scenarioDraft[field.key]} prefix="scenario" onChange={value => dispatch({ type: 'SCENARIO_EDIT', key: field.key, value })}/>)}</div>}
      <ErrorNotice message={state.scenarioError}/>
      <button className="secondary-button compare-button" disabled={!!pendingScenario || !!pendingAnalysis} type="submit">{pendingScenario ? <><span className="spinner"/>Comparing...</> : <>Compare scenario<Icon name="arrow" size={16}/></>}</button>
      {pendingScenario && <p className="small muted" role="status">Comparing against the submitted applicant...</p>}
      {comparison && <Comparison result={comparison.result}/>}
    </form>}
    {baseline && settings && <DecisionLab key={state.analysisVersion} baseline={baseline} incomeMode={state.baselineIncomeMode} prediction={state.analysis.prediction} settings={settings} parentBusy={!!pendingAnalysis} dirty={dirty}/>}
  </section>;
}
function ModelDetails({ model }) {
  return <details className="panel model-details"><summary><span><Icon name="chart"/><strong>Model details & limitations</strong></span><span className="details-prompt">Explore the model <Icon name="chevron" size={16} className="chevron"/></span></summary>
    <div className="details-body">
      <p>{model.name} / {model.dataset.name} / {model.dataset.rows.toLocaleString()} CSV rows. This run used {model.dataset.training_rows.toLocaleString()} original training applications and {model.dataset.original_test_rows.toLocaleString()} original test applications.</p>
      {model.dataset.excluded_synthetic_rows > 0 && <p className="small muted">{model.dataset.excluded_synthetic_rows.toLocaleString()} synthetic rows were excluded because their original application links could not be verified.</p>}
      <div className="evaluation-grid"><div><span>Test accuracy</span><strong>{percent(model.evaluation.accuracy)}</strong></div><div><span>Test balanced accuracy</span><strong>{percent(model.evaluation.balanced_accuracy)}</strong></div><div><span>Test ROC-AUC</span><strong>{model.evaluation.roc_auc.toFixed(3)}</strong></div></div>
      <p className="small muted">Saved results on original test applications. These describe performance across applicants, not an individual's approval probability. No evaluation runs here.</p>
      {model.validation_comparison.length > 0 && <div className="table-scroll"><table><caption>Original training validation: each model's configuration and threshold selected by balanced accuracy</caption><thead><tr><th>Model</th><th>Threshold</th><th>Accuracy</th><th>Balanced accuracy</th><th>ROC-AUC</th></tr></thead><tbody>{model.validation_comparison.map(row => <tr key={row.model}><th scope="row">{row.model}</th><td>{percent(row.threshold)}</td><td>{percent(row.accuracy)}</td><td>{percent(row.balanced_accuracy)}</td><td>{row.roc_auc.toFixed(3)}</td></tr>)}</tbody></table></div>}
      <h4>Why the {percent(model.threshold)} threshold?</h4><p className="small muted">Training-only cross-validation predictions selected the model and threshold by balanced accuracy, giving approvals and rejections equal weight. Probabilities at or above {percent(model.threshold)} are approved. This cutoff is not a claim of accuracy or guaranteed approval.</p><ul>{model.limitations.map(item => <li key={item}>{item}</li>)}</ul><p className="small muted">Source: {model.evaluation_source}. Input details stay in browser memory and are sent to the hosted model API for calculation. The application does not save submitted inputs to disk. Hosting infrastructure processes network requests.</p>
    </div>
  </details>;
}

export default function App() {
  const [state, dispatch] = useReducer(reducer, undefined, initialState);
  const [model, setModel] = useState(null);
  const [modelError, setModelError] = useState('');
  const [retry, setRetry] = useState(0);
  const sequence = useRef(0);
  useEffect(() => {
    const controller = new AbortController();
    setModelError('');
    request('model', undefined, controller.signal).then(setModel).catch(error => { if (!controller.signal.aborted) setModelError(error.message); });
    return () => controller.abort();
  }, [retry]);
  const dirty = state.baseline && (state.incomeMode !== state.baselineIncomeMode || fields.some(f => state.draft[f.key] !== draftFrom(state.baseline)[f.key]));
  async function analyse(event) {
    event.preventDefault();
    const id = ++sequence.current;
    let applicant;
    try { applicant = parseDraft(state.draft); }
    catch (error) { dispatch({ type: 'ANALYSE_ERROR', message: error.message }); return; }
    dispatch({ type: 'ANALYSE_START', id, applicant, incomeMode: state.incomeMode });
    try { dispatch({ type: 'ANALYSE_SUCCESS', id, data: await request('analyse', analysisPayload({ applicant, incomeMode: state.incomeMode })) }); }
    catch (error) { dispatch({ type: 'ANALYSE_ERROR', id, message: error.message }); }
  }
  async function compare(event) {
    event.preventDefault();
    const id = ++sequence.current;
    let changes;
    try { changes = parseDraft(state.scenarioDraft, state.selected); }
    catch (error) { dispatch({ type: 'SCENARIO_ERROR', message: error.message }); return; }
    dispatch({ type: 'SCENARIO_START', id, changes });
    try { dispatch({ type: 'SCENARIO_SUCCESS', id, data: await request('what-if', scenarioPayload(state, changes)) }); }
    catch (error) { dispatch({ type: 'SCENARIO_ERROR', id, message: error.message }); }
  }
  return <><a className="skip-link" href="#workspace">Skip to workspace</a><header className="topbar"><div className="brand"><span className="brand-mark"><Icon size={27}/></span><div><span className="brand-name">Credit<span>Lens</span></span><p>Understand the prediction.</p></div></div><div className="header-status"><span className="status-dot"/>Local workspace<span className="header-divider"/><Icon name="lock" size={14}/><span>Private by design</span></div></header>
    <main id="workspace" className="workspace"><div className="workspace-heading"><div><p className="eyebrow">APPLICATION WORKSPACE</p><h1>A clearer view of the decision.</h1><p className="muted">One applicant. A transparent prediction. Room to explore.</p></div><span className="educational-note">Educational model <span>|</span> Not a bank decision</span></div>
      {modelError && <div className="connection-error"><ErrorNotice message={modelError}/><button className="text-button" onClick={() => setRetry(v => v + 1)}>Retry connection</button></div>}
      <div className="dashboard-grid"><aside className="applicant-column"><section className="panel applicant-panel" aria-labelledby="applicant-title"><div className="applicant-header"><div><div className="eyebrow">01 / APPLICANT</div><h2 id="applicant-title">The starting point</h2></div><div className="form-actions"><button type="button" className="text-button" disabled={!model || !!state.pendingAnalysis} onClick={() => dispatch({ type: 'LOAD', example: model.example })}>Load example</button><button type="button" className="reset-button" onClick={() => dispatch({ type: 'RESET' })}><Icon name="refresh" size={14}/>Reset</button></div></div><p className="muted small form-intro">Use recorded values. Unknown numerical fields can stay blank; the model will use its saved median.</p>
      <form onSubmit={analyse}>{groups.map((group, index) => <fieldset className="input-group" key={group}><legend><span className="group-number">0{index + 1}</span>{group}</legend><div className="fields-grid">{fields.filter(f => f.group === group).map(field => field.key === 'income'
        ? <IncomeField key={field.key} value={state.draft.income} mode={state.incomeMode} ppp={model?.income_ppp} disabled={!!state.pendingAnalysis} onChange={value => dispatch({ type: 'EDIT', key: 'income', value })} onModeChange={mode => dispatch({ type: 'INCOME_MODE', mode, ppp: model?.income_ppp })}/>
        : <Field key={field.key} field={field} value={state.draft[field.key]} onChange={value => dispatch({ type: 'EDIT', key: field.key, value })}/>)}</div></fieldset>)}<ErrorNotice message={state.analysisError}/><button type="submit" className="primary-button" disabled={!!state.pendingAnalysis || !model}>{state.pendingAnalysis ? <><span className="spinner"/>Analysing application...</> : <>Analyse application<Icon name="arrow" size={18}/></>}</button><p className="privacy-note"><Icon name="lock" size={12}/>Session only. No applicant data is saved.</p></form></section>
      <div className="side-note"><span className="mini-line"/><p>Clarity, without the guesswork.<br/><span>Explore the model, not a promise of approval.</span></p></div></aside>
      <div className="results-column" aria-busy={!!state.pendingAnalysis}>
        {state.analysis ? <><div className={`baseline-banner ${dirty ? 'draft-warning' : ''}`} role="status"><span className="status-dot"/>{state.pendingAnalysis ? 'Analysing a new submission. Results below belong to the previous baseline.' : dirty ? 'Unsubmitted edits - results below use your last submitted applicant.' : 'Results use your submitted applicant.'}<details className="baseline-details"><summary>View baseline</summary><dl>{fields.map(f => <div key={f.key}><dt>{f.label}</dt><dd>{displayValue(f.key, state.baseline[f.key], false, state.baselineIncomeMode)}</dd></div>)}</dl></details></div><Overview prediction={state.analysis.prediction}/><Explanation explanation={state.analysis.explanation}/></> : <section className="panel empty-result" aria-live="polite"><div className="empty-visual"><span className="empty-ring"/><Icon size={42}/></div><span className="small-tag">YOUR PREDICTION, EXPLAINED</span><h2>{state.pendingAnalysis ? 'Reading the model...' : 'Every score has a story.'}</h2><p>{state.pendingAnalysis ? 'Calculating a prediction and its individual feature contributions.' : "Complete the applicant details to see the model's prediction and the factors behind its score."}</p><div className="empty-steps"><span><i>01</i>Submit an applicant</span><span><i>02</i>Understand the score</span><span><i>03</i>Explore a scenario</span></div>{state.pendingAnalysis && <span className="spinner"/>}</section>}
      </div></div>
      <Studio state={state} dispatch={dispatch} onCompare={compare} ppp={model?.income_ppp} settings={model?.exploration} dirty={dirty}/>
      {model ? <ModelDetails model={model}/> : !modelError && <p role="status" className="muted small">Connecting to the model...</p>}
      <footer><span>CreditLens <span className="footer-divider">/</span> Understand the prediction.</span><span>Historical data. Hypothetical scenarios. Human judgment.</span></footer>
    </main></>;
}
