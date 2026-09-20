from pathlib import Path
import pandas as pd
R=Path(__file__).resolve().parents[1]
a=pd.read_csv(R/'results/analyte_availability_audit.csv').sort_values(['available','analyte'],ascending=[False,True])
p=a.head(45).copy();p.insert(0,'feature_id',['lab_%02d'%(i+1) for i in range(len(p))])
p.to_csv(R/'results/RECONSTRUCTED_R45_manifest.csv',index=False)
print('Wrote newly reconstructed panel manifest. This is not a recovered terminal manifest.')
