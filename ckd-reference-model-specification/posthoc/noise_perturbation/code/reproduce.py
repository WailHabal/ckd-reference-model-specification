#!/usr/bin/env python3
"""Portable replay. Supply the ORIGINAL restricted archive; outputs require a new directory.
Example: python code/reproduce.py --archive /secure/QUANZHOU_Complete_dataset.zip --out /work/pndt_replay --workers 4
Raw records remain in the output's private/ directory. Do not publish that directory.
"""
import os,argparse,sys,subprocess,shutil,json,hashlib,datetime
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import pandas as pd,numpy as np
from sklearn.model_selection import GroupKFold
SOURCE=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--archive',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--workers',type=int,default=4);ap.add_argument('--reconstruct-only',action='store_true');args=ap.parse_args()
 archive=args.archive.resolve();out=args.out.resolve()
 if not archive.is_file():raise FileNotFoundError(archive)
 if out.exists() and any(out.iterdir()):raise ValueError('Use a new/empty output directory; this replay does not overwrite an analysis.')
 spec=json.loads((SOURCE/'RUN_SPECIFICATION.json').read_text())
 if sha(archive)!=spec['source_archive_sha256']:raise ValueError('Archive differs from executed source; verify identity before applying this protocol.')
 for sub in ['code','private','results/chunks','logs','tests','figures','report']:(out/sub).mkdir(parents=True,exist_ok=True)
 (out/'private').chmod(0o700)
 shutil.copytree(SOURCE/'code',out/'code',dirs_exist_ok=True)
 for script,extra in [('load_sources.py',['--archive',str(archive)]),('reconstruct_cohort.py',[])]:subprocess.run([sys.executable,str(out/'code'/script)]+extra,check=True)
 if args.reconstruct_only:return
 # Preserve all numerical/randomisation parameters; update only provenance fields for this replay.
 spec['created_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();spec['replay_of']=sha(SOURCE/'RUN_SPECIFICATION.json');spec['cohort_pickle_sha256']=sha(out/'private/cohort.pkl')
 (out/'RUN_SPECIFICATION.json').write_text(json.dumps(spec,indent=2)+'\n')
 (out/'RUN_SPECIFICATION.sha256').write_text(sha(out/'RUN_SPECIFICATION.json')+'  RUN_SPECIFICATION.json\n')
 d=pd.read_pickle(out/'private/cohort.pkl');x=np.log(d.numeric.to_numpy());g=d.group.to_numpy();y=d.event.to_numpy();fold=np.full(len(d),-1)
 for k,(_,te) in enumerate(GroupKFold(5,shuffle=True,random_state=spec['fold_seed']).split(x,y,groups=g)):fold[te]=k
 assert pd.DataFrame({'group':g,'fold':fold}).groupby('group').fold.nunique().max()==1
 np.savez_compressed(out/'private/clinical_arrays.npz',x=x,z=np.log(d.confirm_egfr.to_numpy()),age=d.age.to_numpy(),sex=d.female.to_numpy(),groups=g,folds=fold)
 (out/'private/prediction_checks').mkdir(exist_ok=True)
 (out/'logs/fold_audit.json').write_text(json.dumps({'patient_overlap_between_folds':0,'fold_rows':[int((fold==k).sum()) for k in range(5)]},indent=2))
 os.environ['PNDT_ARCHIVE']=str(archive)
 for script,extra in [('test_engine.py',[]),('run_clinical.py',['--workers',str(args.workers)]),('summarise.py',[]),('run_clinical.py',['--replay']),('verify_run.py',[]),('make_figures.py',[])]:
  subprocess.run([sys.executable,str(out/'code'/script)]+extra,check=True,env=os.environ)
 print('REPLAY COMPLETE. Keep private/ restricted; do not publish patient-level data.')
if __name__=='__main__':main()
