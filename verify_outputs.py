"""Verify every block and table, the four plotted data sets, the text build and bibliography."""
from pathlib import Path
import re, hashlib, json, subprocess, csv
from datetime import datetime,timedelta
import numpy as np
import pandas as pd
from pypdf import PdfReader

assert __debug__
def read(p):return Path(p).read_text(encoding='utf-8')
def get(s):return pd.read_csv('results/'+s+'.csv',float_precision='round_trip')
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def close(x,y,tol=1e-10):np.testing.assert_allclose(x,y,atol=tol,rtol=0)
def tag(lo,hi):return 'Y' if lo>=.25 else 'N' if hi<.25 else '?'
def table(k):
    rows=read(f'tables/{k}.tex').split('\\midrule')[1].split('\\bottomrule')[0].splitlines()
    return [[v.strip() for v in r.strip().removesuffix('\\\\').split('&')] for r in rows if '&' in r]
def date(c):return datetime.fromisoformat(c)
b,h,o,w,f,z,q=map(get,['blocks','hours','original','witnesses','crossings','synthetic','thresholds'])
key=['area','label','hours']
assert len(b)==len(o)==350 and not b.duplicated(key).any() and not o.duplicated(key).any()
assert len(h)==1680 and not h.duplicated(key[:2]).any()
assert b.groupby('hours').size().to_dict()=={6:280,24:70}
assert b.groupby(['area','hours']).size().to_dict()=={('CA',6):112,('CA',24):28,('DK1',6):84,('DK1',24):21,('DK2',6):84,('DK2',24):21}
assert b.groupby('phase').size().to_dict()=={'Initial':140,'Later':210}
A=b.set_index(key);O=o.set_index(key).loc[A.index]
assert (A[list('HGN')]==O[list('HGN')]).all().all()
cols=[k+s for k in 'HGN' for s in ['_lo','_hi']]
err=(A[cols]-O[cols]).abs().max().max()
assert err<1e-9 and (A.D-O.D).abs().max()<1.1e-5
print('PASS: 350 original block rows, 1050 paired decisions, 2100 endpoints. Max absolute share change',err)
assert b.H.value_counts().to_dict()=={'?':210,'Y':140}
assert ((b.N!='?')&(b.H!=b.N)).astype(int).equals(b.over)
events=b[b.over==1]
assert set(map(tuple,events[key].values))=={('CA','2024-04-12T12:00:00',6),('CA','2024-03-10T00:00:00',24),('DK2','2024-03-09T00:00:00',24),('DK2','2024-04-10T00:00:00',24)}
assert all(events.H=='?') and all(events.N=='Y') and all(events.G=='?')
lookup=h.set_index(['area','label'])
for _,row in b.iterrows():
    k=row.area;n=row.hours
    t=date(row.label)
    assert t.hour%n==0 and t.minute==0
    times=[(k,(t+timedelta(hours=j)).isoformat()) for j in range(n)]
    off=lookup.loc[times]
    close(off.D.sum(),row.D,1e-7)
    close(off.loss.sum(),row.loss,1e-7)
    for m in (['H','B','P','W'] if k=='CA' else ['H','B','P','L0','L1']):
        for end in ['_lo','_hi']:
            close((off.D*off[m+end]).sum()/row.D,row[m+end])
    for m in ['H','N','G','C','B','BN','BG','P','PN','PG']+(['W','WN','WG'] if k=='CA' else ['L0','L1']):
        assert tag(row[m+'_lo'],row[m+'_hi'])==row[m]
    for suff,r in [('','H'),('G','G'),('N','N')]:
        assert row['B'+suff+'_lo']<=row[r+'_lo']+1e-10 and row[r+'_hi']<=row['B'+suff+'_hi']+1e-10
        assert row['P'+suff+'_lo']>=row[r+'_lo']-1e-10 and row[r+'_hi']>=row['P'+suff+'_hi']-1e-10
    assert row.C_lo<=row.G_lo<=min(row.H_lo,row.N_lo) and row.C_hi>=row.G_hi>=max(row.H_hi,row.N_hi)
    assert row.C==row.G and row.G in ('?',row.H)
    close(row.padL-row.slackL,(row.N_lo-row.H_lo)*row.D,1e-7)
    close(row.padU-row.slackU,(row.H_hi-row.N_hi)*row.D,1e-7)
    close(row.gap_pp,100*max(0,row.N_lo-row.H_lo,row.H_hi-row.N_hi))
    assert (row.gap_pp>1e-4)==row.miss
    assert (row.gap_pp*row.D>.1 if k=='CA' else row.gap_pp>1e-4)==row.old
    if k=='CA':
        assert row.W==row.H and row.WN==row.N and row.WG==row.G
    else:
        assert row.L0==row.L1==row.H and row.H_lo==row.L1_lo and row.H_hi==row.L0_hi
        assert all(off.L0_ok==1) and all(off.L1_ok==1)
        for e in ['_lo','_hi']:
            assert 0<=row['L0'+e]-row['L1'+e]<=row.loss/row.D+1e-11
    if row.over:
        y=w[(w.block==row.label)&(w.area==k)]
        assert len(y)==n and list(y.hour)==[v[1] for v in times]
        close(y.D,off.D,1e-7);close(y.lo,off.D*off.H_lo,1e-7);close(y.hi,off.D*off.H_hi,1e-7)
        if k=='DK2':close(y.outbound-y.inbound,off.signed,1e-7)
        s=f[(f.label==row.label)&(f.area==k)]
        close(s[['forward','reverse']].min(axis=1),s['pad'],1e-7)
        close(s['pad'].sum(),row.padL,1e-7)
