"""Third-system analysis. All amounts, including endpoints, in integer kWh except mixing."""
import json
import numpy as np
import pandas as pd
from profile_emi import read, tp, root
dest=root.parent/'results'
labels={'WS':{'Wind','Solar','SOL'},'WSHG':{'Wind','Solar','SOL','Hydro','HYD','Geo','GEO'}}
isles=['NI','SI']
tms=['HAY2201','BEN2201']
rng=pd.date_range('2025-01-01','2025-07-01',freq='30min',tz='Pacific/Auckland',inclusive='left')
clock=pd.DataFrame(dict(date=rng.strftime('%Y-%m-%d'),local=rng.strftime('%H:%M%z'),hour=rng.hour))
clock['tp']=clock.groupby('date').cumcount()+1
clock['start']=clock.hour//6*6
n=clock.groupby('date').size()
assert len(n)==181 and (n==48).sum()==180 and n.loc['2025-04-06']==50
def long(df,keys):
    # Only structural trailing columns may be blank.
    columns=['Trading_Date']+keys
    a=df.set_index(columns)[tp]
    x=a.to_numpy()
    assert np.all((np.arange(50)<df.Trading_Date.map(n).to_numpy()[:,None])==np.isfinite(x))
    assert np.nanmin(x)>=0 and np.nanmax(abs(x-np.rint(x)))==0 and a.index.is_unique
    b=a.rename(columns={t:j+1 for j,t in enumerate(tp)}).rename_axis(columns='tp').stack(future_stack=True).dropna()
    return b.astype('int64').rename_axis(index=['date']+keys+['tp'])
def make():
    i,x,g,dc=read()
    for df,dr in [(i,'I'),(x,'X'),(dc,None)]:
        assert set(df.Trading_Date)==set(n.index)
        assert set(df.Status)=={'F'} and set(df.Unit_Measure)=={'kWh'}
        if dr:
            assert set(df.Flow_Direction)=={dr} and set(df.island)==set(isles)
            assert 'DC' not in set(df.Generation_Type)
            counts=df.groupby(['POC','Nwk_Code','Generation_Type','Trader']).Trading_Date.agg(['min','max','size'])
            assert ((pd.to_datetime(counts['max'])-pd.to_datetime(counts['min'])).dt.days+1==counts['size']).all()
    assert set(g.island)==set(isles) and set(g.Trading_Date)==set(n.index)
    assert set(g.Fuel_Code)==labels['WSHG']|{'Coal','Diesel','Gas','Wood','ELE'}
    assert set(dc.POC)==set(tms) and set(dc.Generation_Type)=={'DC'} and set(dc.Flow_Direction)=={'I','X'}
    k=['island','POC','Nwk_Code','Generation_Type','Trader']
    p=['date','tp','island','POC']
    idx=p[:3]
    m=long(i,k).groupby(p).sum()
    d=long(x,k).groupby(idx).sum()
    h=long(dc,['POC','Flow_Direction']).unstack(['POC','Flow_Direction'])
    assert h.shape==(len(clock),4) and not h.isna().any().any()
    fuel=long(g,['island','POC','Site_Code','Nwk_Code','Gen_Code','Fuel_Code','Tech_Code'])
    matched=fuel.groupby(p).sum()
    alignment=pd.concat([m.rename('meter'),matched.rename('estimate')],axis=1).fillna(0).astype('int64')
    align=alignment.assign(missing=(alignment.meter-alignment.estimate).clip(lower=0),surplus=(alignment.estimate-alignment.meter).clip(lower=0))
    bysite=align.groupby(['island','POC']).sum()
    extra=long(x,k).groupby(['island','POC']).sum()
    bysite=bysite.reindex(bysite.index.union(extra.index),fill_value=0)
    bysite['offtake']=extra.reindex(bysite.index,fill_value=0)
    assert bysite.offtake.sum()==d.sum()
    twi=x[x.POC=='TWI2201']
    print('Tiwai rows',len(twi),'unique days',twi.Trading_Date.nunique(),'kWh',int(twi[tp].sum().sum()))
    assert twi.Trading_Date.nunique()==181 and set(twi.island)=={'SI'}
    bysite.to_csv(dest/'nz_sites.csv')
    print('Alignment kWh\n',align.groupby('island').sum().to_string())
    print('Unmatched plant kWh by POC',align.groupby('POC').surplus.sum().nlargest(7).to_dict())
    print('Unmapped injection kWh by POC',align.groupby('POC').missing.sum().nlargest(7).to_dict())
    nodes=pd.DataFrame(dict(m=m.groupby(idx).sum(),d=d))
    assert not nodes.isna().any().any() and len(nodes)==2*len(clock)
    for lab,codes in labels.items():
        mask=fuel.index.get_level_values('Fuel_Code').isin(codes)
        w=fuel[mask].groupby(p).sum().reindex(m.index,fill_value=0)
        o=fuel[~mask].groupby(p).sum().reindex(m.index,fill_value=0)
        a=np.minimum(m,w+o)
        low=(a-o).clip(lower=0)
        high=np.minimum(a,w)+(m-a)
        assert ((0<=low)&(low<=high)&(high<=m)).all()
        nodes[lab+'lo']=low.groupby(idx).sum()
        nodes[lab+'hi']=high.groupby(idx).sum()
        exact=w+o==m
        nodes[lab+'lo_s']=low.where(exact,0).groupby(idx).sum()
        nodes[lab+'hi_s']=high.where(exact,m).groupby(idx).sum()
    rows=[]
    for j,isl in enumerate(isles):
        y=nodes.xs(isl,level='island').copy()
        y['recv']=h[tms[j],'I']
        y['sent']=h[tms[j],'X']
        y['out']=h[tms[1-j],'I']
        y['grid']=y.m+y.recv-y.sent-y.d
        y['link']=y.sent-y.out
        y['x']=y.grid+y.link
        y['island']=isl
        assert y.notna().all().all()
        rows.append(y)
    panel=clock.merge(pd.concat(rows).reset_index(),on=['date','tp'],validate='one_to_many')
    assert len(panel)==2*len(clock) and panel.groupby(['date','tp']).size().eq(2).all()
    bad=sorted(set(panel.loc[(panel.d<=0)|(panel.x<0),'date']))
    print('Excluded dates',bad)
    panel=panel.loc[~panel.date.isin(bad)].sort_values(['date','tp','island'])
    print('Island energy kWh\n',panel.groupby('island').sum(numeric_only=True).drop(columns=['tp','hour','start']).to_string())
    print('Minimum grid and link residual',panel.grid.min(),panel.link.min())
    panel.to_csv(dest/'nz_periods.csv',index=False)
    return panel

