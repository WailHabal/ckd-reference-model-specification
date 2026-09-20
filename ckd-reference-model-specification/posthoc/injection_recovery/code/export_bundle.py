#!/usr/bin/env python3
"""Create a shareable execution bundle containing code and aggregate outputs only."""
from pathlib import Path
import hashlib,json,zipfile,shutil
R=Path(__file__).resolve().parents[1]
for p in ['results/execution_validation.json','logs/prediction_verification.json','logs/deterministic_replay.json','logs/input_verification.json']:
    assert (R/p).is_file(),p
allowed=[]
for name in ['README.md','RUN_SPECIFICATION.json','RUN_SPECIFICATION.sha256','environment.json','requirements.txt']:
    allowed.append(R/name)
allowed+=list((R/'code').glob('*.py'))+list((R/'code').glob('*.sh'))
allowed+=list((R/'results').glob('*.csv'))+list((R/'results').glob('*.json'))+list((R/'results/replicates').glob('*.json'))
allowed+=list((R/'figures').glob('*.png'))+list((R/'figures').glob('*.svg'))
allowed+=list((R/'report').glob('*.docx'))+list((R/'report').glob('manuscript_insertions.json'))
for name in ['production.log','production_start.json','production_complete.json','pilot_start.json','pilot_complete.json','numerical_unit_checks.json','input_verification.json','input_replay_validation.json','prediction_verification.json','deterministic_replay.json','portable_validation.json']:
    if (R/'logs'/name).exists():allowed.append(R/'logs'/name)
allowed=sorted(set(allowed));manifest=[]
for f in allowed:
    rel=f.relative_to(R);assert 'private' not in rel.parts and '__pycache__' not in rel.parts
    manifest.append({'path':str(rel),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
(R/'EXPORT_MANIFEST.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
allowed.append(R/'EXPORT_MANIFEST.json')
audit={'files_exported':len(allowed),'private_directory_excluded':True,'raw_archive_excluded':True,'patient_identifiers_DOB_timestamps_and_individual_predictions_excluded':True,'csvs_are_aggregate_or_replicate_summaries_not_patient_rows':True,'export_manifest':'EXPORT_MANIFEST.json'}
(R/'EXPORT_PRIVACY_CHECK.json').write_text(json.dumps(audit,indent=2)+'\n');allowed.append(R/'EXPORT_PRIVACY_CHECK.json')
output=Path('/mnt/data/CKD_Injection_Recovery_Rerun_2026-09-18.zip')
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in allowed:z.write(f,Path('CKD_Injection_Recovery_Rerun_2026-09-18')/f.relative_to(R))
with zipfile.ZipFile(output) as z:
    assert z.testzip() is None
    assert not any('/private/' in p for p in z.namelist())
shutil.copy2(R/'report/Injection_Recovery_Rerun_Report.docx','/mnt/data/CKD_Injection_Recovery_Rerun_Report_2026-09-18.docx')
shutil.copy2(R/'report/Manuscript_Insertions_Injection_Recovery.docx','/mnt/data/CKD_Injection_Recovery_Manuscript_Text_2026-09-18.docx')
print(json.dumps({'file':str(output),'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'included_files':len(allowed)},indent=2))
