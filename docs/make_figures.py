"""Ocean Sentinel - figure generator. All values come from models/artifacts/*/training_report.json
(committed in the repo) or from re-running the saved communication models on the seeded simulator."""
import json, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':130,'savefig.bbox':'tight'})
NAVY,TEAL,GOLD,RED,GREY='#0B2545','#13A89E','#F2A541','#D1495B','#8D99AE'
F='figures/'
def save(n): plt.savefig(F+n+'.png',dpi=200); plt.close()

# ---------------- CV ----------------
cm=np.array([[1053,144,3,0],[87,870,243,0],[2,431,753,14],[0,0,0,1200]])
cls=['B1','B2','B3','B4']
fig,ax=plt.subplots(1,2,figsize=(10,4.3))
for a,(m,t,fmt) in zip(ax,[(cm,'Counts','d'),(cm/cm.sum(1,keepdims=True),'Row-normalised (recall)','.2f')]):
    im=a.imshow(m,cmap='Blues'); a.set_xticks(range(4),cls); a.set_yticks(range(4),cls)
    a.set_xlabel('Predicted'); a.set_ylabel('Actual'); a.set_title(t)
    for i in range(4):
        for j in range(4):
            v=m[i,j]; a.text(j,i,format(v,fmt),ha='center',va='center',color='white' if v>m.max()*0.55 else NAVY,fontsize=11,fontweight='bold')
    for s in a.spines.values(): s.set_visible(False)
plt.suptitle('MobileNetV2 sea-state classifier - test set (n = 4,800)',fontweight='bold'); plt.tight_layout(); save('fig_cv_confusion')

P=cm.diagonal()/cm.sum(0); R=cm.diagonal()/cm.sum(1); F1=2*P*R/(P+R)
pc={'precision':P.round(4).tolist(),'recall':R.round(4).tolist(),'f1':F1.round(4).tolist()}
json.dump(pc,open('cv_per_class.json','w'))
x=np.arange(4); w=.26
fig,a=plt.subplots(figsize=(7.5,4)); 
for k,(n,v,c) in enumerate([('Precision',P,NAVY),('Recall',R,TEAL),('F1',F1,GOLD)]):
    b=a.bar(x+(k-1)*w,v,w,label=n,color=c)
    for r in b: a.text(r.get_x()+r.get_width()/2,r.get_height()+.01,f'{r.get_height():.2f}',ha='center',fontsize=8)
a.set_xticks(x,['Beaufort 1','Beaufort 2','Beaufort 3','Beaufort 4']); a.set_ylim(0,1.12); a.legend(ncol=3,frameon=False,loc='upper left'); a.set_title('Per-class precision / recall / F1 (derived from the saved confusion matrix)',fontweight='bold',fontsize=10)
save('fig_cv_per_class')

ep=np.arange(1,11)
tl=[0.08513,0.02643,0.01750,0.01493,0.01125,0.01012,0.00815,0.00731,0.00682,0.00612]
va=[82.13,85.00,86.63,86.77,85.20,83.48,84.67,85.89,85.86,88.04]
fig,ax=plt.subplots(1,2,figsize=(10,3.8))
ax[0].plot(ep,tl,'-o',color=NAVY); ax[0].set_title('Training loss (CE + 0.15 ordinal)'); ax[0].set_xlabel('Epoch'); ax[0].set_yscale('log')
ax[1].plot(ep,va,'-o',color=TEAL); ax[1].axhline(80.75,ls='--',color=RED,lw=1); ax[1].text(1.1,80.95,'final test accuracy 80.75%',color=RED,fontsize=8)
ax[1].scatter([10],[88.04],s=90,color=GOLD,zorder=5); ax[1].set_ylim(78,90); ax[1].set_title('Validation accuracy (%)'); ax[1].set_xlabel('Epoch')
for a in ax: a.set_xticks(ep)
plt.tight_layout(); save('fig_cv_curves')

# boundary errors
fig,a=plt.subplots(figsize=(6.5,3.6))
pairs=['B1→B2','B2→B1','B2→B3','B3→B2','B3→B4','B4→B3']; vals=[144,87,243,431,14,0]
a.barh(pairs[::-1],vals[::-1],color=[GREY,GREY,GOLD,RED,GREY,GREY][::-1])
for i,v in enumerate(vals[::-1]): a.text(v+5,i,str(v),va='center',fontsize=9)
a.set_title('Adjacent-class errors: the B2↔B3 boundary dominates',fontweight='bold',fontsize=10); a.set_xlabel('Misclassified test images'); save('fig_cv_boundary')

# ---------------- COMM (reproduced) ----------------
c=json.load(open('/home/claude/comm_curves.json'))
fig,ax=plt.subplots(1,2,figsize=(9,3.9))
for k,(lab,col) in {'test_rf':('Random Forest (selected)',TEAL),'test_if':('Isolation Forest',GOLD)}.items():
    ax[0].plot(c[k]['fpr'],c[k]['tpr'],color=col,label=f"{lab}  AUC={c[k]['auc']:.4f}")
    ax[1].plot(c[k]['rec'],c[k]['prec'],color=col,label=lab)