def net(a):
    b=a.copy()
    total=a[:,:,3]
    b[:,:,3]=(total-total[:,::-1]).clip(min=0)
    return b

def extrema(a):
    # Axis 1 is target island. Column 3 is incoming capacity.
    m,d,x,inc,lo,hi=a.transpose(2,0,1)
    assert np.array_equal(m+inc,d+x+inc[:,::-1])
    def access(v):return np.minimum(d,v+np.minimum(inc,v[:,::-1]))
    l=d-access(m-lo)
    u=access(hi)
    # Invert the two simultaneous proportional-sharing equations.
    diag=(m+inc).astype(float)
    det=diag[:,0]*diag[:,1]-inc[:,0].astype(float)*inc[:,1]
    assert (det>0).all()
    def mix(v):
        pi=(v*diag[:,::-1]+inc.astype(float)*v[:,::-1])/det[:,None]
        assert abs(diag*pi-inc*pi[:,::-1]-v).max()<1e-4
        return d*pi
    first,last=mix(lo),mix(hi)
    assert ((l<=first+1e-4)&(first<=last+1e-4)&(last<=u+1e-4)&(l>=0)&(u<=d)).all()
    return np.stack([l.sum(0),u.sum(0),first.sum(0),last.sum(0)],axis=1)
def decide(l,u,d):return '+' if 4*l>=d else '-' if 4*u<d else '?'
def score(panel,stress=False):
    rows=[]
    for date,day in panel.groupby('date'):
        for start,chunk in [(-1,day),*list(day.groupby('start'))]:
            nt=len(chunk)//2
            assert nt in ([48,50] if start==-1 else [12,14])
            for lab in labels:
                sfx='_s' if stress else ''
                a=chunk[['m','d','x','recv',lab+'lo'+sfx,lab+'hi'+sfx]].to_numpy(dtype=np.int64).reshape(nt,2,6)
                hour=a.reshape(-1,2,2,6).sum(axis=1)
                hourly=net(hour)
                J30=a.sum(axis=0,keepdims=True)
                G=hourly.sum(axis=0,keepdims=True)
                N=net(G)
                assert np.array_equal(N,net(J30))
                within=int(a[:,:,3].min(axis=1).sum())
                halves=int(hour[:,:,3].min(axis=1).sum())-within
                across=int(G[0,:,3].min())
                assert within+halves+across==J30[0,:,3].min()
                methods={'J':a,'H':hourly,'G':G,'N':N,'G30':J30}
                results={name:extrema(v) for name,v in methods.items()}
                for j,target in enumerate(isles):
                    d=int(G[0,j,1])
                    r=dict(date=date,start=int(start),hours=nt//2,target=target,source=lab,d=d,
                           within=within,halves=halves,across=across,received=int(J30[0,j,3]),exported=int(J30[0,1-j,3]))
                    for key,ans in results.items():
                        l,u,pl,pu=ans[j]
                        r.update({key+'l':int(l),key+'u':int(u),key:decide(l,u,d),key+'pl':pl,key+'pu':pu,key+'p':decide(pl,pu,d)})
                    for k,base in [('N','H'),('G','H'),('H','J'),('G30','J'),('N','J')]:
                        gap=max(r[k+'l']-r[base+'l'],r[base+'u']-r[k+'u'],0)
                        r[k+'_'+base+'_gap']=gap
                        if k in ('G','G30'):assert gap==0
                    rows.append(r)
    df=pd.DataFrame(rows)
    df.to_csv(dest/('nz_stress.csv' if stress else 'nz_blocks.csv'),index=False,float_format='%.9f')
    return df
