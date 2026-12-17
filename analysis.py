"""Second calculation from archived inputs. MWh x 1e6 integers; direct conservation LP as a cross-check."""
import csv, json, re, itertools
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from collections import Counter,defaultdict
import numpy as np
import networkx as nx
from scipy.optimize import linprog

S=10**6
def unit(v): return round(float(v or 0)*S)
def save(name,rows):
    with open('results/'+name+'.csv','w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(rows[0])); w.writeheader(); w.writerows(rows)
def tag(l,u,d):return 'Y' if 4*l>=d else 'N' if 4*u<d else '?'
def tt(p):return tag(*p[:3])
def report(p):return np.round(np.array(p[:2])*100/p[2],6)
def sumdict(items):
    a=defaultdict(int)
    for item in items:
        for k,v in item.items():a[k]+=v
    return dict(a)
def agg(seq,net=False):
    g,c,i,d,x,z,f=map(sumdict,zip(*seq))
    if net:f={(a,b):v-f.get((b,a),0) for (a,b),v in f.items() if v>f.get((b,a),0)}
    return g,c,i,d,x,z,f
stats=defaultdict(list)
def close(g,c,i,d,x,z,f,k):
    e={a:g[a]+i[a]-d[a]-x[a]-z[a] for a in g}
    for (a,b),v in f.items():e[a]-=v;e[b]+=v
    stats[k+'_balance_change'].extend(map(abs,e.values()))
    g={a:v-e[a] for a,v in g.items()}
    assert max(map(abs,e.values()))<=200 and min(g[a]-c[a] for a in g)>=0
    assert all(min(v.values(),default=0)>=0 for v in (c,i,d,x,z,f))
    return g,c,i,d,x,z,f
CA=('BANC','CISO','IID','LDWP','TIDC')
DK=('DK1','DK2')
weeks=['2024-01-08','2024-03-04','2024-04-08','2024-05-13']
def calendar(w):return [datetime.fromisoformat(w)+timedelta(hours=j) for j in range(168)]
def usa():
    with open('processed/EIA930_2024_Jan_Jun_elec.csv') as h:
        R=csv.DictReader(h)
        areas=[v[2:-3] for v in R.fieldnames if v.startswith('E_') and v.endswith('_NG')]
        pairs=sorted({tuple(sorted(m.groups())) for k in R.fieldnames if (m:=re.fullmatch(r'E_(\w+)-(\w+)_ID',k))})
        fuel=('SUN','WND','NUC')
        foreign={a for a in areas if all(f'E_{a}_{b}' not in R.fieldnames for b in fuel)}
        assert len(areas)==69 and len(pairs)==153 and len(foreign)==8
        need=set(t for w in weeks for t in calendar(w))
        u={};zero=dict.fromkeys(areas,0)
        for r in R:
            t=datetime.fromisoformat(r['period'])
            if t not in need: continue
            assert t not in u
            g={a:unit(r[f'E_{a}_NG']) for a in areas}
            d={a:unit(r[f'E_{a}_D']) for a in areas}
            c={a:0 if a in foreign else unit(sum(float(r[f'E_{a}_{b}']) for b in fuel)) for a in areas}
            f={}
            for a,b in pairs:
                v,h=r.get(f'E_{a}-{b}_ID'),r.get(f'E_{b}-{a}_ID')
                assert v or h
                if v and h:stats['US_anti'].append(abs(float(v)+float(h)))
                q=unit(v) if v else -unit(h)
                if q:f[(a,b) if q>0 else (b,a)]=abs(q)
            u[t]=close(g,c,zero,d,zero,zero,f,'US')
        assert set(u)==need
        return u,foreign
def denmark(w,sub):
    def read(s):
        rec=json.loads(Path('denmark',sub,s+'.json').read_text())['records']
        assert len(rec)==336
        m={}
        for r in rec:
            t=datetime.fromisoformat(r['HourUTC']+'+00:00').astimezone(ZoneInfo('Europe/Copenhagen')).replace(tzinfo=None)
            assert t==datetime.fromisoformat(r['HourDK'])
            m[t,r['PriceArea']]=r
        assert set(m)==set(itertools.product(calendar(w),DK))
        return m
    prod=read('ProductionConsumptionSettlement'); ext=read('ForeignExchange')
    out={}
    for t in calendar(w):
        g,c,i,d,x,z,b,f=[{} for _ in range(8)]
        for a in DK:
            p=prod[t,a];h=ext[t,a]
            def total(r,*prefix):return sum(unit(v) for k,v in r.items() if k.startswith(prefix))
            c[a]=total(p,'OffshoreWind','OnshoreWind','SolarPower')
            g[a]=c[a]+total(p,'Central','LocalPower','Commercial','HydroPower','UnknownProd')
            d[a]=unit(p['GrossConsumptionMWh']);b[a]=unit(p['ExchangeGreatBelt_MWh'])
            i[a]=total(h,'ExchangeImport');x[a]=-total(h,'ExchangeExport')
            assert i[a]-x[a]==total(p,'Exchange')-b[a]
            z[a]=0
        if max(b.values())>0:
            v=max(b,key=b.get);u=min(b,key=b.get)
            f[u,v]=b[v];z[u]=-sum(b.values())
        else:
            z={a:-b[a] for a in DK}
        stats['DK_loss'].append(sum(z.values()))
        stats['DK_no_delivery'].append(int(not f))
        out[t]=close(g,c,i,d,x,z,f,'DK')
    return out
def relax(h,foreign):
    g,c,i,d,x,z,f=h
    return {a:0 if a in foreign else v for a,v in g.items()},c,{a:v if a in foreign else 0 for a,v in g.items()},d,x,z,f

def cuts(h,T):
    g,c,i,d,x,z,f=h
    D=sum(d[a] for a in T)
    H=nx.DiGraph()
    H.add_weighted_edges_from(((a,b,v) for (a,b),v in f.items()),weight='capacity')
    for a in T:H.add_edge(a,'-',capacity=d[a])
    def m(y):
        for a in g:H.add_edge('+',a,capacity=y[a]+i[a])
        v,(left,right)=nx.minimum_cut(H,'+','-',flow_func=nx.algorithms.flow.edmonds_karp)
        assert v==sum(H[a][b]['capacity'] for a,b in H.edges if a in left and b in right)
        return v,left-{'+'}
    low,sl=m({a:g[a]-c[a] for a in g});hi,su=m(c)
    assert 0<=D-low<=hi<=D
    return D-low,hi,D,sl,su

lp_error=[]
def direct(h,T,loss=None):
    # Variables: labelled load, export, loss, arc and unknown inflow. Full attribution, no flow dual.
    g,c,i,d,x,z,f=h;n=len(g);nodes=list(g);idx={a:j for j,a in enumerate(nodes)}
    A=np.zeros((n,4*n+len(f))); row=np.arange(n)
    for j in range(4):A[row,j*n+row]=-1 if j==3 else 1
    for k,(a,b) in enumerate(f):A[idx[a],4*n+k]=1;A[idx[b],4*n+k]=-1
    B=[(0,r[a]/S) for r in (d,x,z,i) for a in g]+[(0,v/S) for v in f.values()]
    if loss is not None:
        for j,a in enumerate(g):B[2*n+j]=(loss*z[a]/S,)*2
    cost=np.zeros(len(B));cost[[idx[a] for a in T]]=1
    b=np.array([c[a]/S for a in g])
    ans=[]
    for sign in (1,-1):
        p=linprog(sign*cost,A_eq=A,b_eq=b,bounds=B,method='highs-ds',options={'primal_feasibility_tolerance':1e-8})
        if not p.success:
            assert loss is not None and p.status==2,p.message
            return None
        assert max(abs(A@p.x-b))<2e-7
        ans.append(p.fun*sign*S)
    return ans
def compare(h,T):
    r=cuts(h,T)
    y=direct(h,T)
    lp_error.append(max(abs(y[j]-r[j])/S for j in range(2)))
    assert lp_error[-1]<1e-5
    return r
def rivals(h,T):
    g,c,i,d,x,z,f=h
    D=sum(d[a] for a in T)
    # Local plus system cuts, with uncertain source at its point of entry
    outside=sum(d.values())-D+sum(x.values())+sum(z.values())
    out=sum(v for (a,b),v in f.items() if a in T and b not in T)+sum(x[a]+z[a] for a in T)
    inc=sum(v for (a,b),v in f.items() if b in T and a not in T)
    l=max(0,sum(c.values())-outside,sum(c[a] for a in T)-out)
    u=min(D,sum(c.values())+sum(i.values()),sum(c[a]+i[a] for a in T)+inc)
    ix={a:j for j,a in enumerate(g)}
    M=np.diag([float(d[a]+x[a]+z[a]) for a in g])
    for (a,b),v in f.items():M[ix[a],ix[a]]+=v;M[ix[b],ix[a]]-=v
    R=np.array([[c[a],c[a]+i[a]] for a in g])
    p=np.linalg.solve(M,R)
    assert np.max(abs(M@p-R))<.01 and p.min()>-1e-9 and p.max()<1+1e-9
    pr=sum(d[a]*p[ix[a]] for a in T)
    return (l,u,D),(*pr,D)
def total(seq):return tuple(map(sum,zip(*(s[:3] for s in seq))))
def pad(Side,gross,net):
    return sum(v-net[-1].get((a,b),0) for (a,b),v in gross[-1].items() if a in Side and b not in Side)
def audit_cut(ledger,reference,T,S,other):
    # Direct evaluation of eq. (8) using the same signed cut at every native hour.
    v=0
    for (g,c,im,d,x,z,f),ref in zip(ledger,reference):
        k=sum(im[a]+(g[a]-c[a] if other else c[a]) for a in g if a not in S)
        k+=sum(d[a] for a in T if a in S)+sum(q for (a,b),q in f.items() if a in S and b not in S)
        m=ref[2]-ref[0] if other else ref[1]
        assert k>=m
        v+=k-m
    return v

def one(h,T,k,t):
    b=compare(h,T);base,p=rivals(h,T)
    assert base[0]<=b[0]<=p[0]+.01 and p[1]<=b[1]+.01 and b[1]<=base[1]
    r=dict(H=b[:3],B=base,P=p)
    if k=='CA':r['W']=cuts(relax(h,foreign),T)[:3]
    else:
        for key,v in [('L0',0),('L1',1)]:
            y=direct(h,T,v)
            if y is not None:r[key]=(*map(round,y),b[2])
    return r
def pack(row,dic):
    for name,(l,u,d) in dic.items():
        row[name+'_lo']=l/d;row[name+'_hi']=u/d;row[name]=tag(l,u,d)
def study(k,u,w,T):
    area='CA' if k=='CA' else T[0];times=calendar(w)
    v={t:one(u[t],T,k,t) for t in times}
    for t,r in v.items():
        h=u[t];a=area if k=='DK' else None
        line=dict(area=area,label=t.isoformat(),D=r['H'][2]/S,loss=sum(h[5].values())/S,
            signed=(h[-1].get(('DK1','DK2'),0)-h[-1].get(('DK2','DK1'),0))/S if a else '',
            L0_ok=int('L0' in r),L1_ok=int('L1' in r))
        pack(line,r)
        hours.append(line)
    for size in (6,24):
        for start in range(0,168,size):
            ts=times[start:start+size];seq=[u[t] for t in ts]
            G=agg(seq);N=agg(seq,True)
            g=compare(G,T);n=compare(N,T)
            Y={j:total(v[t][j] for t in ts) for j in sorted(set.intersection(*(set(v[t]) for t in ts)))}
            h=Y['H'];D=h[2];l=pad(n[3],G,N);r=pad(n[4],G,N)
            reference=[v[t]['H'] for t in ts]
            sigma_l=audit_cut(seq,reference,T,n[3],True)
            sigma_u=audit_cut(seq,reference,T,n[4],False)
            assert l-sigma_l==n[0]-h[0] and r-sigma_u==h[1]-n[1]
            m=(max(0,n[0]-l),min(D,n[1]+r),D)
            assert D==n[2]==g[2] and m[0]<=g[0]<=min(h[0],n[0]) and m[1]>=g[1]>=max(h[1],n[1])
            bg,pg=rivals(G,T);bn,pn=rivals(N,T)
            for p0,b0,s0 in [(pg,bg,g),(pn,bn,n)]:
                assert b0[0]<=s0[0]<=p0[0]+.01 and p0[1]<=s0[1]+.01 and s0[1]<=b0[1]
            Y.update(G=g[:3],N=n[:3],C=m,BG=bg,BN=bn,PG=pg,PN=pn)
            if k=='CA':
                Y.update(WN=cuts(relax(N,foreign),T)[:3],WG=cuts(relax(G,foreign),T)[:3])
            omitted=(sum(G[-1].values())-sum(N[-1].values()))//2
            delta=max(n[0]-h[0],h[1]-n[1],0)
            row=dict(area=area,phase='Later' if w[5:7] in ('01','03') else 'Initial',week=w,hours=size,label=ts[0].isoformat(),D=D/S,
             cancelled=omitted/S,padL=l/S,padU=r/S,slackL=sigma_l/S,slackU=sigma_u/S,
             gap_pp=100*delta/D,miss=int(delta*10**6>D),exact=int(delta>0),
             old=int(delta>1000 if k=='CA' else delta*10**6>D),over=int(tt(n)!='?' and tt(n)!=tt(h)),
             loss=sum(G[5].values())/S,cutL=' '.join(sorted(n[3])),cutU=' '.join(sorted(n[4])))
            pack(row,Y);blocks.append(row)
            if row['over']:
                print(area,ts[0],size,D/S,'H G N C B P',*[report(a) for a in (h,g,n,m,Y['B'],Y['P'])], 'pad,slack,volume',l/S,row['slackL'],omitted/S,'cut',row['cutL'])
                for t,s in zip(ts,seq):
                    a,b=v[t]['H'][:2]
                    witnesses.append(dict(area=area,block=ts[0].isoformat(),hour=t.isoformat(),D=v[t]['H'][2]/S,lo=a/S,hi=b/S,
                      outbound=sum(z for (j,i),z in s[-1].items() if j in n[3] and i not in n[3])/S,
                      inbound=sum(z for (j,i),z in s[-1].items() if j not in n[3] and i in n[3])/S))
                for (a,b),z in G[-1].items():
                    amt=z-N[-1].get((a,b),0)
                    if a in n[3] and b not in n[3] and amt>0:
                        edges.append(dict(area=area,label=ts[0].isoformat(),tail=a,head=b,forward=z/S,reverse=G[-1].get((b,a),0)/S,pad=amt/S))
def grid():
    # synthetic export r of designated energy at t=1, return r of other energy at t=2
    zero=dict(A=0,B=0);out=[]
    for r in range(101):
        f=({'A':r,'B':0},{'A':r,'B':0},zero,{'A':0,'B':r},zero,zero,{('A','B'):r})
        for q in range(101-r):
            s=({'A':100-r,'B':r},{'A':q,'B':0},zero,dict(A=100,B=0),zero,zero,{('B','A'):r})
            T=('A',)
            h=total(cuts(a,T) for a in (f,s));g=cuts(agg([f,s]),T);n=cuts(agg([f,s],True),T)
            assert h==(q,q,100) and g[:3]==(q,q+r,100) and n[:3]==(q+r,q+r,100)
            out.append(dict(r=r,q=q,H=tt(h),G=tt(g),N=tt(n),opposite=int(tt(n)!=tt(h))))
    save('synthetic',out);print('synthetic',len(out),sum(r['opposite'] for r in out))
    # Separate, no sign change: 10 sent (3 designated), 8 delivered, 2 lost
    a=(dict(A=10,B=0),dict(A=3,B=0),zero,dict(A=0,B=8),zero,dict(A=2,B=0),{('A','B'):8})
    assert compare(a,('B',))[:3]==(1,3,8)
    for j in (0,1):assert np.allclose(direct(a,('B',),j),[3-2*j]*2,atol=1e-7,rtol=0)
if __name__=='__main__':
    blocks=[];hours=[];edges=[];witnesses=[]
    U,foreign=usa()
    print('unclassified nodes:',sorted(foreign))
    for w in weeks:study('CA',U,w,CA)
    for w,sub in zip(weeks,['Jan','Mar','']):
        u=denmark(w,sub)
        for a in DK:study('DK',u,w,(a,))
    for name,rows in [('blocks',blocks),('hours',hours),('witnesses',witnesses),('crossings',edges)]:
        keys=list(dict.fromkeys(k for r in rows for k in r))
        save(name,[{k:r.get(k,'') for k in keys} for r in rows])
    print('stats',[(k,len(v),min(v),max(v),sum(v)) for k,v in stats.items()])
    print('max LP error MWh',len(lp_error),max(lp_error))
    for k in ['H','B','P','G','N','C','BG','BN','PN','PG','W','L0','L1']:
        print(k,Counter((r['H'],r[k]) for r in blocks if k in r))
    print('counts',[(k,sum(r[k] for r in blocks)) for k in ('over','miss','old','exact')])
    print('loss available',Counter((r['L0_ok'],r['L1_ok']) for r in hours if r['area']!='CA'))
    print('extra',[(r['label'],r.get('W'),r.get('WN'),r.get('L0'),r.get('L1')) for r in blocks if r['over']])
    assert len(hours)==1680 and len(blocks)==350 and sum(r['over'] for r in blocks)==4
    grid()
    # Minimal opposite outcomes and the two indistinguishable block histories.
    z=dict(A=0,B=0);a=dict(A=S,B=0);b=dict(A=0,B=S)
    for flip in [0,1]:
        flows=[(a,z if flip else a,z,b,z,z,{('A','B'):S}),
               (b,b if flip else z,z,a,z,z,{('B','A'):S})]
        T=('A',)
        assert total(compare(x,T) for x in flows)==(flip*S,flip*S,S)
        assert compare(agg(flows),T)[:3]==(0,S,S)
        assert compare(agg(flows,True),T)[:3]==((1-flip)*S,(1-flip)*S,S)
        local=[(q[0],q[1],z,q[0],z,z,{}) for q in flows]
        assert agg(local)==agg(flows,True)
        assert total(compare(x,T) for x in local)==((1-flip)*S,(1-flip)*S,S)
    print('Both unit reversals and no-transfer alternatives passed direct LP and flow checks.')

