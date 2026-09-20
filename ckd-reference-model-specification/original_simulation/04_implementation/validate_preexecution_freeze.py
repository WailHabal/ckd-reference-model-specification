from __future__ import annotations
import hashlib,json,re,subprocess
from pathlib import Path
import yaml
from docx import Document

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def verify_manifest(pk,manifest):
    rows=[]; ok=True
    for line in manifest.read_text().splitlines():
        if not line.strip(): continue
        digest,rel=line.split(None,1); rel=rel.strip(); p=pk/rel
        actual=sha(p) if p.exists() else None; passed=(actual==digest); ok &= passed
        rows.append({"path":rel,"expected":digest,"actual":actual,"pass":passed})
    return ok,rows

def main(package):
    pk=Path(package)
    checks={}; details={}
    model=yaml.safe_load((pk/'03_protocol/model_definitions.yaml').read_text())
    scenario=yaml.safe_load((pk/'03_protocol/scenario_grid.yaml').read_text())
    cal=yaml.safe_load((pk/'03_protocol/anchor_calibration.yaml').read_text())
    decision=yaml.safe_load((pk/'03_protocol/decision_rules.yaml').read_text())
    figs=yaml.safe_load((pk/'03_protocol/figure_specifications.yaml').read_text())
    checks['eight_arms']=len(model['arms'])==8 and {a['id'] for a in model['arms']}=={'L','A0','A1','A2','X0','X1','X2','O'}
    checks['quantile_knots']=model['spline_implementation']['n_knots']==5 and model['spline_implementation']['knots']=='quantile'
    checks['xgboost_hyperparameters']=all(model['xgboost'].get(k)==v for k,v in {'n_estimators':350,'max_depth':3,'learning_rate':0.05,'min_child_weight':5.0,'tree_method':'hist','max_bin':256}.items())
    checks['primary_identification']=scenario['primary_mechanistic']['fixed']['rho_P']==0.0 and scenario['primary_mechanistic']['fixed']['rho_ZS']==0.0
    checks['anchor_objective_frozen']=cal['hard_acceptance']['normalized_objective_rms_max']==1.0
    checks['decision_gate']=decision['study_gate']['worthwhileness_threshold']==0.02 and decision['study_gate']['bootstrap_replicates']==2000
    checks['planned_figures']=len(figs['figures'])==8
    test_code=int((pk/'07_validation/pytest_exit_code.txt').read_text().strip()) if (pk/'07_validation/pytest_exit_code.txt').exists() else None
    checks['automated_tests']=test_code==0
    anchor=json.loads((pk/'05_anchor/empirical_anchor_parameters_v1.1.0.json').read_text())
    checks['anchor_accepted']=anchor['status']=='ACCEPTED' and anchor['hard_acceptance']['pass']
    seed=json.loads((pk/'06_seeds/final_seed_registry_v1.1.0.json').read_text())
    checks['final_seeds_frozen_unused']=seed['status']=='FROZEN; UNUSED' and seed['final_scientific_seeds_used'] is False
    checks['final_scientific_results_absent']=not (pk/'08_results').exists()
    # Human/machine equivalence text anchors.
    doc=Document(pk/'03_protocol/Comparator_Simulation_PreExecution_Frozen_Protocol_v1_1_0.docx')
    text='\n'.join(p.text for p in doc.paragraphs)
    anchors=['five quantile knots','350 trees','rho_P = 0','rho_ZS = 0','0.020','1,000 replicates','eight model arms','2,000 patient-cluster bootstrap','final scientific seeds remain unused']
    missing=[x for x in anchors if x not in text]
    checks['human_machine_key_equivalence']=not missing; details['missing_human_anchors']=missing
    pre_ok,pre_rows=verify_manifest(pk,pk/'07_validation/PRE_CALIBRATION_PROTOCOL_AND_CODE_MANIFEST.sha256')
    # seed_registry is prospectively allowed to change after anchor; exclude it from strict pre-manifest check.
    changed=[r for r in pre_rows if not r['pass'] and r['path']!='03_protocol/seed_registry.json']
    checks['precalibration_files_unchanged_except_seed_commitment']=not changed
    details['precalibration_manifest_rows']=pre_rows
    result={'package_version':'1.1.0','status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,'details':details}
    out=pk/'07_validation/preexecution_validation_v1.1.0.json'; out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2)); raise SystemExit(0 if result['status']=='PASS' else 2)
if __name__=='__main__':
 import argparse; ap=argparse.ArgumentParser();ap.add_argument('--package',required=True);a=ap.parse_args();main(a.package)