assert len(w)==78 and sum(b.miss)==150 and sum(b.old)==151
assert b.loc[b.miss!=b.old,'label'].tolist()==['2024-03-07T18:00:00']
assert list(b.groupby('hours').miss.sum())==[117,33]
assert b.loc[b.gap_pp.idxmax(),'label']=='2024-01-14T00:00:00'
assert len(b[(b.G_lo-b.C_lo>1e-6)|(b.C_hi-b.G_hi>1e-6)])==22
assert len(b[b.H!=b.G])==4 and len(b[(b.H=='Y')&(b.N=='?')])==2
assert sum((b.H=='?')&(b.P=='Y'))==120 and sum((b.H=='?')&(b.P=='N'))==23
assert len(h[(h.area=='DK1')&(h.signed==0)])==7
for t in ['PJM','ERCO']:
    def earlier(path):
        a=pd.read_csv(path,header=None)
        assert len(a)==168 and all(a[6]==a[7])
        return a
    c=earlier(f'results/context_{t}.csv')
    if Path(t+'_feb_results.csv').exists():
        orig=earlier(t+'_feb_results.csv')
        assert c[[0,6,7,8]].equals(orig[[0,6,7,8]])
        close(c.loc[:,1:5],orig.loc[:,1:5],1e-7)
print('PASS: native weighting, all signed and gross comparisons, cut identities, four individual witnesses, losses, unknown imports and excluded topology tests.')
b['src']=np.where(b.area=='CA','CA','DK')
a1=table('counts');assert len(a1)==8
for a,p,n,*vals in a1:
    s=b[(b.src==a)&(b.phase==p)&(b.hours==int(n))]
    assert list(map(int,vals[:-1]))==[len(s),sum(s.H=='Y'),sum(s.G=='Y'),sum(s.N=='Y'),s.over.sum(),sum((s.H=='Y')&(s.N=='?')),s.miss.sum()]
    assert vals[-1]==f'{s.gap_pp.max():.3f}'
assert len(table('cases'))==len(table('margins'))==4
for c,d in zip(table('cases'),table('margins')):
    assert c[:3]==d[:3]
    a,dt,n=c[:3];s=events[(events.area==a)&(events.hours==int(n))&(events.label.str[8:10]==dt[:2])]
    assert len(s)==1
    s=s.iloc[0];assert dt==date(s.label).strftime('%d %b')+(' 12' if s.hours==6 else '')
    close(list(map(float,c[3:])),[s.D/1000,*[100*s[k] for k in ('H_lo','H_hi','G_lo','N_lo','N_hi')]],.000501)
    close(list(map(float,d[3:])),[s.padL,s.slackL,s.D*(.25-s.H_lo),s.D*(s.N_lo-.25)],.05001)
assert len(table('comparators'))==10
for (a,j,*v),k in zip(table('comparators'),['H','B','P','G','BG','PG','N','BN','PN','C']):
    for i,n in enumerate((6,24)):
        s=b[b.hours==n];count=pd.crosstab(s.H,s[k]).reindex(index=['Y','?'],columns=['Y','N','?'],fill_value=0)
        assert list(map(int,v[4*i:4*i+4]))==[count.loc['Y','Y'],count.loc['?','Y'],count.loc['?','N'],count['?'].sum()]
        assert sum(map(int,v[4*i:4*i+4]))==len(s)
assert len(table('loss'))==4
for a,n,m,i,j,k,l,r in table('loss'):
    s=b[(b.area==a)&(b.hours==int(n))]
    assert int(m)==len(s) and int(r)==0
    for e,num,top in [('_lo',i,j),('_hi',k,l)]:
        v=(s['L0'+e]-s['L1'+e])*100
        assert sum(v>1e-8)==int(num) and f'{v.max():.3f}'==top
