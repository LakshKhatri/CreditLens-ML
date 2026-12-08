import test from 'node:test';
import assert from 'node:assert/strict';
import {initialLab, labReducer, selectedApplicant, parseSearch, searchDefaults} from '../src/labState.js';
import {initialState, reducer} from '../src/state.js';

const baseline={income:15,reports:0,age:30.75,incomeMode:'not-an-input',owner:'no'};
const search={baseline:{id:'b',income:15,is_baseline:true},points:[{id:'b',income:15,is_baseline:true},{id:'s',income:20,is_baseline:false}]};

test('point selection changes income only and never edits the original application',()=>{
  const original={...baseline};
  assert.deepEqual(selectedApplicant(baseline,search,'s'),{...baseline,income:20});
  assert.deepEqual(selectedApplicant(baseline,search,'b'),baseline);
  assert.deepEqual(selectedApplicant(baseline,search,null),baseline);
  assert.deepEqual(baseline,original);
});
test('late comparisons cannot mix selected scenario and original results',()=>{
  let state={...initialLab(),search};
  state=labReducer(state,{type:'COMPARE_START',id:1});
  state=labReducer(state,{type:'SELECT_POINT',id:'s'});
  assert.equal(labReducer(state,{type:'COMPARE_SUCCESS',id:1,result:{wrong:true}}),state);
  state=labReducer(state,{type:'COMPARE_START',id:2});
  state=labReducer(state,{type:'SELECT_POINT',id:null});
  assert.equal(labReducer(state,{type:'COMPARE_SUCCESS',id:2,result:{wrong:true}}),state);
  assert.equal(state.comparison,null);
  assert.equal(state.selectedId,null);
});
test('new searches clear point/comparison; only the newest response wins; cancellation invalidates in-flight work',()=>{
  let state={...initialLab(),search,selectedId:'s',comparison:{old:true}};
  state=labReducer(state,{type:'SEARCH_START',id:1});
  assert.equal(state.search,null);assert.equal(state.selectedId,null);assert.equal(state.comparison,null);
  state=labReducer(state,{type:'SEARCH_START',id:2});
  assert.equal(labReducer(state,{type:'SEARCH_SUCCESS',id:1,result:search}),state);
  state=labReducer(state,{type:'CANCEL'});
  assert.equal(labReducer(state,{type:'SEARCH_SUCCESS',id:2,result:search}),state);
});
test('new submission versions reset the mounted exploration without using main-form edits as baseline',()=>{
  let state=reducer(initialState(),{type:'ANALYSE_START',id:5,applicant:baseline});
  state=reducer(state,{type:'ANALYSE_SUCCESS',id:5,data:{}});
  const prior=state.baseline;
  state=reducer(state,{type:'EDIT',key:'income',value:'99'});
  assert.equal(state.baseline,prior);assert.equal(state.analysisVersion,5);
  state=reducer(state,{type:'ANALYSE_START',id:6,applicant:{...baseline,income:99}});
  assert.equal(reducer(state,{type:'ANALYSE_SUCCESS',id:5,data:{wrong:true}}),state);
  state=reducer(state,{type:'ANALYSE_SUCCESS',id:6,data:{}});
  assert.equal(state.analysisVersion,6);assert.equal(state.baseline.income,99);
});
test('search blanks and invalid bounds are rejected; defaults convert USD training values to INR lakh without model scaling',()=>{
  for(const draft of [{lower:'',upper:'30',step:'1'},{lower:'0',upper:'30',step:'0'},{lower:'2',upper:'1',step:'1'},{lower:'0',upper:'Infinity',step:'1'}])assert.throws(()=>parseSearch(draft));
  const config={training_income_usd_min:2100,training_income_usd_max:135000,default_intervals:100,ppp:{value:19.90}};
  const defaults=searchDefaults({income:15},'inr_lakh',config);
  assert.equal(Number(defaults.lower),2100*19.90/100000);
  assert.equal(Number(defaults.upper),135000*19.90/100000);
  assert.equal(parseSearch({...defaults,direction:'higher'}).direction,'higher');
});
