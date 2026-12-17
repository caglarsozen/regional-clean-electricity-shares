"""Separate build from raw strings, with no imports from the production analysis.
Exhaustive two-vertex cut enumeration, independent signed-label feasibility and
a matrix solve for proportional sharing. Units are kWh throughout.
"""
from pathlib import Path
import json, csv, hashlib, datetime as dt
from collections import defaultdict,Counter
from zoneinfo import ZoneInfo
import numpy as np
home=Path(__file__).resolve().parent
src=home/'source'
out=home.parent/'results'
assert __debug__
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p,encoding='utf-8-sig'):
    with p.open(encoding=encoding,newline='') as f: yield from csv.DictReader(f)
meta=json.loads((home/'manifest.json').read_text())
assert len(meta)==25 and all(sha(src/k)==v['sha256'] for k,v in meta.items())
iso=['NI','SI']
place=defaultdict(set)
valid=defaultdict(list)
for row in rows(next(src.glob('*NetworkSupply*')),encoding='latin1'):
    code=row['POC code']
    place[code].add(row['Island'])
    valid[code].append((row['Start date'],row['End date'] or '9999-12-31'))
tz=ZoneInfo('Pacific/Auckland')
def allspans():
    dates={}
    d=dt.date(2025,1,1)
    while d<dt.date(2025,7,1):
        start=dt.datetime.combine(d,dt.time(),tz)
        end=start+dt.timedelta(days=1)
        dates[str(d)]=[dt.datetime.fromtimestamp(t,tz) for t in range(int(start.timestamp()),int(end.timestamp()),1800)]
        d+=dt.timedelta(days=1)
    return dates
spans=allspans()
def parse(r):
    day=r['Trading_Date']
    v=[]
    for q in range(1,51):
        raw=r['TP'+str(q)]
        if q>len(spans[day]):assert not raw
        else:
            a,dot,b=raw.partition('.')
            assert a.isdigit() and not b.strip('0')
            v.append(int(a))
    return np.asarray(v,dtype=np.int64)
# Reconstruct using only each calendar month's official records and exact POC codes.
totals=defaultdict(Counter)
gaps=Counter()
account={}
for month in range(202501,202507):
    book=defaultdict(dict)
    terminal={}
    for suffix in ['Grid_import','Grid_export','HVDC_flows','Generation_MD']:
        for r in rows(src/f'{month}_{suffix}.csv'):
            day=r['Trading_Date']
            assert day[:7].replace('-','')==str(month)
            site=r.get('POC') or r['POC_Code']
            q=parse(r)
            if suffix=='HVDC_flows':
                assert r['Generation_Type']=='DC' and r['Unit_Measure']=='kWh'
                j={'HAY2201':0,'BEN2201':1}[site]
                name=(day,j,r['Flow_Direction'])
                assert name not in terminal
                terminal[name]=q
                continue
            assert len(place[site])==1
            j=iso.index(next(iter(place[site])))
            if not any(a<=day<=b for a,b in valid[site]):gaps[site]+=1
            if site not in book[day]:book[day][site]=np.zeros((5,len(q)),dtype=np.int64)
            rsite=book[day][site]
            if suffix=='Generation_MD':
                tech=r['Tech_Code'].upper()
                # Independent technology check, instead of relying on Fuel_Code spellings.
                if tech in {'WIND','PV','SOLAR'}:k=2
                elif tech in {'HYD','HYDRO','GEO'}:k=3
                else:
                    assert tech in {'BAT','THRML','COGEN'}
                    k=4
            else:
                k=int(suffix=='Grid_export')
                assert r['Flow_Direction']=='IX'[k] and r['Generation_Type']!='DC' and r['Unit_Measure']=='kWh'
            rsite[k]+=q
    for day,sites in book.items():
        a=np.zeros((len(spans[day]),2,12),dtype=np.int64)
        for code,s in sites.items():
            k=iso.index(next(iter(place[code])))
            m,d,w,h,r=s
            e=w+h+r
            a[:,k,0]+=m
            a[:,k,1]+=d
            sums=totals[code]
            for name,q in zip(['meter','offtake','estimate','surplus','missing'],[m,d,e,(e-m).clip(min=0),(m-e).clip(min=0)]):sums[name]+=int(q.sum())
            for j,fuel in enumerate([w,w+h]):
                # Extremes by allowing the excess mapped generation to be all designated or all other.
                a[:,k,4+2*j]+=(fuel-(e-m).clip(min=0)).clip(min=0)
                a[:,k,5+2*j]+=m-((e-fuel)-(e-m).clip(min=0)).clip(min=0)
                a[:,k,8+2*j]+=np.where(m==e,fuel,0)
                a[:,k,9+2*j]+=np.where(m==e,fuel,m)
        for j in range(2):
            a[:,j,2]=terminal[day,j,'I']
            a[:,j,3]=terminal[day,j,'X']
        account[day]=a
assert set(account)==set(spans)
print('Register date gaps by site (any register row required)',dict(gaps))
nrows=0
for r in rows(out/'nz_sites.csv'):
    k=r['POC']
    assert place[k]=={r['island']}
    assert all(int(r[c])==v for c,v in totals.pop(k).items())
    nrows+=1
