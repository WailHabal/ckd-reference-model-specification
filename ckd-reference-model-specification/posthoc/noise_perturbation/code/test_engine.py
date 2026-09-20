from pndt_core import *
from sklearn.metrics import roc_auc_score,brier_score_loss,log_loss
import json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
rng=np.random.default_rng(773917);n=3472;x=rng.normal(4.38,.45,n);age=rng.normal(65,12,n);sex=rng.binomial(1,.35,n)
w=rng.poisson(1,n).astype(float);folds=np.arange(n)%5
Y=np.column_stack([rng.binomial(1,expit(-2+.6*(x-4.3)**2+.02*(age-65)),n) for j in range(4)])
checks=[];mx=0;coefdiff=0;mdiff=0
for kind in ['linear','spline']:
 blocks=design_blocks(x,w,folds,kind)
 tr,te,a,b=blocks[0]
 pr,coef,it,res=predict_newton(a,b,Y[tr],w[tr])
 for j in range(4):
  sk=LogisticRegression(C=1,solver='lbfgs',tol=1e-11,max_iter=10000).fit(a[:,1:],Y[tr,j],sample_weight=w[tr])
  sp=sk.predict_proba(b[:,1:])[:,1]
  diff=float(np.max(abs(sp-pr[:,j])));mx=max(mx,diff)
  checks.append({'model':kind,'response':j,'max_prediction_difference_vs_sklearn':diff,'newton_mean_gradient_max':res})
 P,_,_,_=predict_all(blocks,Y,w);ms=all_scores(Y,P,w);active=w>0
 for j in range(4):
  vals=[roc_auc_score(Y[active,j],P[active,j],sample_weight=w[active]),brier_score_loss(Y[active,j],P[active,j],sample_weight=w[active]),log_loss(Y[active,j],P[active,j],sample_weight=w[active],labels=[0,1])]
  mdiff=max(mdiff,float(np.max(abs(ms[j]-vals))))
 t=time.perf_counter()
 for _ in range(20):
  blocks=design_blocks(x,w,folds,kind);P,fits,_,_=predict_all(blocks,Y,w);ms=all_scores(Y,P,w)
 sec=(time.perf_counter()-t)/20
 print(kind,'20 fits, preprocessing and metrics seconds',sec,flush=True)
checks.append({'metric_max_difference_vs_sklearn':mdiff});checks.append({'max_prediction_difference':mx,'status':'PASS' if mx<2e-6 and mdiff<1e-10 else 'FAIL'})
(root/'tests/engine_validation.json').write_text(json.dumps(checks,indent=2))
print(checks[-1])
assert mx<2e-6 and mdiff<1e-10
