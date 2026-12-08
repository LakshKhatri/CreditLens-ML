"""Verify the deployed API against local saved pipelines using hypothetical inputs."""
from pathlib import Path
import sys, json, hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import httpx
import predict
import decision_tools
from income_conversion import model_units

BASE='https://creditlens-ml-q08s.onrender.com'
checks=[]
with httpx.Client(base_url=BASE,timeout=90) as c:
    def get(path):
        r=c.get(path);r.raise_for_status();checks.append({'path':path,'status':r.status_code});return r.json()
    def post(path,body,status=200):
        r=c.post(path,json=body,headers={'Origin':BASE});assert r.status_code==status,(path,r.status_code,r.text)
        checks.append({'path':path,'status':r.status_code});return r.json()
    assert get('/api/health')['status']=='ok'
    info=get('/api/model');assert info['threshold']==predict._ARTIFACT['threshold']
    a={**info['example'],'reports':0}
    result=post('/api/analyse',{'applicant':a})
    assert result['prediction']==predict.predict_application(model_units(a))
    explain=result['explanation'];assert abs(explain['intercept']+sum(x['contribution'] for x in explain['contributions'])-result['prediction']['approval_probability']*100)<1e-8
    scenario=post('/api/what-if',{'applicant':a,'changes':{'income':14100}})
    assert scenario==predict.what_if_application(model_units(a),model_units({'income':14100}))
    search=post('/api/income-search',{'applicant':a,'lower':2100,'upper':135000,'step':1000,'direction':'either'})
    assert search['point_count']==134 and search['nearest'][0]['income']==14100
    compare=post('/api/compare-models',{'applicant':{**a,'income':14100}})
    assert compare['available_count']==6 and compare['approved_count']==4
    local_compare=decision_tools.compare_models({**a,'income':14100},'usd')
    import math
    for remote_row,local_row in zip(compare['models'],local_compare['models']):
        for key,value in remote_row.items():
            if isinstance(value,float):
                assert math.isclose(value,local_row[key],rel_tol=0,abs_tol=1e-11),(remote_row['model_name'],key)
            else:
                assert value==local_row[key],(remote_row['model_name'],key)
    inr={**a,'income':15}
    converted=post('/api/analyse',{'applicant':inr,'income_mode':'inr_lakh'})
    assert converted['prediction']==predict.predict_application(model_units(inr,'inr_lakh'))
    missing=post('/api/analyse',{'applicant':{**a,'income':None,'age':.5}})
    assert missing['prediction']==predict.predict_application(model_units({**a,'income':None,'age':.5}))
    post('/api/analyse',{'applicant':{**a,'income':'23150'}},422)
    post('/api/analyse',{'applicant':{**a,'reports':-1}},422)
    post('/api/income-search',{'applicant':a,'lower':0,'upper':1000000,'step':1,'direction':'either'},422)
    bad=c.post('/api/analyse',json={'applicant':a},headers={'Origin':'https://unrelated.example'})
    assert bad.status_code==403
    homepage=c.get('/');assert homepage.status_code==200 and '<div id="root">' in homepage.text
    checks.extend([{'path':'/api/analyse (untrusted origin)','status':403},{'path':'/','status':200}])
    evidence=dict(base_url=BASE,checks=checks,baseline=result['prediction'],scenario=scenario,
        income_search_summary={k:search[k] for k in ['point_count','nearest']},
        comparison=compare,inr_prediction=converted['prediction'],verified_on='2026-12-08',
        artifact_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'models').rglob('*.joblib')})
    (ROOT/'documentation/live-verification.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
    print(json.dumps({'checks':len(checks),'all_passed':True,'available_models':compare['available_count'],'baseline':result['prediction'],'inr':converted['prediction']}))
