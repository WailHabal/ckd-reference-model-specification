"""Shared numerical engine for the exploratory clinical PNDT.
Fits sum(weight * Bernoulli log loss) + ||beta||^2/(2*C), unpenalized intercept.
Batch columns are separate outcomes, NOT joint/multitask estimation.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from scipy.special import expit
from sklearn.preprocessing import SplineTransformer, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning
from numba import njit
import warnings

def design_blocks(x, w, folds, kind, age=None, sex=None):
    blocks=[];active=w>0
    for f in range(5):
        tr=np.flatnonzero(active & (folds!=f));te=np.flatnonzero(active & (folds==f))
        if len(te)<2 or len(tr)<20:raise ValueError('Empty/undersized grouped fold')
        a=x[tr,None];b=x[te,None]
        if kind=='spline':
            st=SplineTransformer(n_knots=5,degree=3,knots='quantile',include_bias=False,extrapolation='constant')
            st.fit(a,sample_weight=w[tr]);a=st.transform(a);b=st.transform(b)
        if age is not None:
            a=np.column_stack([a,age[tr]]);b=np.column_stack([b,age[te]])
        sc=StandardScaler().fit(a,sample_weight=w[tr]);a=sc.transform(a);b=sc.transform(b)
        if sex is not None:
            a=np.column_stack([a,sex[tr]]);b=np.column_stack([b,sex[te]])
        a=np.ascontiguousarray(np.column_stack([np.ones(len(tr)),a]));b=np.ascontiguousarray(np.column_stack([np.ones(len(te)),b]))
        blocks.append((tr,te,a,b))
    return blocks

def predict_newton(a,b,Y,w,C=1.,tol=1e-10,maxiter=80):
    """Newton fitting of independent response columns; backtracking and strict residual check."""
    n,p=a.shape;k=Y.shape[1];sw=w.sum();pen=np.full(p,1/C);pen[0]=0
    target=(w[:,None]*Y).sum(axis=0)/sw
    if np.any((target<=0)|(target>=1)):raise ValueError('Single-class training outcome')
    coef=np.zeros((p,k));coef[0]=np.log(target/(1-target))
    products=np.ascontiguousarray((a[:,:,None]*a[:,None,:]).reshape(n,p*p))
    def loss(v):
        lp=a@v
        return (w[:,None]*(np.logaddexp(0,lp)-Y*lp)).sum(axis=0)+.5*(pen[:,None]*v*v).sum(axis=0)
    cur=loss(coef);res=np.inf
    for it in range(maxiter):
        lp=a@coef;pr=expit(lp)
        g=a.T@(w[:,None]*(pr-Y))+pen[:,None]*coef
        res=float(np.max(np.abs(g))/sw)
        if res<tol:break
        h=(w[:,None]*pr*(1-pr)).T@products
        h=h.reshape(k,p,p);diag=np.arange(p);h[:,diag,diag]+=pen
        step=np.linalg.solve(h,g.T[...,None])[...,0].T
        scale=1.
        for backtrack in range(32):
            trial=coef-scale*step;new=loss(trial)
            if np.all(new<=cur+1e-9):break
            scale*=.5
        else:raise RuntimeError('Newton backtracking failure')
        coef=trial;cur=new
    else:raise RuntimeError(f'Newton nonconvergence {res}')
    return expit(b@coef),coef,it+1,res

def predict_all(blocks,Y,w):
    out=np.full((len(Y),Y.shape[1]),np.nan);iters=0;maxres=0.;fits=0
    for tr,te,a,b in blocks:
        pr,coef,it,res=predict_newton(a,b,Y[tr],w[tr])
        out[te]=pr;iters=max(iters,it);maxres=max(maxres,res);fits+=Y.shape[1]
    return out,fits,iters,maxres

@njit(cache=True)
def auc_weighted(y,p,w):
    order=np.argsort(p);pos=0.;neg=0.
    for i in range(len(y)):
        if y[i]>0:pos+=w[i]
        else:neg+=w[i]
    if pos==0 or neg==0:return np.nan
    val=0.;cumneg=0.;a=0
    while a<len(order):
        b=a+1
        while b<len(order) and p[order[b]]==p[order[a]]:b+=1
        gp=0.;gn=0.
        for j in range(a,b):
            idx=order[j]
            if y[idx]>0:gp+=w[idx]
            else:gn+=w[idx]
        val+=gp*(cumneg+.5*gn);cumneg+=gn;a=b
    return val/(pos*neg)

def all_scores(Y,P,w):
    a=w>0;y=Y[a];p=P[a];ww=w[a];sw=ww.sum()
    if not np.isfinite(p).all():raise ValueError('Invalid held-out predictions')
    auc=np.array([auc_weighted(y[:,j],p[:,j],ww) for j in range(y.shape[1])])
    bri=((p-y)**2*ww[:,None]).sum(axis=0)/sw
    pp=np.clip(p,np.finfo(float).eps,1-np.finfo(float).eps)
    ll=(-(y*np.log(pp)+(1-y)*np.log1p(-pp))*ww[:,None]).sum(axis=0)/sw
    return np.column_stack([auc,bri,ll])

def wcov(x,y,w):
    sw=w.sum();xx=x-np.dot(w,x)/sw;yy=y-np.dot(w,y)/sw
    return float(np.dot(w*xx,yy)/sw)
