import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
NAVY,TEAL,GOLD,RED,GREY,INK='#0B2545','#13A89E','#F2A541','#D1495B','#8D99AE','#16213E'
def box(a,x,y,w,h,t,fc,tc='white',fs=9,ec=None,bold=True):
    a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.02,rounding_size=0.12',fc=fc,ec=ec or fc,lw=1.2))
    a.text(x+w/2,y+h/2,t,ha='center',va='center',color=tc,fontsize=fs,fontweight='bold' if bold else 'normal',linespacing=1.25)
def arr(a,x1,y1,x2,y2,c=GREY,st='-|>',ls='-'):
    a.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle=st,mutation_scale=12,color=c,lw=1.4,linestyle=ls))
# ---------- System architecture ----------
fig,a=plt.subplots(figsize=(13,7.6)); a.set_xlim(0,13); a.set_ylim(0,7.6); a.axis('off')
a.text(6.5,7.3,'Ocean Sentinel - system architecture',ha='center',fontsize=15,fontweight='bold',color=NAVY)
# tiers
for x,t in [(0.2,'DATA & SENSING'),(3.55,'AI ENGINES (FastAPI /predict)'),(7.55,'FUSION & DECISION'),(10.45,'OPERATIONS')]:
    a.text(x,6.75,t,fontsize=8.5,color=GREY,fontweight='bold')
src=[('NOAA NDBC 46042\nwave + met buoy',NAVY),('INTERMAGNET BOU\n1-min XYZF + Kp',GOLD),('Comm. simulator\n(synthetic, labelled)',RED),('MU-SSiD sea images\n100,800 · 4 classes',TEAL)]
eng=[('Wave AI\nIsolation Forest\n(LSTM-AE comparison)',NAVY),('Geomagnetic AI\nOne-Class SVM\n(+ Isolation Forest)',GOLD),('Communication AI\nRandom Forest\n(+ Isolation Forest)',RED),('Computer Vision\nMobileNetV2 + Grad-CAM\n+ OOD detector',TEAL)]
ys=[5.3,4.0,2.7,1.4]
for (t,c),(e,ec),y in zip(src,eng,ys):
    box(a,0.2,y,2.7,1.0,t,c,fs=9); box(a,3.55,y,3.2,1.0,e,ec,fs=9); arr(a,2.9,y+.5,3.55,y+.5); arr(a,6.75,y+.5,7.55,3.6,c=ec)
box(a,7.55,2.2,2.6,2.8,'Weighted-Confidence\nFusion Engine\n\nrisk = Σ wᵢ·cᵢ·rᵢ / Σ wᵢ·cᵢ\n\nSHAP · Grad-CAM\nexplanations',INK,fs=9)
box(a,7.55,5.3,2.6,1.0,'ESP32 edge node\nMPU-6050 + QMC/HMC5883L',GREY,fs=8.5); arr(a,8.85,5.3,8.85,5.0,c=GREY)
box(a,10.45,4.4,2.5,1.4,'PostgreSQL\nSQLAlchemy · Alembic\nfusion + telemetry log',NAVY,fs=8.5)
box(a,10.45,2.7,2.5,1.4,'React 19 dashboard\nThe Watch · Mission Control\nFusion · Sentinel Log',TEAL,fs=8.5)
box(a,10.45,1.1,2.5,1.3,'Alert command\nSAFE / WARN / CRITICAL\n→ LEDs + buzzer',RED,fs=8.5)
arr(a,10.15,3.9,10.45,5.0); arr(a,10.15,3.6,10.45,3.4); arr(a,10.15,3.0,10.45,1.8)
a.text(6.5,0.45,'Fusion base weights: wave 0.35 · geomagnetic 0.20 · communication 0.20 · CV 0.25   |   5 risk tiers: SAFE < 0.2 < LOW < 0.4 < MODERATE < 0.6 < HIGH < 0.8 < CRITICAL',ha='center',fontsize=8.5,color=INK)
plt.savefig('figures/fig_architecture.png',dpi=200,bbox_inches='tight'); plt.close()
# ---------- Methodology pipeline ----------
fig,a=plt.subplots(figsize=(13,4.6)); a.set_xlim(0,13); a.set_ylim(0,4.6); a.axis('off')
a.text(6.5,4.3,'Leakage-controlled training methodology (shared by all four engines)',ha='center',fontsize=14,fontweight='bold',color=NAVY)
steps=[('1  Ingest\nreal / simulated\ndata',NAVY),('2  Clean + feature\nengineering\n(rolling stats, rates)',NAVY),('3  Chronological\n70 / 15 / 15 split\n(CV: fixed splits)',TEAL),('4  Fit scaler\non TRAIN only',TEAL),('5  Train candidate\nmodels\n(seed = 42)',GOLD),('6  Select model +\nthreshold on\nVALIDATION only',GOLD),('7  Freeze, then\nsingle TEST\nevaluation',RED),('8  Registry\nversion + metadata\n+ report JSON',INK)]
w=1.42
for i,(t,c) in enumerate(steps):
    x=0.2+i*1.6; box(a,x,1.9,w,1.5,t,c,fs=8.2)
    if i<7: arr(a,x+w,2.65,x+1.6,2.65)
box(a,0.2,0.35,12.6,1.0,'Ground truth: Wave = rolling z-score ≥ 3 statistical proxy · Geomagnetic = Kp ≥ 5 (Kp excluded from features) · Communication = exact simulator injection log · CV = MU-SSiD Beaufort labels',INK,fs=9,bold=False)
plt.savefig('figures/fig_methodology.png',dpi=200,bbox_inches='tight'); plt.close()
# ---------- Fusion dataflow ----------
fig,a=plt.subplots(figsize=(12,4.4)); a.set_xlim(0,12); a.set_ylim(0,4.4); a.axis('off')
a.text(6,4.1,'Fusion: per-module normalisation → confidence-weighted aggregation → tier',ha='center',fontsize=13,fontweight='bold',color=NAVY)
mods=[('Wave\nσ(5·score)',NAVY),('Geomagnetic\nnormal .15 · warn .55 · crit .90',GOLD),('Communication\nfailure probability',RED),('CV\nB1 .10 · B2 .30 · B3 .60 · B4 .85',TEAL)]
for i,(t,c) in enumerate(mods): box(a,0.2,3.0-i*0.85,3.6,0.72,t,c,fs=8.3); arr(a,3.8,3.36-i*0.85,4.9,1.9)
box(a,4.9,1.1,2.8,1.6,'Confidence-weighted mean\neffective wᵢ = base wᵢ × cᵢ\nunavailable modules dropped,\nweights renormalised',INK,fs=8.5)
arr(a,7.7,1.9,8.5,1.9); box(a,8.5,1.35,1.5,1.1,'Risk score\n0 - 1',GREY,fs=9); arr(a,10,1.9,10.5,1.9)
box(a,10.5,0.5,1.35,2.8,'SAFE\nLOW\nMODERATE\nHIGH\nCRITICAL',RED,fs=9)
plt.savefig('figures/fig_fusion_flow.png',dpi=200,bbox_inches='tight'); plt.close()
print('ok')
