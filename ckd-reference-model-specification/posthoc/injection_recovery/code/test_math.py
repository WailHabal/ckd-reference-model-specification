from pathlib import Path
import numpy as np,json
from sklearn.metrics import roc_auc_score,brier_score_loss,log_loss
import run_experiment as r
rng=np.random.default_rng(32718);errs=[]
for n in [23,72]:
 g=np.repeat(np.arange(n//2),2)[:n] if n%2==0 else np.r_[np.arange(n-2),n-2,n-2]
 y=rng.integers(0,2,len(g));p=np.clip(np.round(rng.uniform(.05,.95,(len(g),3)),1),.01,.99);p[:,2]=.5
 nboot=75;rs=827381
 aa,bb,ll=r.bootstrap_metrics(y,p,g,nboot,rs);ng=g.max()+1;cs=np.random.default_rng(rs).multinomial(ng,np.full(ng,1/ng),size=nboot)
 for k in range(nboot):
  w=cs[k,g]
  if np.sum(w*y)==0 or np.sum(w*(1-y))==0:continue
  for j in range(3):
   errs.append(abs(aa[k,j]-roc_auc_score(y,p[:,j],sample_weight=w)))
   errs.append(abs(bb[k,j]-brier_score_loss(y,p[:,j],sample_weight=w)))
   errs.append(abs(ll[k,j]-log_loss(y,p[:,j],sample_weight=w)))
assert max(errs)<1e-12
out={'comparisons':len(errs),'max_error_vs_sklearn':float(max(errs)),'ties_and_clusters_checked':True,'status':'PASS'}
print(out);r.dump(out,r.ROOT/'logs/numerical_unit_checks.json')