ax[0].plot([0,1],[0,1],'--',color=GREY,lw=1); ax[0].set_title('ROC - test (n = 3,000)'); ax[0].set_xlabel('FPR'); ax[0].set_ylabel('TPR'); ax[0].legend(frameon=False,fontsize=8,loc='lower right')
ax[1].set_title('Precision-Recall - test'); ax[1].set_xlabel('Recall'); ax[1].set_ylabel('Precision'); ax[1].set_ylim(0,1.05); ax[1].legend(frameon=False,fontsize=8,loc='lower left')
imp=json.load(open('comm_importance.json')) if False else None
save('fig_comm_curves')

def cmfig(cms,titles,name,suptitle,labels=('Normal','Anomaly'),size=None):
    n=len(cms); fig,ax=plt.subplots(1,n,figsize=size or (4.2*n,3.8))
    ax=np.atleast_1d(ax)
    for a,m,t in zip(ax,cms,titles):
        m=np.array(m); a.imshow(m,cmap='Blues',norm=matplotlib.colors.PowerNorm(0.35))
        a.set_xticks([0,1],labels); a.set_yticks([0,1],labels); a.set_title(t,fontsize=10); a.set_xlabel('Predicted'); a.set_ylabel('Actual')
        for i in range(2):
            for j in range(2): a.text(j,i,f'{m[i,j]:,}',ha='center',va='center',fontsize=12,fontweight='bold',color='white' if m[i,j]>m.max()*.4 else NAVY)
        for s in a.spines.values(): s.set_visible(False)
    plt.suptitle(suptitle,fontweight='bold'); plt.tight_layout(); save(name)
cmfig([c['test_rf']['cm'],c['test_if']['cm']],['Random Forest (deployed)','Isolation Forest'],'fig_comm_confusion','Communication AI - test confusion matrices (regenerated from saved models)')

imp={'latency_ms':0.2022,'packet_loss_pct':0.3538,'signal_strength_dbm':0.1037,'dropout_duration_s':0.0122,'reliability_score':0.2733,'rolling_dropout_rate':0.0051,'message_interval_s':0.0133,'message_interval_deviation_s':0.0364}
fig,a=plt.subplots(figsize=(6.5,3.6)); ks=sorted(imp,key=imp.get)
a.barh(ks,[imp[k] for k in ks],color=TEAL); a.set_title('Random Forest feature importance (Gini)',fontweight='bold',fontsize=10); save('fig_comm_importance')

# ---------------- WAVE (counts derived exactly from reported P/R and anomaly counts) ----------------
def derive(n,pos,prec,rec):
    tp=round(rec*pos); pp=round(tp/prec); fp=pp-tp; fn=pos-tp; tn=n-tp-fp-fn; return [[tn,fp],[fn,tp]]
w_if_test=derive(1887,68,0.06299212598425197,0.11764705882352941)
w_if_val=derive(1886,58,0.05263157894736842,0.08620689655172414)
json.dump({'wave_if_test':w_if_test,'wave_if_val':w_if_val},open('wave_derived_cm.json','w'))
cmfig([w_if_val,w_if_test],['Validation (n = 1,886)','Test (n = 1,887)'],'fig_wave_confusion','Wave AI - Isolation Forest confusion matrices (derived from report precision/recall + label counts)')

def metric_bars(data,title,name,models):
    labs=['Precision','Recall','F1','ROC-AUC']; fig,ax=plt.subplots(1,2,figsize=(10.5,3.8),sharey=True)
    for a,split in zip(ax,['validation','test']):
        x=np.arange(4); w=.8/len(models)
        for k,(m,col) in enumerate(models):
            v=[data[m][split][q] for q in ['precision','recall','f1','roc_auc']]
            b=a.bar(x+(k-(len(models)-1)/2)*w,v,w,label=m.replace('_',' ').title(),color=col)
            for r in b: a.text(r.get_x()+r.get_width()/2,r.get_height()+.015,f'{r.get_height():.2f}',ha='center',fontsize=7.5)
        a.set_xticks(x,labs); a.set_ylim(0,1.12); a.set_title(split.capitalize())
    ax[0].legend(frameon=False,fontsize=8); plt.suptitle(title,fontweight='bold'); plt.tight_layout(); save(name)
