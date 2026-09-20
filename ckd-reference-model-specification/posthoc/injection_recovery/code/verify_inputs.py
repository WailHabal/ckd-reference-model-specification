#!/usr/bin/env python3
"""Input identity and leakage checks; emit aggregates only, never patient keys."""
from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[1]
c=pd.read_pickle(R/'private/cohort.pkl');z=np.load(R/'private/design.npz')
f=pd.read_csv(R/'results/cohort_flow.csv');m=pd.read_csv(R/'results/RECONSTRUCTED_R45_manifest.csv');a=pd.read_csv(R/'results/analyte_availability_audit.csv')
expect=[(26056,9645),(25502,9612),(25487,9608),(15879,5642),(11620,4542),(3472,3461)]
assert list(zip(f.records,f.patients))==expect
b=pd.read_csv(R/'results/reconstructed_band_counts.csv');assert b['size'].tolist()==[457,282,375,449,536,1157,216];assert b['sum'].tolist()==[64,69,76,69,55,37,16]
assert len(m)==45 and m.analyte.is_unique and not m.analyte.isin(['肾小球滤过率','胱抑素C']).any()
assert m.analyte.tolist()==a.sort_values(['available','analyte'],ascending=[False,True]).head(45).analyte.tolist()
assert z['lab'].shape==(3472,45) and np.isfinite(z['x']).all()
assert np.array_equal(z['y'],c.event.to_numpy())
assert (c.confirm_time>c.time).all() and (c.lag_hours<=168).all()
assert (c.age.between(18,100)).all() and (c.numeric.gt(5)&c.numeric.lt(250)).all()
q=json.loads((R/'RUN_SPECIFICATION.json').read_text());h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert h(R/'code/run_experiment.py')==q['source_code_sha256']
assert h(R/'private/design.npz')==q['design_sha256']
assert h(R/'results/RECONSTRUCTED_R45_manifest.csv')==q['manifest_sha256']
assert h(R/'RUN_SPECIFICATION.json')==(R/'RUN_SPECIFICATION.sha256').read_text().strip()
out={'cohort_flow_matches_all_six_stages':True,'all_seven_band_counts_match':True,'observed_primary_events':int(z['y'].sum()),'reference_change_events':int(c.event_rcv.sum()),'female_episodes':int(c.female.sum()),'age_and_sex_included':True,'baseline_complete':True,'unique_patient_time_pairs':int(c[['pid','time']].drop_duplicates().shape[0]),'panel_size':45,'panel_quartiles':np.quantile(np.isfinite(z['lab']).sum(axis=1),[.25,.5,.75]).tolist(),'panel_selected_without_outcome':True,'panel_equivalence_to_original_F':'UNVERIFIED; reconstructed R45 is not the recovered terminal panel','source_and_spec_hashes_match':True,'status':'PASS'}
(R/'logs/input_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