def summary(df,stress=False):
    rows=[]
    methods=[('N','H'),('G','H'),('H','J'),('G30','J'),('N','J')]
    for (src,daily),sub in df.groupby(['source',df.start.eq(-1)]):
        for method,ref in methods:
            for kind in ['','p']:
                y=sub[method+kind]
                z=sub[ref+kind]
                gap=np.maximum.reduce([sub[method+kind+'l']-sub[ref+kind+'l'],sub[ref+kind+'u']-sub[method+kind+'u'],np.zeros(len(y))])
                r=dict(source=src,horizon='day' if daily else 'quarter',model='mix' if kind else 'free',method=method,ref=ref,n=len(y),
                       pos=(z=='+').sum(),neg=(z=='-').sum(),unknown=(z=='?').sum(),plus=((y=='+')&(y!=z)).sum(),minus=((y=='-')&(y!=z)).sum(),
                       opposite=((y!='?')&(z!='?')&(y!=z)).sum(),lost=((y=='?')&(z!='?')).sum(),miss=(gap*1000000>sub.d).sum(),max_pp=(100*gap/sub.d).max())
                rows.append(r)
    out=pd.DataFrame(rows)
    out.to_csv(dest/('nz_stress_summary.csv' if stress else 'nz_summary.csv'),index=False,float_format='%.10f')
    print(out[out.model=='free'].to_string(index=False))
    m=df[(df.N!=df.H)&(df.N!='?')]
    print('Decisive N changes',len(m))
    if len(m):print(m[['date','start','target','source','d','Hl','Hu','Nl','Nu','J','H','N','G','across']].head(12).to_string(index=False))
    for daily in [True,False]:
        z=df[(df.start.eq(-1)==daily)&(df.source=='WS')&(df.target=='NI')]
        print('day' if daily else 'quarter',z[['within','halves','across']].sum().to_dict(),(z[['within','halves','across']]>0).sum().to_dict())
if __name__=='__main__':
    panel=make()
    w=panel.pivot(index=['date','tp'],columns='island',values='recv')
    print('Positive both directions',int((w.min(axis=1)>0).sum()),len(w))
    base=score(panel)
    summary(base)
    print('Exploratory sensitivity. Fully unclassified injection when POC-period totals differ.')
    stress=score(panel,True)
    for method in ['J','H','G','N','G30']:
        assert (stress[method+'l']<=base[method+'l']).all() and (stress[method+'u']>=base[method+'u']).all()
    summary(stress,True)
