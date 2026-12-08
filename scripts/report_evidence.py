"""Generate report figures from saved evidence; never fit any estimator."""
from pathlib import Path
import sys, json, hashlib
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, precision_score,
    recall_score, f1_score, roc_auc_score, confusion_matrix, roc_curve)
import predict

OUT = ROOT / 'documentation/figures'
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
meta = predict._ARTIFACT['metadata']
data = pd.read_csv(ROOT/'data/original_applications.csv')
train = data[data.split.eq('train')].copy()
oof = pd.read_csv(ROOT/'models/validation_predictions.csv', float_precision='round_trip')
test = pd.read_csv(ROOT/'models/final_test_predictions.csv', float_precision='round_trip')
y = oof.card.map({'no':0, 'yes':1}).to_numpy()
def save(name):
    plt.tight_layout(); plt.savefig(OUT/f'{name}.png', dpi=180, bbox_inches='tight'); plt.close()
def metrics(y,p,t):
    z=p>=t
    return dict(accuracy=float(accuracy_score(y,z)),balanced_accuracy=float(balanced_accuracy_score(y,z)),
        precision=float(precision_score(y,z)),recall=float(recall_score(y,z)),f1=float(f1_score(y,z)),
        roc_auc=float(roc_auc_score(y,p)),confusion_matrix=confusion_matrix(y,z,labels=[0,1]).tolist())
results=[]
for row in meta['validation_comparison']:
    p=oof[row['model']].to_numpy()
    # CSV values parsed with round-trip precision preserve threshold equality.
    m=metrics(y,p,row['threshold'])
    for key in ['accuracy','balanced_accuracy','roc_auc']:
        assert abs(m[key]-row[key])<1e-12, (row['model'],key,m[key],row[key])
    results.append(dict(model=row['model'],threshold=row['threshold'],**m))
final=metrics(test.actual.to_numpy(),test.approval_probability.to_numpy(),meta['threshold'])
assert final['confusion_matrix']==meta['confusion_matrix']
for key,val in meta['evaluation'].items(): assert abs(final[key]-val)<1e-12
assert len(train)==1055 and len(test)==264
plt.figure(figsize=(7,3)); x=np.arange(2)
for i,(split,frame) in enumerate(data.groupby('split',sort=False)):
    counts=frame.card.value_counts();plt.bar(x+i*.35,[counts.get('no',0),counts.get('yes',0)],width=.35,label=f'{split} (n={len(frame)})')
plt.xticks(x+.175,['Rejected','Approved']);plt.ylabel('Applications');plt.legend();save('class_distribution')
numeric=meta['feature_columns'][:7]
clean=train[numeric].copy();clean.loc[clean.age<1,'age']=np.nan
corr=clean.corr()
plt.figure(figsize=(7,4.7));plt.imshow(corr,vmin=-1,vmax=1,cmap='RdBu_r');plt.xticks(range(7),numeric,rotation=35,ha='right');plt.yticks(range(7),numeric);plt.colorbar(label='Pearson correlation')
for i in range(7):
    for j in range(7):plt.text(j,i,f'{corr.iloc[i,j]:.2f}',ha='center',va='center',fontsize=8)
save('correlation')
names=[r['model'] for r in results]
for key in ['accuracy','balanced_accuracy']:
    plt.figure(figsize=(7,3.1));bars=plt.barh(names,[r[key] for r in results],color=['#6e8fa3']*5+['#157e75']);plt.xlim(0,1);plt.xlabel(f'OOF validation {key.replace("_"," ")}')
    for b,r in zip(bars,results):plt.text(b.get_width()+.01,b.get_y()+.2,f'{r[key]:.4f}',fontsize=9)
    save(key)
plt.figure(figsize=(7,3.6));x=np.arange(6)
for i,key in enumerate(['precision','recall','f1']):plt.bar(x+(i-1)*.24,[r[key] for r in results],width=.24,label=key.title())
plt.xticks(x,names,rotation=22,ha='right');plt.ylim(0,1);plt.ylabel('OOF validation score (Approved positive)');plt.legend(ncol=3);save('precision_recall_f1')
fig,axes=plt.subplots(2,3,figsize=(8,4.8))
for ax,r in zip(axes.flat,results):
    cm=np.array(r['confusion_matrix']);ax.imshow(cm,cmap='Blues');ax.set_title(r['model'],fontsize=10)
    for i in range(2):
        for j in range(2):ax.text(j,i,str(cm[i,j]),ha='center',va='center',color='white' if cm[i,j]>cm.max()/2 else 'black')
    ax.set_xticks([0,1],['Reject','Approve']);ax.set_yticks([0,1],['Reject','Approve']);ax.set_xlabel('Predicted');ax.set_ylabel('Actual')
