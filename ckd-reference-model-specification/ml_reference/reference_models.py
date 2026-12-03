"""Illustrative model-family implementations for the CKD comparator study.

These utilities are not the original empirical fitting scripts and cannot
reproduce archived patient-level predictions. The original S/B/F terminal
code and F feature manifest were recovered and audited in October 2026, but
the restricted prediction inputs are not distributed in this repository.
The example spline pipeline below is intentionally not the empirical S
pipeline; it transforms every input column, not eGFR alone.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, SplineTransformer
from xgboost import XGBClassifier

LOGISTIC = dict(C=1.0, solver='lbfgs', tol=1e-6, max_iter=5000)
XGB = dict(
    objective='binary:logistic', eval_metric='logloss', n_estimators=350,
    max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
    reg_lambda=2.0, reg_alpha=0.0, min_child_weight=5,
    tree_method='hist', max_bin=256, n_jobs=1,
)

def linear_logistic():
    return Pipeline([
        ('impute', SimpleImputer(strategy='median')),
        ('scale', StandardScaler()),
        ('model', LogisticRegression(**LOGISTIC)),
    ])

def spline_logistic(eGFR_col=0):
    # Illustrative all-column spline model, not the empirical S estimator.
    # The eGFR_col argument is retained for compatibility but is not used;
    # this example splines every column and should not reproduce S results.
    spline = SplineTransformer(n_knots=5, degree=3, include_bias=False,
                               knots='quantile', extrapolation='constant')
    return Pipeline([
        ('impute', SimpleImputer(strategy='median')),
        ('spline', spline),
        ('scale', StandardScaler()),
        ('model', LogisticRegression(**LOGISTIC)),
    ])

def xgboost_model(random_state=1):
    return XGBClassifier(random_state=random_state, **XGB)