wave=json.load(open('/home/claude/Ocean-Sentinel-FINAL/models/artifacts/wave/20260914-005653/training_report.json'))
geo=json.load(open('/home/claude/Ocean-Sentinel-FINAL/models/artifacts/geomagnetic/20260914-050403/training_report.json'))
metric_bars(wave['model_comparison'],'Wave AI - model comparison (saved run 20260914-005653)','fig_wave_metrics',[('isolation_forest',NAVY),('lstm_autoencoder',GOLD)])
metric_bars(geo['model_comparison'],'Geomagnetic AI - model comparison (saved run 20260914-050403)','fig_geo_metrics',[('isolation_forest',NAVY),('one_class_svm',TEAL)])

# ---------------- Geo audit ----------------
fig,ax=plt.subplots(1,2,figsize=(10.5,3.6))
ax[0].barh(['Expected 1-min\ntimestamps','Usable XYZF\nobservations','Rows after feature\nengineering + Kp join','Invalid'],[525600,519561,476956,6039],color=[GREY,TEAL,NAVY,RED])
for i,v in enumerate([525600,519561,476956,6039]): ax[0].text(v+6000,i,f'{v:,}',va='center',fontsize=9)
ax[0].set_xlim(0,640000); ax[0].set_title('BOU 2023 data audit',fontweight='bold',fontsize=10); ax[0].invert_yaxis()
ax[1].bar(['Train','Validation','Test'],[333869,71543,71544],color=[NAVY,TEAL,GOLD])
for i,v in enumerate([333869,71543,71544]): ax[1].text(i,v+6000,f'{v:,}',ha='center',fontsize=9)
ax[1].set_title('Chronological 70/15/15 split (476,956 rows)',fontweight='bold',fontsize=10); plt.tight_layout(); save('fig_geo_data')

# ---------------- Dataset sizes overview ----------------
fig,a=plt.subplots(figsize=(9,3.8))
names=['Wave (NDBC 46042)','Geomagnetic (BOU 2023)','Communication (simulated)','Sea-state CV (MU-SSiD)']
tr=[8803,333869,13997,72000]; va_=[1886,71543,2999,24000]; te=[1887,71544,3000,4800]
tot=np.array([sum(z) for z in zip(tr,va_,te)],float)
a.barh(names,np.array(tr)/tot*100,color=NAVY,label='Train'); a.barh(names,np.array(va_)/tot*100,left=np.array(tr)/tot*100,color=TEAL,label='Validation'); a.barh(names,np.array(te)/tot*100,left=(np.array(tr)+np.array(va_))/tot*100,color=GOLD,label='Test')
for i,t in enumerate(tot): a.text(101,i,f'n = {int(t):,}',va='center',fontsize=9)
a.set_xlim(0,125); a.set_xlabel('% of samples'); a.invert_yaxis(); a.legend(ncol=3,frameon=False,loc='upper center',bbox_to_anchor=(.45,1.18)); save('fig_data_splits')

# ---------------- Fusion weights + risk mapping ----------------
fig,ax=plt.subplots(1,2,figsize=(10.5,3.8))
ax[0].bar(['Wave','Geomagnetic','Communication','CV'],[.35,.20,.20,.25],color=[NAVY,GOLD,RED,TEAL]); ax[0].set_title('Base fusion weights',fontweight='bold',fontsize=10)
for i,v in enumerate([.35,.20,.20,.25]): ax[0].text(i,v+.008,f'{v:.2f}',ha='center')
tiers=[('SAFE',0,.2,'#2E9E6B'),('LOW',.2,.4,'#8BC34A'),('MODERATE',.4,.6,GOLD),('HIGH',.6,.8,'#E8743B'),('CRITICAL',.8,1,RED)]
for n,lo,hi,col in tiers: ax[1].barh(0,hi-lo,left=lo,color=col); ax[1].text((lo+hi)/2,0,n,ha='center',va='center',color='white',fontsize=8,fontweight='bold')
ax[1].set_xlim(0,1); ax[1].set_yticks([]); ax[1].set_title('Risk-score → tier thresholds',fontweight='bold',fontsize=10); ax[1].spines['left'].set_visible(False); ax[1].set_xlabel('Fused risk score')
plt.tight_layout(); save('fig_fusion_weights')

# ---------------- Reported vs repo mismatch ----------------
fig,ax=plt.subplots(1,3,figsize=(12.5,3.6))
ax[0].bar(['Pasted notes','Saved report'],[2962,12576],color=[GREY,NAVY]); ax[0].set_title('Wave rows',fontsize=10,fontweight='bold')
ax[1].bar(['Pasted notes','Saved report'],[996,19996],color=[GREY,TEAL]); ax[1].set_title('Communication events',fontsize=10,fontweight='bold')
ax[2].bar(['Pasted notes','Saved report'],[26.32,6.30],color=[GREY,RED]); ax[2].set_title('Wave IF test precision (%)',fontsize=10,fontweight='bold')
for a in ax:
    for r in a.patches: a.text(r.get_x()+r.get_width()/2,r.get_height()*1.01,f'{r.get_height():,.4g}',ha='center',fontsize=9)
plt.tight_layout(); save('fig_mismatch')
print('figures ok')