save('confusion_oof')
fig,axes=plt.subplots(1,2,figsize=(8,3.3))
for r in results:
    fpr,tpr,_=roc_curve(y,oof[r['model']]);axes[0].plot(fpr,tpr,label=f'{r["model"]} {r["roc_auc"]:.3f}',linewidth=1)
fpr,tpr,_=roc_curve(test.actual,test.approval_probability);axes[1].plot(fpr,tpr,label=f'CatBoost {final["roc_auc"]:.3f}')
for ax,title in zip(axes,['Training OOF curves','Saved final test curve (n=264)']):ax.plot([0,1],[0,1],'k--',lw=.6);ax.set(xlabel='False positive rate',ylabel='True positive rate',title=title);ax.legend(fontsize=7)
save('roc')
plt.figure(figsize=(4,3));cm=np.array(final['confusion_matrix']);plt.imshow(cm,cmap='Blues')
for i in range(2):
    for j in range(2):plt.text(j,i,str(cm[i,j]),ha='center',va='center',fontsize=15,color='white' if cm[i,j]>80 else 'black')
plt.xticks([0,1],['Rejected','Approved']);plt.yticks([0,1],['Rejected','Approved']);plt.xlabel('Predicted');plt.ylabel('Actual');save('confusion_test')
clf=predict._PIPELINE.named_steps['classifier']
imp=clf.get_feature_importance();order=np.argsort(imp)
plt.figure(figsize=(7,3.2));plt.barh(np.array(meta['feature_columns'])[order],imp[order],color='#157e75');plt.xlabel('CatBoost PredictionValuesChange importance (%)');save('importance')
p=oof.CatBoost.to_numpy();fpr,tpr,thresholds=roc_curve(y,p,drop_intermediate=False);valid=np.isfinite(thresholds)&(thresholds<=1)
plt.figure(figsize=(7,3.1));plt.plot(thresholds[valid],(tpr[valid]+1-fpr[valid])/2,label='Balanced accuracy');plt.plot(thresholds[valid],tpr[valid],label='Approval recall');plt.plot(thresholds[valid],1-fpr[valid],label='Rejection recall');plt.axvline(meta['threshold'],color='black',ls='--',label=f'Selected {meta["threshold"]:.4f}');plt.xlabel('Decision threshold');plt.ylabel('OOF score');plt.legend(fontsize=8);save('threshold')
def diagram(name,labels):
    fig,ax=plt.subplots(figsize=(7,2.2));ax.axis('off')
    for i,label in enumerate(labels):
        x=.02+i*.98/len(labels);w=.88/len(labels)
        ax.text(x+w/2,.5,label,ha='center',va='center',fontsize=9,bbox=dict(boxstyle='round,pad=.7',facecolor='#e7f1f0',edgecolor='#157e75'),transform=ax.transAxes)
        if i<len(labels)-1:ax.annotate('',xy=(x+.98/len(labels)-.015,.5),xytext=(x+w+.005,.5),arrowprops=dict(arrowstyle='->',color='#157e75'),xycoords='axes fraction')
    save(name)
diagram('architecture',['React browser\nHTTPS /api','FastAPI\nvalidation + units','Saved pipelines\nCatBoost + five','JSON results\nUI explanations'])
diagram('workflow',['Original training\n1,055 rows','5-fold OOF\n10 candidates','Model + cutoff\nselection','Final refit\nTest: 264 rows'])
diagram('preprocessing',['Nine raw fields\nexact schema','USD / INR lakh\nconvert once','Age <1: missing\nmedian + scale','Binary categories\none-hot encode'])
evidence=dict(validation=results,test=final,training_rows=len(train),test_rows=len(test),
    train_describe=clean.describe().round(5).to_dict(),low_age_training=int((train.age<1).sum()),
    importance=dict(zip(meta['feature_columns'],map(float,imp))),
    artifact_hashes={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (ROOT/'models').rglob('*.joblib')})
(ROOT/'documentation/report-evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
pd.DataFrame(results).drop(columns='confusion_matrix').to_csv(ROOT/'documentation/validation-metrics.csv',index=False)
print(json.dumps({'test':final,'validation_models':len(results),'figures':len(list(OUT.glob('*.png')))}))