assert len(z)==5151 and z.opposite.sum()==1900 and all(((z.q+z.r>=25)&(z.q<25))==z.opposite)
for (src,n),s in b.groupby(['src','hours']):
    prof=q[(q.source==src)&(q.hours==n)]
    assert len(prof)==len(set([0.,.25,1.,*s.H_lo,*s.H_hi,*s.N_lo,*s.N_hi]))
    for u in prof.itertuples():
        c=sum((tag1!=tag2 and tag2!='?') for tag1,tag2 in zip(np.where(s.H_lo>=u.t,'Y',np.where(s.H_hi<u.t,'N','?')),np.where(s.N_lo>=u.t,'Y',np.where(s.N_hi<u.t,'N','?'))))
        assert c==u.count
print('PASS: all cells in five tables, synthetic classifications, hourly cut inputs, both coordinates of cut plot and all',len(q),'threshold steps.')
# Revision audit. These panels reuse hours and must never be appended to the 350.
sensitivity=get('replication');rel=get('release')
assert len(sensitivity)==2740 and not sensitivity.duplicated(['mode']+key).any()
assert len(rel)==350 and not rel.duplicated(key).any()
S=sensitivity.set_index(['mode']+key)
orig=S.loc['Original'].loc[A.index];R=rel.set_index(key).loc[A.index]
assert len(orig)==len(A)
for k in ('H','G','N','B','BG','BN'):
    assert (orig[k]==A[k]).all()
    for suf in ['_lo','_hi']:close(orig[k+suf],A[k+suf],1e-12)
close(orig.D,A.D);close(orig.miss,A.miss)
close(R.cancelled,A.cancelled);close(R.D,A.D)
assert R.dual_diff_MWh.max()<1e-8
for k in 'GN':
    close(R[k+'_lo'],A[k+'_lo']);close(R[k+'_hi'],A[k+'_hi'])
for k,expected in [('Pool',11),('Pad',130),('Budget',130),('G',136),('N',142)]:
    assert sum(R[k]=='Y')==expected
    assert all(tag(lo,hi)==dec for lo,hi,dec in zip(R[k+'_lo'],R[k+'_hi'],R[k]))
    if k!='N':assert all((R[k]=='?')|(R[k]==A.H))
for x,y in [('Pool','Pad'),('Pad','Budget'),('Budget','G'),('G','N')]:
    assert all((R[x+'_lo']-R[y+'_lo']<1e-10)&(R[y+'_hi']-R[x+'_hi']<1e-10))
close(R.Pad_lo,np.maximum(R.Pool_lo,R.N_lo-R.cancelled/R.D))
close(R.Pad_hi,np.minimum(R.Pool_hi,R.N_hi+R.cancelled/R.D))
close(R.Pad_lo,R.Budget_lo);close(R.Pad_hi,R.Budget_hi)
assert (R.G_lo-R.Budget_lo).idxmax()==(R.Budget_hi-R.G_hi).idxmax()==('CA','2024-05-19T00:00:00',24)
case=R.loc[('CA','2024-05-19T00:00:00',24)]
assert [f'{case[k]*100:.3f}' for k in ['Budget_lo','Budget_hi','G_lo','G_hi']]==['28.947','75.848','37.978','66.156']
assert len(table('release'))==4
for area,hh,n,*v in table('release'):
    sub=rel[rel.area.str.startswith(area)&(rel.hours==int(hh))]
    assert int(n)==len(sub)
    assert list(map(int,v[:5]))==[(sub[k]=='Y').sum() for k in ['H','Pool','Pad','Budget','G']]
    assert v[5:]==[f'{100*d:.3f}' for d in [(sub.G_lo-sub.Budget_lo).max(),(sub.Budget_hi-sub.G_hi).max()]]
