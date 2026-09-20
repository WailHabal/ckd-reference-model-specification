#!/usr/bin/env python3
"""Portable launcher. Copies the recorded engine into an empty workspace.

Only its recorded input-archive path is substituted; no numerical procedure or
seed is changed. The copied engine then records its own source hash and run spec.
This convenience launcher was not used for the original reported production run.
"""
from pathlib import Path
import argparse,subprocess,sys,shutil,json,os,hashlib
ROOT=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser(description=__doc__)
a.add_argument('--archive',required=True,type=Path)
a.add_argument('--workspace',required=True,type=Path)
a.add_argument('--workers',default=4,type=int)
a.add_argument('--prepare-only',action='store_true',help='Validate reconstruction and prepare generators without production simulations')
v=a.parse_args();archive=v.archive.resolve();work=v.workspace.resolve()
if not archive.is_file():a.error('The original raw-data archive must be available locally.')
if v.workers<1:a.error('--workers must be positive.')
expected=json.loads((ROOT/'RUN_SPECIFICATION.json').read_text())['input_zip_sha256']
h=hashlib.sha256()
with archive.open('rb') as f:
    for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
if h.hexdigest()!=expected:a.error('Archive hash differs from the recorded source. This launcher reproduces the recorded study, not a new dataset.')
if work.exists() and any(work.iterdir()):a.error('Choose a new or empty workspace; recorded results must not be overwritten.')
for q in ['code','private','results','logs','report','figures']:(work/q).mkdir(parents=True,exist_ok=True)
for f in ROOT.joinpath('code').glob('*.py'):
    if f.name!='reproduce.py':shutil.copy2(f,work/'code'/f.name)
for f in ['README.md','requirements.txt','environment.json']:shutil.copy2(ROOT/f,work/f)
engine=work/'code/run_experiment.py';s=engine.read_text();old="sha('/mnt/data/QUANZHOU_Complete_dataset(1).zip')"
if s.count(old)!=1:raise RuntimeError('Recorded engine archive-path expression changed; review rather than silently patching.')
s=s.replace(old,'sha('+repr(str(archive))+')');engine.write_text(s)
metadata={'original_engine_sha256':hashlib.sha256((ROOT/'code/run_experiment.py').read_bytes()).hexdigest(),'copied_engine_sha256':hashlib.sha256(engine.read_bytes()).hexdigest(),'modification':'Only the literal input archive path; numeric code and seeds unchanged','prepare_only':v.prepare_only}
(work/'logs/portable_launcher.json').write_text(json.dumps(metadata,indent=2)+'\n')
env=os.environ.copy()
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS','NUMEXPR_NUM_THREADS']:env[k]='1'
def run(script,*args):
    subprocess.run([sys.executable,str(work/'code'/script),*map(str,args)],check=True,env=env)
run('load_sources.py','--archive',archive);run('reconstruct.py');run('build_manifest.py');run('test_math.py');run('run_experiment.py','--prepare');run('verify_inputs.py')
if not v.prepare_only:
    run('run_experiment.py','--workers',v.workers);run('summarise.py');run('verify_predictions.py');run('verify_replay.py')
print('Completed', 'input preparation only' if v.prepare_only else 'independent reproduction', 'in',work)
