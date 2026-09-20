#!/usr/bin/env python3
"""Read the supplied GB18030 archive, retaining identifiers only in PRIVATE files."""
from pathlib import Path
import argparse,zipfile,json,hashlib
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser();a.add_argument('--archive',type=Path,required=True);args=a.parse_args()
(ROOT/'private').mkdir(exist_ok=True,parents=True)
l=[];raw=[]
with zipfile.ZipFile(args.archive) as z:
    for n in ['检验.csv','门诊检验.csv']:
        path=next(s for s in z.namelist() if s.split('/')[-1]==n)
        with z.open(path) as f:
            d=pd.read_csv(f,encoding='gb18030',dtype=str,usecols=['LSH','检验项目','检验时间','检验指标','检验结果','检验单位'])
        d.columns=['pid','test_group','time','analyte','result','unit'];d['stream']=n
        # The streams use different date formats. Mixed parsing is essential.
        d['time']=pd.to_datetime(d['time'],format='mixed',errors='coerce')
        raw.append({'file':n,'rows':len(d),'parsed_timestamps':int(d.time.notna().sum())});l.append(d)
    path=next(s for s in z.namelist() if s.split('/')[-1]=='2型糖尿病病人.csv')
    with z.open(path) as f:demo=pd.read_csv(f,encoding='gb18030',dtype=str,usecols=['LSH','出生日期','性别'])
    demo.columns=['pid','dob','sex'];demo['dob']=pd.to_datetime(demo.dob,format='mixed',errors='coerce')
lab=pd.concat(l,ignore_index=True);lab['numeric']=pd.to_numeric(lab.result,errors='coerce')
for c in ['analyte','test_group','unit','stream']:lab[c]=lab[c].astype('category')
lab.to_pickle(ROOT/'private/labs.pkl');demo.to_pickle(ROOT/'private/demo.pkl')
(ROOT/'logs').mkdir(exist_ok=True,parents=True)
(ROOT/'logs/source_loading.json').write_text(json.dumps({'streams':raw,'encoding':'GB18030','timestamp_parsing':'mixed','demographic_rows':len(demo),'demographic_unique_patients':int(demo.pid.nunique()),'disclosure':'No identifiers exported to results'},indent=2))
print('Loaded',len(lab),'laboratory rows; private intermediate files written.')
