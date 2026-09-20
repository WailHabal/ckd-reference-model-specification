#!/usr/bin/env python3
"""Deterministic replay of three production tasks to an isolated private directory."""
from pathlib import Path
import json,importlib.util
import numpy as np
R=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('experiment',R/'code/run_experiment.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.initialise()
m.ROOT=R/'private/replay_check';(m.ROOT/'private/predictions').mkdir(parents=True,exist_ok=True)
checks=[]
for task in [('spline5',0.0,0),('spline8',0.4,0),('xgb',0.8,0)]:
    name,now=m.one(task);old=json.loads((R/'results/replicates'/f'{name}.json').read_text())
    np1=np.load(R/'private/predictions'/f'{name}.npz');np2=np.load(m.ROOT/'private/predictions'/f'{name}.npz')
    for k in ['y','pred','fold','prob','w']:assert np.array_equal(np1[k],np2[k]),(name,k)
    for k in ['performance','contrasts','R45_gate','R45_W_gate']:assert old[k]==now[k],(name,k)
    checks.append({'task':name,'predictions_and_all_intervals_identical':True})
o={'status':'PASS','replayed_outcomes':len(checks),'additional_verification_model_fits':len(checks)*35,'included_in_scientific_denominators':False,'checks':checks}
(R/'logs/deterministic_replay.json').write_text(json.dumps(o,indent=2)+'\n');print(json.dumps(o,indent=2))
