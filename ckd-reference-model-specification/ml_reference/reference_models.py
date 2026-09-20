"""Specification-level reference models for the CKD comparator study.

This file is NOT the unrecovered terminal empirical F implementation.
It encodes the published learner settings for reproducibility checks and
synthetic examples. Exact empirical refitting additionally requires the
terminal panel manifest and preprocessing specification.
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
    # Minimal all-continuous reference implementation. In the manuscript,
    # sex is left unscaled and training-fold preprocessing is used.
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
