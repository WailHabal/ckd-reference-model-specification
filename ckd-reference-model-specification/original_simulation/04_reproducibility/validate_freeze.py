#!/usr/bin/env python3
"""Validate the exhaustive v1.1.0 pre-execution frozen package."""
from __future__ import annotations
import hashlib, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "MANIFEST.sha256"

def sha256_file(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

def main() -> None:
    if not MANIFEST.exists(): raise SystemExit('MANIFEST.sha256 missing')
    failures=[]; listed=set(); checked=0
    for line in MANIFEST.read_text(encoding='utf-8').splitlines():
        if not line.strip(): continue
        digest, relative = line.split('  ',1)
        if relative in listed: failures.append((relative,'duplicate manifest entry')); continue
        listed.add(relative); p=ROOT/relative
        if not p.exists(): failures.append((relative,'missing')); continue
        actual=sha256_file(p); checked+=1
        if actual!=digest: failures.append((relative,actual))
    actual_paths={str(p.relative_to(ROOT)).replace('\\','/') for p in ROOT.rglob('*') if p.is_file() and p!=MANIFEST}
    failures.extend((p,'file not listed in manifest') for p in sorted(actual_paths-listed))
    failures.extend((p,'manifest entry has no current file') for p in sorted(listed-actual_paths))
    if failures:
        print(json.dumps({'status':'FAIL','manifest_failures':failures},indent=2)); raise SystemExit(1)

    status=json.loads((ROOT/'FREEZE_STATUS.json').read_text())
    assert status['package_version']=='1.1.0'
    assert status['scientific_protocol_version']=='1.1.0'
    assert status['anchor']['hard_acceptance_pass'] is True
    assert status['anchor']['oracle_classification']=='spline-inadequate'
    assert status['final_seed_registry']['status']=='FROZEN; UNUSED'
    assert status['final_seed_registry']['final_scientific_seeds_used'] is False
    assert 'final scientific simulation' in status['not_executed']

    tests=json.loads((ROOT/'07_validation/implementation_test_report_v1.1.0.json').read_text())
    assert tests['status']=='PASS' and all(tests['checks'].values())
    anchor=json.loads((ROOT/'05_anchor/empirical_anchor_parameters_v1.1.0.json').read_text())
    assert anchor['status']=='ACCEPTED' and anchor['hard_acceptance']['pass']
    seeds=json.loads((ROOT/'06_seeds/final_seed_registry_v1.1.0.json').read_text())
    assert seeds['status']=='FROZEN; UNUSED' and seeds['final_scientific_seeds_used'] is False
    assert not (ROOT/'08_results').exists()

    private_names=[str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and any(token in p.name.lower() for token in ['private.csv','patient_level','terminal_ep.pkl','pred_primary_oof','.npz'])]
    if private_names: raise RuntimeError(f'Potential patient-level data files present: {private_names}')

    subprocess.run([sys.executable,str(ROOT/'04_reproducibility/validate_protocol_contract.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'04_implementation/validate_preexecution_freeze.py'),'--package',str(ROOT)],check=True)

    print(json.dumps({
        'status':'PASS','package_version':'1.1.0','scientific_protocol_version':'1.1.0',
        'files_checked':checked,'protocol_contract':'PASS','implementation_tests':'PASS',
        'anchor_acceptance':'PASS','oracle_classification':'spline-inadequate',
        'final_seed_registry':'FROZEN; UNUSED','privacy_filename_screen':'PASS',
        'final_scientific_simulation_executed':False,
    },indent=2))

if __name__=='__main__': main()
