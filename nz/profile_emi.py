"""Inspect the public EMI vintages before computing any shares."""
from pathlib import Path
import hashlib,json, numpy as np,pandas as pd
root=Path(__file__).resolve().parent
src=root/'source'
def read():
    meta=json.loads((root/'manifest.json').read_text())
    assert len(meta)==25
    for k,v in meta.items():assert hashlib.sha256((src/k).read_bytes()).hexdigest()==v['sha256'],k
    reg=pd.read_csv(next(src.glob('*NetworkSupply*')),encoding='latin1',low_memory=False)
    p=reg.groupby('POC code').Island.agg(lambda s:','.join(sorted(set(s.dropna()))))
    dfs=[]
    for typ in ['Grid_import','Grid_export','Generation_MD','HVDC_flows']:
        df=pd.concat([pd.read_csv(src/f'{m}_{typ}.csv',low_memory=False) for m in range(202501,202507)],ignore_index=True)
        df.rename(columns={'POC_Code':'POC'},inplace=True)
        df['island']=df.POC.map(p)
        dfs.append(df)
    return dfs
tp=['TP'+str(i) for i in range(1,51)]
if __name__=='__main__':
    for df in read():
        print(df.shape,df.Trading_Date.nunique(),df.POC.nunique(),df.island.value_counts(dropna=False).to_dict(),list(df[~df.island.isin(['NI','SI'])].POC.unique())[:40])
        print(df.groupby(['Generation_Type','Status','Flow_Direction','Unit_Measure'] if 'Status' in df else ['Fuel_Code','Tech_Code']).size().to_string())
        x=df[tp].to_numpy()
        print('counts by day',df.groupby('Trading_Date').size().value_counts().to_dict())
        print('missing required',np.isnan(x[:,:48]).sum(), np.isnan(x[df.Trading_Date=='2025-04-06',48:]).sum(),'extra',np.isfinite(x[df.Trading_Date!='2025-04-06',48:]).sum())
        print('minimum',np.nanmin(x),'negative cells',np.sum(x<0),'non-integral',np.sum(np.abs(x-np.rint(x))>1e-8),'deviation at 4 dp',np.nanmax(np.abs(x*10000-np.rint(x*10000))))
        print('negative rows',df.loc[np.nanmin(x,axis=1)<0,[k for k in df if k not in tp]].head().to_string(index=False))
        print('duplicates',df.duplicated(subset=[k for k in df if k not in tp]).sum())
