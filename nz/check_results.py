"""Offline consistency and reporting checks. Entry from the main audit."""
from pathlib import Path
import pandas as pd,numpy as np,hashlib,json
def read(k):return pd.read_csv('results/nz_'+k+'.csv',float_precision='round_trip',keep_default_na=False)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def check(table):
    def compare(stage):
        df=read('stress' if stage else 'blocks')
        sm=read('stress_summary' if stage else 'summary')
        assert len(df)==3620 and len(sm)==40
        assert not df.duplicated(['date','target','start','source']).any()
        assert (df.loc[(df.hours==25)|(df.hours==7),'date']=='2025-04-06').all()
        assert df.hours.value_counts().to_dict()=={6:2892,24:720,7:4,25:4}
        for m in ['J','H','N','G','G30']:
            l,u,pl,pu=[df[m+x] for x in ['l','u','pl','pu']]
            assert ((l>=0)&(u<=df.d)&(pl>=l-1e-5)&(pl<=pu+1e-5)&(pu<=u+1e-5)).all()
            for h,x,y in [(m,l,u),(m+'p',pl,pu)]:
                assert (df[h]==np.where(x*4>=df.d,'+',np.where(y*4<df.d,'-','?'))).all()
        for r in sm.itertuples():
            sub=df[(df.source==r.source)&(df.start.eq(-1)==(r.horizon=='day'))]
            suf='p' if r.model=='mix' else ''
            a,b=r.method+suf,r.ref+suf
            y,z=sub[a],sub[b]
            gap=np.maximum(0,np.maximum(sub[a+'l']-sub[b+'l'],sub[b+'u']-sub[a+'u']))
            assert len(sub)==r.n and ((z=='+').sum(),(z=='-').sum(),(z=='?').sum())==(r.pos,r.neg,r.unknown)
            assert ((y=='+')&(y!=z)).sum()==r.plus and ((y=='-')&(y!=z)).sum()==r.minus
            assert ((y!='?')&(z!='?')&(y!=z)).sum()==r.opposite and ((y=='?')&(z!='?')).sum()==r.lost
            assert (gap/sub.d>1e-6).sum()==r.miss and abs((100*gap/sub.d).max()-r.max_pp)<1e-9
            if not suf:
                assert (gap==sub[a+'_'+b+'_gap']).all() and not r.plus+r.minus
                if a in ['G','G30']:assert gap.max()==0
                if a=='N' and b=='H':assert r.lost==0
        return df,sm
    df,sm=compare(False)
    relaxed,other=compare(True)
    for m in ['J','H','N','G','G30']:
        assert (relaxed[m+'l']<=df[m+'l']).all() and (relaxed[m+'u']>=df[m+'u']).all()
    assert len(table)==8
    for sr in table:
        if sr[0]:lab=sr[0]
        a,b=sr[2].strip('$').split('/')
        t=sm[(sm.source==lab)&(sm.horizon==sr[1].lower())&(sm.model=='free')&(sm.method==a)&(sm.ref==b)].iloc[0]
        assert list(map(int,sr[3:8]))==[t.n,t.pos,t.neg,t.unknown,t.miss]
        assert sr[-2]==f'{t.max_pp:.3f}' and int(sr[-1])==t.lost
    ws=df[df.source=='WS']
    days=ws[(ws.start==-1)&(ws.target=='NI')]
    assert days[['within','halves','across']].sum().tolist()==[15356148,1340688,155889830]
    assert int(days[['received','exported']].min(axis=1).sum())==172586666
    for i,daily in enumerate([True,False]):
        s=ws[ws.start.eq(-1)==daily]
        assert ((s.N_H_gap/s.d)>1e-6).sum()==[268,440][i]
        assert (s.H=='?').sum()==[8,110][i] and (s.G==s.H).all()
        assert round((100*s.Nl/s.d).max(),3)==[23.738,23.910][i]
        assert (relaxed[(relaxed.source=='WS')&(relaxed.start.eq(-1)==daily)].H=='?').sum()==[153,630][i]
    z=ws[(ws.date=='2025-05-15')&(ws.target=='SI')&(ws.start==-1)].iloc[0]
    assert z.Hu-z.Nu==z.across==2957195 and z.H==z.N=='-'
    assert [round(100*z[k]/z.d,3) for k in ['Hu','Nu']]==[8.215,.631]
    z,=ws[ws.H!=ws.J].itertuples()
    assert (z.date,z.target,z.start,z.within+z.across+z.halves,z.Ju,z.Hu,z.d/4)==('2025-06-23','SI',0,0,2095015,2112368,2095457)
    assert (ws.G30!=ws.J).sum()==1 and z.G30=='?' and z.J=='-'
    v=ws[ws.Hp!=ws.Np]
    assert v.date.tolist()==['2025-05-31']*2 and v.start.tolist()==[12,18] and (v.target=='NI').all()
    assert (v.Hp=='?').all() and (v.Np=='+').all() and (v.H=='?').all() and (v.N=='?').all()
    assert (100*v.Hpl/v.d).round(3).tolist()==[24.770,24.695] and (100*v.Npl/v.d).round(3).tolist()==[25.009,25.145]
    assert (relaxed.loc[v.index,'Np']=='?').all() and (relaxed.loc[v.index,'Hp']=='?').all()
    print('PASS: NZ block-level checks, two lists, two label matching rules, 36200 comparisons per allocation model, 80 summary rows, Table 8 and three dated examples.')

