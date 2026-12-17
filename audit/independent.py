"""Independent rebuild of electricity accounts from provider files. Run from project root.
Only standard library (use the IANA timezone database). No manuscript estimator imports.
All amounts are integer micro-MWh. Columns are indexed by node and unordered line.
"""
import csv, json, hashlib, datetime as dt
from collections import Counter, defaultdict, deque
from pathlib import Path
from zoneinfo import ZoneInfo
from decimal import Decimal as Dec
from typing import NamedTuple
U=10**6
A=('BANC','CISO','IID','LDWP','TIDC')
weeks=[dt.date(2024,m,d) for m,d in [(1,8),(3,4),(4,8),(5,13)]]
initial={w+dt.timedelta(days=j) for w in weeks for j in range(7)}
HOUR=dt.timedelta(hours=1)
def micro(n):return int(round(Dec(n or 0)*U))
def filehash(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verified(p):
    name=Path(p).as_posix()
    assert dict(reversed(line.split('  ',1)) for line in Path('inputs.sha256').read_text(encoding='utf-8-sig').splitlines())[name]==filehash(p)
def save(name,rows):
    with open('results/'+name+'.csv','w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def verdict(l,u,d):return 'Y' if 4*l>=d else ('N' if 4*u<d else '?')
class Account(NamedTuple):
    # load available for allocation, designated injections, unrestricted injections,
    # other exits, fixed on-site designated, all fixed load, forward and reverse flows
    d:tuple;c:tuple;b:tuple;x:tuple;fixed:tuple;held:tuple;plus:tuple;minus:tuple
def combined(seq):
    return Account(*(tuple(map(sum,zip(*col))) for col in zip(*seq)))
def signed(a):
    return a._replace(plus=tuple(max(0,v-w) for v,w in zip(a.plus,a.minus)),
        minus=tuple(max(0,w-v) for v,w in zip(a.plus,a.minus)))
def totalin(a,edges):
    g=[d+x for d,x in zip(a.d,a.x)]
    for (i,j),v,w in zip(edges,a.plus,a.minus):
        g[i]+=v-w;g[j]-=v-w
    assert all(z>=y+b>=0 for z,y,b in zip(g,a.c,a.b))
    return g
def target(a,T):return sum(a.d[i]+a.held[i] for i in T)
def getUS(extra=False,hydro=False):
    path='processed/EIA930_2024_Jan_Jun_elec.csv'
    verified(path)
    with open(path,newline='') as f:
        reader=csv.reader(f)
        header=next(reader)
        col={s:k for k,s in enumerate(header)}
        assert len(col)==len(header)
        names=sorted(s[2:-2] for s in header if s.startswith('E_') and s.endswith('_D'))
        n=len(names)
        fuel=[[col['E_'+i+'_'+tech] for tech in (('NUC','WND','SUN','WAT') if hydro else ('NUC','WND','SUN')) if 'E_'+i+'_'+tech in col and 'E_'+i+'_SUN' in col] for i in names]
        assert sorted(map(len,fuel))==[0]*8+[4 if hydro else 3]*61
        pairs=[(i,j) for i in range(n) for j in range(i+1,n) if 'E_'+names[i]+'-'+names[j]+'_ID' in col]
        assert len(pairs)==153 and len(names)==69
        def edge(i,j):return col['E_'+names[i]+'-'+names[j]+'_ID']
        both=[(edge(i,j),edge(j,i)) for i,j in pairs]
        areas=[col['E_'+name+'_D'] for name in names]
        power=[col['E_'+name+'_NG'] for name in names]
        out={};zeros=(0,)*n
        worst=0;asper=0;fail=[];exceeded={}
        for row in reader:
            t=dt.datetime.fromisoformat(row[0])
            assert t not in out and not (t.minute or t.second)
            if hydro and t.date() not in initial:continue
            if any(not row[i] for i in areas+power+sum(fuel,[])+[k for ij in both for k in ij]):
                fail.append((str(t),'empty input'));continue
            d=tuple(micro(row[i]) for i in areas)
            c=tuple(micro(sum(Dec(row[i]) for i in jj)) for jj in fuel)
            v=[micro(row[i]) for i,j in both]
            asper=max(asper,max(abs(float(row[i])+float(row[j])) for i,j in both))
            a=Account(d,c,zeros,zeros,zeros,zeros,tuple(max(0,q) for q in v),tuple(max(0,-q) for q in v))
            try:
                delta=max(abs(micro(row[j])-z) for j,z in zip(power,totalin(a,pairs)))
                if delta>200:
                    delta_by_node=[abs(micro(row[j])-z) for j,z in zip(power,totalin(a,pairs))]
                    exceeded[t]=[names[delta_by_node.index(delta)],delta]
                assert delta<=1000 and min(d+c)>=0
            except AssertionError:
                fail.append((str(t),'inadmissible balance or negative'));continue
            worst=max(worst,delta)
            out[t]=a
    print('US rows',len(out),'invalid',len(fail),fail[:12],'max closure micro-MWh',worst,'max reciprocal MWh',asper)
    if fail: print('full exclusions',fail)
    print('Over original limit (node and absolute micro-MWh)',[(str(k),v) for k,v in exceeded.items()])
    assert not fail
    if hydro:assert len(out)==672 and not exceeded
    else:assert len(exceeded)==6 and len(out)==3986
    ret=out,pairs,tuple(names.index(i) for i in A)
    return (ret,exceeded) if extra else ret
def getDK():
    dk={};top=0
    for sub in ['Jan','Mar','']:
        def data(name):
            p=Path('denmark',sub,name+'.json');verified(p)
            rec=json.loads(p.read_text(),parse_float=Dec)['records']
            z={}
            for r in rec:
                t=dt.datetime.fromisoformat(r['HourUTC']).replace(tzinfo=dt.timezone.utc)
                j=t.astimezone(ZoneInfo('Europe/Copenhagen')).replace(tzinfo=None)
                assert j.isoformat()==r['HourDK']
                z[j,r['PriceArea']]=r
            assert len(z)==len(rec)==336
            return z
        p=data('ProductionConsumptionSettlement');ext=data('ForeignExchange')
        assert p.keys()==ext.keys()
        for t in sorted({q[0] for q in p}):
            assert t not in dk
            r=[p[t,z] for z in ['DK1','DK2']]
            e=[ext[t,z] for z in ['DK1','DK2']]
            def column(k):return tuple(micro(s[k]) for s in r)
            d=column('GrossConsumptionMWh')
            loc=column('LocalPowerSelfConMWh');sol=column('SolarPowerSelfConMWh')
            c=tuple(sum(micro(v) for k,v in s.items() if 'Wind' in k or 'Solar' in k) for s in r)
            o=tuple(sum(micro(s[k]) for k in ('LocalPowerMWh','CentralPowerMWh','CommercialPowerMWh','LocalPowerSelfConMWh','HydroPowerMWh','UnknownProdMWh')) for s in r)
            f=column('ExchangeGreatBelt_MWh')
            imp,exp=[tuple(sign*sum(micro(v) for k,v in s.items() if wd in k) for s in e) for wd,sign in [('Import',1),('Export',-1)]]
            exit=tuple(exp[j]-f[j]+max(f[j],0)-max(f[1-j],0) for j in (0,1))
            for j in (0,1):
                assert imp[j]-exp[j]+f[j]==sum(micro(v) for k,v in r[j].items() if k.startswith('Exchange'))
            assert max(f)<=-min(f) and min(d+c+imp+exit+loc+sol)>=0
            a=Account(d,c,imp,exit,(0,0),(0,0),(max(f[1],0),),(max(f[0],0),))
            g=totalin(a,[(0,1)])
            top=max(top,max(abs(g[i]-imp[i]-c[i]-o[i]) for i in (0,1)))
            dk[t]=(a,loc,sol)
    assert len(dk)==504 and top<=6
    print('DK pairs',len(dk),'max closure micro-MWh',top)
    return dk
def variant(data,mode):
    a,local,solar=data
    if mode=='Original':return a
    remove='omit' in mode
    lock='fix' in mode
    def sub(q,r):return tuple(z-y for z,y in zip(q,r))
    c=sub(a.c,solar) if lock else a.c
    d=sub(a.d,local)
    if lock:d=sub(d,solar)
    assert min(c+d)>=0
    result=a._replace(d=d,c=c,fixed=solar if lock else (0,0),
                   held=tuple(a.d[i]-d[i]-(local[i] if remove else 0) for i in [0,1]))
    totalin(result,[(0,1)])
    return result

def maxdelivery(supply,load,edges,a):
    # Blocking paths on the residual level graph, no LP or external flow library.
    m=len(load);src=m;dst=m+1
    adj=[{} for _ in range(m+2)]
    def add(i,j,q):
        if not q:return
        adj[i][j]=q
        adj[j].setdefault(i,0)
    for i,v in enumerate(supply):add(src,i,v)
    for i,v in enumerate(load):add(i,dst,v)
    for (i,j),p,r in zip(edges,a.plus,a.minus):
        add(i,j,p);add(j,i,r)
    value=0
    while True:
        level=[-1]*(m+2);level[src]=0;q=deque([src])
        while q:
            i=q.popleft()
            for j,w in adj[i].items():
                if w and level[j]<0:
                    level[j]=level[i]+1;q.append(j)
        if level[dst]<0:break
        # Scan the level graph; failed vertices are blocked for the remainder of the pass.
        def send(i,amount):
            if i==dst:return amount
            sent=0
            for j in adj[i]:
                cap=adj[i][j]
                if not cap or level[j]!=level[i]+1:continue
                w=send(j,min(cap,amount-sent))
                adj[i][j]-=w;adj[j][i]+=w;sent+=w
                if amount==sent:return sent
            level[i]=-1
            return sent
        push=send(src,sum(load))
        assert push>0
        value+=push
    # Independently verify maximality using final reachable-side cut.
    cut=sum(v for i,v in enumerate(supply) if level[i]<0)+sum(v for i,v in enumerate(load) if level[i]>=0)
    cut+=sum(p if level[i]>=0 else r for (i,j),p,r in zip(edges,a.plus,a.minus) if (level[i]<0)!=(level[j]<0))
    assert cut==value
    return value
def endpoints(a,E,T):
    tot=totalin(a,E)
    d=[v if i in T else 0 for i,v in enumerate(a.d)]
    shift=sum(a.fixed[i] for i in T)
    res=[]
    for s in [[v-c for v,c in zip(tot,a.c)],[c+b for c,b in zip(a.c,a.b)]]:
        m=maxdelivery(s,d,E,a)
        both=min(sum(d),sum(s),sum(s[i] for i in T)+sum(u if j in T else v for (i,j),u,v in zip(E,a.plus,a.minus) if (i in T)!=(j in T)))
        assert m<=both
        res.append((m,both))
    D=sum(d)
    ans=(shift+D-res[0][0],shift+res[1][0],shift+D-res[0][1],shift+res[1][1])
    assert 0<=ans[2]<=ans[0]<=ans[1]<=ans[3]<=target(a,T)
    return ans
def original(us,dk):
    data,E,T=us
    for area in ['CA','DK1','DK2']:
        for d in sorted(initial):
            if area!='CA' and d.month==5:continue
            for h in (6,24):
                for j in range(0,24,h):
                    k=dt.datetime.combine(d,dt.time(j));times=[k+u*HOUR for u in range(h)]
                    if area=='CA':seq=[data[t] for t in times];edges=E;tar=T
                    else:seq=[dk[t][0] for t in times];edges=[(0,1)];tar=(int(area[-1])-1,)
                    yield area,k,h,seq,edges,tar
def run():
    us,exceeded=getUS(extra=True);dk=getDK()
    data,E,T=us
    w=defaultdict(list)
    for t in sorted(data):w[t.date()].append(t)
    dates={dt.date(2024,1,1)+dt.timedelta(days=i) for i in range(167)}
    assert min(dates)==dt.date(2024,1,1) and max(dates)==dt.date(2024,6,15)
    incomplete={str(d):len(w[d]) for d in dates if len(w[d])!=24}
    print('Incomplete days',incomplete)
    assert initial.issubset({d for d in dates if len(w[d])==24})
    rows=[];cache={}
    def score(mode,area,k,h,ts,seq,edges,tar):
        def hours(t,a):
            key=(area,t,mode if area!='CA' or mode=='Hydro' else 'CA')
            if key not in cache:cache[key]=endpoints(a,edges,tar)
            return cache[key]
        y=tuple(map(sum,zip(*(hours(t,a) for t,a in zip(ts,seq)))))
        a=combined(seq);g=endpoints(a,edges,tar);n=endpoints(signed(a),edges,tar)
        D=target(a,tar)
        assert D>0 and g[0]<=min(n[0],y[0]) and max(y[1],n[1])<=g[1]
        line=dict(mode=mode,area=area,label=k.isoformat(),hours=h,n=len(seq),first=ts[0].isoformat(),last=ts[-1].isoformat(),D=D/U)
        for key,(l,u) in zip(['H','G','N','B','BG','BN'],[y[:2],g[:2],n[:2],y[2:],g[2:],n[2:]]):
            line.update({key+'_lo':l/D,key+'_hi':u/D,key:verdict(l,u,D)})
        line['over']=int(line['N']!='?' and line['N']!=line['H'])
        line['miss']=int(max(n[0]-y[0],y[1]-n[1])*U>D)
        rows.append(line)
    for d in sorted(dates):
        if len(w[d])!=24:continue
        for h in (6,24):
            for j in range(0,24,h):
                ts=w[d][j:j+h]
                score('Original' if d in initial else ('Relaxed' if any(q.date()==d for q in exceeded) else 'Extension'),'CA',ts[0],h,ts,[data[t] for t in ts],E,T)
    for mode,z in [('UTCstart',dt.timezone.utc),('Pacific',ZoneInfo('America/Los_Angeles'))]:
        for h in [6,24]:
            groups=defaultdict(list)
            for t in sorted(data):
                s=(t-HOUR).replace(tzinfo=dt.timezone.utc).astimezone(z)
                if s.date() in initial or (mode=='Pacific' and s.date() in w and len(w[s.date()])==24 and not any(u.date()==s.date() for u in exceeded)):groups[s.replace(tzinfo=None,hour=(s.hour//h)*h)].append(t)
            assert len(groups)==(28 if mode=='UTCstart' else 159)*24//h
            for k,ts in sorted(groups.items()):
                assert len(ts)==h-int(mode=='Pacific' and k.date()==dt.date(2024,3,10) and k.hour==0)
                assert not set(exceeded).intersection(ts)
                score(mode if k.date() in initial else 'PacificExtra','CA',k,h,ts,[data[t] for t in ts],E,T)
    hydro,EE,TT=getUS(hydro=True)
    assert (EE,TT)==(E,T)
    for d in sorted(initial):
        for h in (6,24):
            for j in range(0,24,h):
                ts=w[d][j:j+h]
                score('Hydro','CA',ts[0],h,ts,[hydro[t] for t in ts],E,T)
    for mode in ['Original','omit','fix','omit_fix']:
        for area in ('DK1','DK2'):
            for t in sorted(dk):
                for h in [6,24]:
                    if t.hour%h:continue
                    ts=[t+i*HOUR for i in range(h)]
                    score(mode,area,t,h,ts,[variant(dk[key],mode) for key in ts],[(0,1)],(int(area[-1])-1,))
    # Open the study results only after all scoring is complete.
    with open('results/blocks.csv',newline='') as f:
        base={(r['area'],r['label'],int(r['hours'])):r for r in csv.DictReader(f)}
    keys=set();maxerr=0
    for r in rows:
        if r['mode']!='Original':continue
        k=r['area'],r['label'],r['hours']
        assert k not in keys;keys.add(k);x=base[k]
        assert r['D']==float(x['D']) and r['miss']==int(x['miss'])
        for j in ['H','G','N','B','BG','BN']:
            assert r[j]==x[j]
            for suffix in ['_lo','_hi']:
                maxerr=max(maxerr,abs(r[j+suffix]-float(x[j+suffix])))
    assert len(keys)==350 and keys==set(base) and maxerr<1e-12
    print('Verified',len(keys),'blocks x 6 rules x 2 endpoints, max share error',maxerr)
    save('replication',rows)
    for mode,h in sorted(set((r['mode'],r['hours']) for r in rows)):
        rr=[r for r in rows if (r['mode'],r['hours'])==(mode,h)]
        print(mode,h,len(rr),'H',dict(Counter(r['H'] for r in rr)),'G',dict(Counter(r['G'] for r in rr)),'N over',dict(Counter(r['N'] for r in rr if r['over'])),'miss',sum(r['miss'] for r in rr),'events',[(r['area'],r['label'][:13]) for r in rr if r['over']])
if __name__=='__main__':run()