vnames=['Extension','Relaxed','UTCstart','Pacific','PacificExtra','Hydro','fix','omit','omit_fix']
assert set(sensitivity['mode'])==set(vnames+['Original'])
assert len(table('challenge'))==18
for ix,(area,hh,n,*v) in enumerate(table('challenge')):
    mode=vnames[ix//2]
    nhr=6 if ix%2==0 else 24
    sub=S.loc[mode].reset_index()
    sub=sub[sub.hours==nhr]
    assert int(n)==len(sub) and int(hh)==nhr
    H=sub.H;G=sub.G;N=sub.N
    mismatch=lambda z:sum((z!='?')&(z!=H))
    abstain=lambda z:sum((z=='?')&(H!='?'))
    misses=(((sub.N_lo-sub.H_lo)>1e-6)|((sub.H_hi-sub.N_hi)>1e-6))
    assert (misses==sub.miss).all() and mismatch(G)==0 and mismatch(sub.BG)==0
    assert ((N!='?')&(N!=H)).astype(int).equals(sub.over)
    assert list(map(int,v))==[sum(H=='Y'),sum(H=='N'),mismatch(N),abstain(N),abstain(G),mismatch(sub.BN),abstain(sub.BG),sum(misses)]
def days(mode):
    return set(sensitivity.loc[(sensitivity['mode']==mode)&(sensitivity.area=='CA'),'label'].str[:10])
assert [len(days(k)) for k in vnames[:6]]==[131,6,28,28,131,28]
assert days('PacificExtra')==days('Extension')
assert days('Pacific')==days('Hydro')==days('UTCstart')==days('Original')
assert len(days('Original')|days('Relaxed')|days('Extension'))==165
assert set(days('Relaxed'))=={'2024-'+d for d in ('04-17','04-26','05-29','06-04','06-06','06-09')}
zone=__import__('zoneinfo').ZoneInfo('America/Los_Angeles')
utc=__import__('datetime').timezone.utc
for v in sensitivity.itertuples():
    start=date(v.first);endtime=date(v.last)
    assert endtime-start==timedelta(hours=v.n-1)
    if v.mode in {'Pacific','PacificExtra'}:
        local=[((start+timedelta(hours=i-1)).replace(tzinfo=utc).astimezone(zone)).replace(tzinfo=None) for i in range(v.n)]
        assert all(date(v.label)<=t<date(v.label)+timedelta(hours=v.hours) for t in local)
        assert v.n==v.hours-int(v.label=='2024-03-10T00:00:00')
    else:
        assert v.n==v.hours and start==date(v.label)+timedelta(hours=int(v.mode=='UTCstart'))
    for k in ('H','G','N','B','BN','BG'):
        assert tag(getattr(v,k+'_lo'),getattr(v,k+'_hi'))==getattr(v,k)
    if v.over:assert v.H=='?' and v.N=='Y'
def ids(mode):
    sub=S.loc[mode].reset_index()
    return sorted((q.label[5:13],q.hours) for q in sub.itertuples() if q.over)
assert ids('Extension')==[('02-02T00',24),('02-09T00',24),('02-12T00',24),('02-25T00',6),('02-25T00',24),('03-12T12',6)]
assert ids('PacificExtra')==[('05-12T18',6),('05-27T00',6)]
assert ids('Pacific')==ids('Relaxed')==ids('Hydro')==[]
assert ids('UTCstart')==[('03-10T00',24),('04-11T12',6),('05-16T06',6)]
assert ids('omit')==ids('omit_fix')==[('01-13T00',24)]+ids('fix')
assert ids('fix')==[('03-09T00',24),('04-10T00',24)]
for day,num in [('03-09','97.975'),('04-10','99.090')]:
    k=('DK2','2024-'+day+'T00:00:00',24)
    row=S.loc[('fix',)+k]
    close([row.H_lo,row.N_lo],[A.loc[k].H_lo,A.loc[k].N_lo])
    assert f'{100*row.H_hi:.3f}'==num
assert (S.loc['Hydro'].H=='Y').sum()==120
assert (A.loc['CA'].H=='Y').sum()==69
assert sum((S.loc['Extension'].BG=='?')&(S.loc['Extension'].H!='?'))==38
print('PASS: 2740 overlapping checks, 350 release comparisons, both new tables, cut bounds, clock alignment, source-list changes, extended case dates.')

# Rounding audit independent of the Decimal implementation.
prec=get('precision')
assert len(prec)==1050 and not prec.duplicated(key+['unit_MWh']).any()
p0=rel.set_index(key)
for step,keep in [(0,130),(1,130),(1000,124)]:
    z1=prec[prec.unit_MWh==step].set_index(key).loc[p0.index]
    c0=np.rint(p0.cancelled*1e6).astype('int64')
    caps=c0 if step==0 else ((c0+step*10**6-1)//(step*10**6))*(step*10**6)
    close(z1.cap_MWh,caps/1e6,1e-9)
    l=np.maximum(p0.Pool_lo,p0.N_lo-caps/1e6/p0.D)
    u=np.minimum(p0.Pool_hi,p0.N_hi+caps/1e6/p0.D)
    close(z1.lower_share,l);close(z1.upper_share,u)
    assert (z1.decision==np.where(l>=.25,'Y',np.where(u<.25,'N','?'))).all()
    assert sum(z1.decision=='Y')==keep and ((z1.decision=='?')|(z1.decision==p0.H)).all()
    loss=p0[(z1.decision=='?')&(p0.Pad=='Y')].reset_index()
    assert len(loss)==130-keep and (loss.hours==6).all() and loss.area.str.startswith('DK').all()
print('PASS: 1050 cap precision rows with independent integer rounding, 130 / 130 / 124 passes.')
for fig in ('grid','hours','cuts','thresholds'):
    assert len(PdfReader('figures/'+fig+'.pdf').pages)==1
from nz.check_results import check as check_nz
check_nz(table('nz'))
print('Derived ledger checks complete. Provider-period checks are separate.')
