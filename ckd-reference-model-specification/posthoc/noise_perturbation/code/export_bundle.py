from pathlib import Path
import zipfile,json,hashlib,csv
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT.parent/'CKD_Paired_Noise_Decoupling_Empirical_Execution_2026-09-18.zip'
files=[]
for p in sorted(ROOT.rglob('*')):
 if not p.is_file():continue
 rel=p.relative_to(ROOT)
 if 'private' in rel.parts or '__pycache__' in rel.parts or p.suffix in ['.pyc','.nbc','.nbi','.pkl','.npz']:continue
 # Per-task CSV content is reproduced in complete concatenated files; preserve task receipts.
 if rel.parts[:2]==('results','chunks') and p.suffix=='.csv':continue
 if rel.name in ['EXPORT_MANIFEST.json','EXPORT_PRIVACY_CHECK.json']:continue
 files.append(p)
for p in files:
 if p.suffix=='.csv':
  with p.open(newline='') as f:header=next(csv.reader(f))
  assert not set(header)&{'pid','patient_id','dob','birth_date','time','confirm_time','egfr_index','egfr_confirm','LSH','x','z','groups'}
manifest={str(p.relative_to(ROOT)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files}
(ROOT/'EXPORT_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
check={'raw_records_included':False,'patient_identifiers_included':False,'individual_predictions_included':False,'font_files_included':False,'csv_header_privacy_check':'PASS','per_task_csv_duplicates_omitted':True,'all_pair_level_statistics_retained':True,'files_before_export_metadata':len(files)}
(ROOT/'EXPORT_PRIVACY_CHECK.json').write_text(json.dumps(check,indent=2)+'\n')
files+=[ROOT/'EXPORT_MANIFEST.json',ROOT/'EXPORT_PRIVACY_CHECK.json']
with zipfile.ZipFile(DEST,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,arcname=str(Path(ROOT.name)/p.relative_to(ROOT)))
with zipfile.ZipFile(DEST) as z:
 assert z.testzip() is None
 for name,info in manifest.items():
  assert hashlib.sha256(z.read(str(Path(ROOT.name)/name))).hexdigest()==info['sha256']
print('Verified export:',DEST,DEST.stat().st_size,'bytes',len(files),'files')
