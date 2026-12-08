import { useEffect, useReducer, useRef, useState } from 'react';
import { request } from './api.js';
import { percent, signed } from './fields.js';
import { initialLab, labReducer, searchDefaults, selectedApplicant, parseSearch } from './labState.js';

const number = value => new Intl.NumberFormat('en-US', {maximumFractionDigits: 10}).format(value);
const exact = value => String(value);
const describe = p => `${exact(p.income)}: ${percent(p.approval_probability)} / cutoff ${percent(p.threshold)} / ${p.predicted_outcome}${p.is_baseline ? ' / original' : ''}`;

function Graph({ search, selectedId, onSelect, unit }) {
  const { points, baseline, nearest } = search;
  const low = points[0].income, high = points.at(-1).income;
  const x = income => 60 + (income - low) / (high - low || 1) * 690;
  const y = score => 255 - score * 220;
  return <figure className="income-graph">
    <figcaption>Tested income vs CatBoost approval-class score. Cutoff: {percent(baseline.threshold)}. Markers are evaluated points; untested incomes are not interpolated.</figcaption>
    <svg viewBox="0 0 800 310" aria-hidden="true">
      {[0, .25, .5, .75, 1].map(v => <g key={v}><line x1="60" x2="750" y1={y(v)} y2={y(v)} className="plot-grid"/><text x="52" y={y(v)+4} textAnchor="end">{v*100}%</text></g>)}
      <line x1="60" x2="750" y1={y(baseline.threshold)} y2={y(baseline.threshold)} className="cutoff-line"/>
      <text x="750" y={y(baseline.threshold)-8} textAnchor="end">Cutoff {percent(baseline.threshold)}</text>
      {points.map(point => <circle key={point.id} data-point-id={point.id} cx={x(point.income)} cy={y(point.approval_probability)} r={3.8} className="tested-point" onClick={() => onSelect(point.id)}><title>{describe(point)}</title></circle>)}
      {nearest.map(point => <circle key={point.id} cx={x(point.income)} cy={y(point.approval_probability)} r="8" className="nearest-marker" onClick={() => onSelect(point.id)}/>)}
      <path d={`M${x(baseline.income)},${y(baseline.approval_probability)-8} l8,8 -8,8 -8,-8 Z`} className="baseline-marker" onClick={() => onSelect(baseline.id)}/>
      {points.filter(p=>p.id === selectedId).map(point => <rect key={point.id} x={x(point.income)-10} y={y(point.approval_probability)-10} width="20" height="20" className="selected-marker"/>)}
      <text x="60" y="277">{number(low)}</text><text x="750" y="277" textAnchor="end">{number(high)}</text>
      <text x="400" y="302" textAnchor="middle">Annual income ({unit})</text>
    </svg>
    <p className="small muted">Diamond: original · Ring: closest tested flip · Square: selected. Use the selector below to explore every tested point with a keyboard.</p>
    <label htmlFor="tested-point">Choose a tested income (exact submitted value)</label>
    <select id="tested-point" value={selectedId ?? baseline.id} onChange={event => onSelect(event.target.value)}>
      {points.map(point=><option value={point.id} key={point.id}>{describe(point)}{nearest.some(p=>p.id===point.id) ? ' / closest tested flip' : ''}</option>)}
    </select>
  </figure>;
}

function PointDetails({ point, baseline, unit }) {
  return <div className="point-details" data-testid="point-details">
    <p><strong>{point.is_baseline ? 'Original application' : 'Selected scenario'}</strong> · Income: <strong>{exact(point.income)} {unit}</strong> · {point.predicted_outcome}</p>
    <p>Approval-class score {percent(point.approval_probability)} · Cutoff {percent(point.threshold)} · {signed(point.margin_percentage_points, 4)} percentage points from cutoff.</p>
    <p>Original income {exact(baseline.income)} {unit} ({baseline.predicted_outcome}, score {percent(baseline.approval_probability)}). Income change {signed(point.income_change, 6)} {unit}; score change {signed(point.score_change_percentage_points, 4)} percentage points.</p>
    <small>Full-precision model income: {exact(point.model_income)} × $10,000. Displayed scores are rounded; decisions use the saved full-precision cutoff.</small>
  </div>;
}