assert not totals
print('Exact unique POC island matches',nrows)
assert nrows>200
fields=['m','d','recv','sent','WSlo','WShi','WSHGlo','WSHGhi','WSlo_s','WShi_s','WSHGlo_s','WSHGhi_s']
seen=set()
for r in rows(out/'nz_periods.csv'):
    day,t,j=r['date'],int(r['tp'])-1,iso.index(r['island'])
    stamp=spans[day][t]
    assert stamp.strftime('%H:%M%z')==r['local'] and stamp.hour//6*6==int(r['start'])
    assert (day,t,j) not in seen
    seen.add((day,t,j))
    a=account[day][t]
    assert [int(r[c]) for c in fields]==a[j].tolist()
    m,d,i,s=a[j,:4]
    assert int(r['link'])==s-a[1-j,2]>=0 and int(r['grid'])==m+i-s-d>=0
    assert int(r['x'])==m+i-a[1-j,2]-d>=0
assert len(seen)==2*sum(map(len,spans.values()))==17380
print('Reconstructed island-periods',len(seen))
def pool(array):
    b=array.sum(0)
    signed=b[0,2]-b[1,2]
    b[0,2]=max(signed,0)
    b[1,2]=max(-signed,0)
    return b
def enumerate_all(v):
    global audited
    audited+=1
    (m,d,i,l,u),(n,e,o,w,h)=v.tolist()
    x,y=m+i-o-d,n+o-i-e
    assert min(x,y)>=0
    # z is net north-to-south designated flow. Feasible intervals intersect.
    left=max(-i,l-d-x,-h)
    right=min(o,u,e+y-w)
    assert left<=right
    result=[(max(0,l-right-x),min(d,u-left)),(max(0,w+left-y),min(e,h+right))]
    for j in range(2):
        def four(a,b):
            # Source side subsets of the two islands: empty, NI, SI, both.
            D=d if j==0 else 0
            E=e if j==1 else 0
            return min(a+b,b+o+D,a+i+E,D+E)
        assert result[j]==((d,e)[j]-four(m-l,n-w),four(u,h))
    mix=np.linalg.solve([[d+x+o,-i],[-o,e+y+i]],[[l,u],[w,h]])*np.array([[d],[e]])
    return np.column_stack([result,mix])
def status(lo,hi,d):
    return '-' if hi<d/4 else '?' if lo<d/4 else '+'
errors=[]
checked=audited=0
near=[]
for s,file in enumerate(['nz_blocks','nz_stress']):
    lookup={}
    for r in rows(out/(file+'.csv')):
        k=r['date'],int(r['start']),r['source'],r['target']
        assert k not in lookup
        lookup[k]=r
    for day,a in account.items():
        which=np.array([t.hour//6*6 for t in spans[day]])
        for z,lab in enumerate(['WS','WSHG']):
            idx=4+s*4+2*z
            half=a[:,:,[0,1,2,idx,idx+1]]
            hour=np.array([pool(half[k:k+2]) for k in range(0,len(a),2)])
            jval=np.array([enumerate_all(v) for v in half])
            hval=np.array([enumerate_all(v) for v in hour])
            for t in [-1,0,6,12,18]:
                mask=(which==t)|(t==-1)
                hours=mask[::2]
                part=half[mask]
                gross=part.sum(0)
                g=hour[hours].sum(0)
                pairs=gross[:,2].min()
                tp=part[:,:,2].min(1).sum()
                across=g[:,2].min()
                vals=dict(J=jval[mask].sum(0),H=hval[hours].sum(0),G=enumerate_all(g),N=enumerate_all(pool(part)),G30=enumerate_all(gross))
                for j in [0,1]:
                    k=day,t,lab,iso[j]
                    r=lookup.pop(k)
                    d=int(r['d'])
                    assert d==gross[j,1] and int(r['hours'])*2==len(part)
                    assert [int(r[b]) for b in ['within','halves','across','received','exported']]==[tp,pairs-tp-across,across,gross[j,2],gross[1-j,2]]
                    for name,v in vals.items():
                        l,u,p,q=v[j]
                        assert (l,u)==(int(r[name+'l']),int(r[name+'u']))
                        assert r[name]==status(l,u,d) and r[name+'p']==status(p,q,d)
                        errors.extend([abs(p-float(r[name+'pl'])),abs(q-float(r[name+'pu']))])
                        near.append(min(abs(p-.25*d),abs(q-.25*d)))
                        checked+=1
    assert not lookup
assert max(errors)<1e-5 and min(near)>1e-5 and checked==36200
report=dict(sites=nrows,register_date_gaps=dict(gaps),island_periods=len(seen),two_node_accounts=audited,
            block_intervals_each_model_both_scenarios=checked,max_free_error_kWh=0,max_mixing_error_kWh=max(errors),
            nearest_mixing_endpoint_to_threshold_kWh=min(near),manifest_sha256=sha(home/'manifest.json'),
            verified_files={p.name:sha(p) for p in sorted(out.glob('nz_*.csv')) if 'summary' not in p.name})
print(json.dumps(report,indent=2))
(home.parent/'audit/nz_verification.json').write_text(json.dumps(report,indent=2)+'\n')
