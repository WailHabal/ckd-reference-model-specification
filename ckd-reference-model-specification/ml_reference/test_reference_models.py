import numpy as np
from reference_models import linear_logistic, spline_logistic, xgboost_model

rng=np.random.default_rng(123)
X=rng.normal(size=(120,3))
y=(X[:,0]**2 + 0.3*X[:,1] + rng.normal(size=120) > 0.7).astype(int)
for make in (linear_logistic, spline_logistic):
    m=make(); m.fit(X,y); p=m.predict_proba(X)[:,1]
    assert np.isfinite(p).all() and ((p>=0)&(p<=1)).all()
m=xgboost_model(123); m.fit(X,y); p=m.predict_proba(X)[:,1]
assert np.isfinite(p).all() and ((p>=0)&(p<=1)).all()
print('PASS')