export default function DecisionLab({ baseline, incomeMode, prediction, settings, parentBusy, dirty }) {
  const [state, dispatch] = useReducer(labReducer, undefined, initialLab);
  const [draft, setDraft] = useState(()=>searchDefaults(baseline, incomeMode, settings));
  const sequence = useRef(0);
  const unit = incomeMode === 'inr_lakh' ? '₹ lakh / year' : 'USD / year';
  useEffect(()=>{ if(parentBusy) { sequence.current++; dispatch({type:'CANCEL'}); } },[parentBusy]);
  const point = state.search?.points.find(p=>p.id===state.selectedId) ?? state.search?.baseline;
  const scenario = point && !point.is_baseline;
  const context = scenario ? 'Selected scenario' : 'Original application';
  const select = id => { sequence.current++; dispatch({type:'SELECT_POINT',id}); };
  async function search(event) {
    event.preventDefault();
    let parameters;
    try { parameters = parseSearch(draft); } catch(error) { dispatch({type:'SEARCH_ERROR',message:error.message}); return; }
    const id = ++sequence.current;
    dispatch({type:'SEARCH_START',id});
    try { const result = await request('income-search',{applicant:baseline,income_mode:incomeMode,...parameters}); dispatch({type:'SEARCH_SUCCESS',id,result}); }
    catch(error) { dispatch({type:'SEARCH_ERROR',id,message:error.message}); }
  }
  async function compare() {
    const applicant = selectedApplicant(baseline,state.search,state.selectedId);
    const id = ++sequence.current;
    dispatch({type:'COMPARE_START',id});
    try { const result = await request('compare-models',{applicant,income_mode:incomeMode}); dispatch({type:'COMPARE_SUCCESS',id,result}); }
    catch(error) { dispatch({type:'COMPARE_ERROR',id,message:error.message}); }
  }
  return <div className="decision-lab" aria-labelledby="decision-lab-title">
    <h3 id="decision-lab-title">Find and explore a decision flip</h3>
    <p className="small muted">Uses the original application you submitted. {dirty ? 'Main-form edits have not been submitted; this still belongs to the earlier submission.' : 'Only income changes during this search; the other eight inputs stay fixed.'}</p>
    <p>Original application: <strong>{prediction.predicted_outcome}</strong> · Approval-class score <strong>{percent(prediction.approval_probability)}</strong> · Cutoff {percent(prediction.threshold)} · {signed((prediction.approval_probability-prediction.threshold)*100,4)} percentage points from cutoff.</p>
    <form onSubmit={search} className="search-form">
      <div className="search-controls">{[['lower','Lower bound'],['upper','Upper bound'],['step','Step size']].map(([key,label])=><label key={key}>{label} ({unit})<input id={`search-${key}`} type="number" step="any" value={draft[key]} onChange={event=>setDraft({...draft,[key]:event.target.value})}/></label>)}
        <label>Direction<select id="search-direction" value={draft.direction} onChange={event=>setDraft({...draft,direction:event.target.value})}><option value="either">Either direction</option><option value="higher">Higher incomes only</option><option value="lower">Lower incomes only</option></select></label>
      </div>
      <p className="small muted">Defaults use original training income values. Range must include the original income. At most {settings.max_points.toLocaleString()} points including the exact original income. Increase the step or narrow the range for larger searches.</p>
      <button type="submit" className="secondary-button" disabled={parentBusy || !!state.pendingSearch}>{state.pendingSearch ? 'Testing incomes…' : prediction.predicted_outcome === 'Rejected' ? 'Find nearest approval' : 'Find nearest rejection'}</button>
    </form>
    {state.searchError && <p className="error-notice" role="alert">{state.searchError}</p>}
    {state.search && <div className="search-results" aria-live="polite">
      <p>Last tested range: {number(state.search.tested_min)}–{number(state.search.tested_max)} {unit} (requested bounds {number(state.search.lower)}–{number(state.search.upper)}); direction: {state.search.direction}; step: {exact(state.search.step)} {unit}; {state.search.point_count} points tested.</p>
      <p>{state.search.interpretation}</p>
      {state.search.nearest.length ? <div><h4>{state.search.nearest.length > 1 ? 'Tied closest tested incomes' : 'Closest tested income'} for {state.search.target_outcome.toLowerCase()}</h4>{state.search.nearest.map(p=><div key={p.id} className="nearest-result"><PointDetails point={p} baseline={state.search.baseline} unit={unit}/><button type="button" className="text-button" onClick={()=>select(p.id)} disabled={parentBusy}>Select this closest tested income</button></div>)}</div> : <p><strong>No tested income flipped the decision.</strong> The graph and selector still show all tested points. A different range or step may give different results.</p>}
      <Graph search={state.search} selectedId={state.selectedId} onSelect={id=>!parentBusy && select(id)} unit={unit}/>
      {point && <PointDetails point={point} baseline={state.search.baseline} unit={unit}/>}
    </div>}
    <div className="six-models">
      <h3>Ask all six models</h3>
      <p data-testid="comparison-context"><strong>{context}</strong>{scenario ? ` · Income ${exact(point.income)} ${unit}; only income differs from the original.` : ` · Income ${baseline.income == null ? 'missing (imputed)' : exact(baseline.income)} ${unit}.`}</p>
      {scenario && <button className="text-button" type="button" onClick={()=>select(null)}>Return to original application</button>}
      <button className="secondary-button" type="button" onClick={compare} disabled={parentBusy || !!state.pendingComparison || !!state.pendingSearch}>{state.pendingComparison ? 'Asking models…' : scenario ? 'Compare this scenario across six models' : 'Compare original application across six models'}</button>
      {state.comparisonError && <p role="alert" className="error-notice">{state.comparisonError}</p>}
      {state.comparison && <div aria-live="polite"><p><strong>{state.comparison.approved_count} of {state.comparison.available_count} {state.comparison.available_count === 6 ? 'models' : 'available models'} predict Approved.</strong> {state.comparison.available_count} of {state.comparison.requested_count} models successfully compared.</p><p className="small muted">{state.comparison.interpretation}</p>
        <div className="table-scroll" role="region" aria-label="Six-model comparison table; scroll horizontally on narrow screens" tabIndex={0}><table><caption>Model agreement for {context.toLowerCase()}</caption><thead><tr><th>Model</th><th>Approval-class score</th><th>Own cutoff</th><th>Decision</th></tr></thead><tbody>{state.comparison.models.map(row=><tr key={row.model_name}><th scope="row">{row.model_name}{row.active && <span className="active-model">Active CreditLens model</span>}<small className="model-source">{row.source}</small></th>{row.available ? <><td title={exact(row.approval_probability)}>{percent(row.approval_probability)}</td><td title={exact(row.threshold)}>{percent(row.threshold)}</td><td>{row.predicted_outcome}</td></> : <td colSpan="3">Unavailable: {row.status}</td>}</tr>)}</tbody></table></div>
      </div>}
    </div>
  </div>;
}
