"""LP checks from signed class flows. Also test the maximum-flow interpretation of a cancellation budget."""
import csv,datetime as dt
from collections import Counter
from functools import lru_cache
import numpy as np
from scipy.optimize import linprog
from independent import (Account,combined,signed,variant,getUS,getDK,target,totalin,
                         HOUR,U,save,verdict)
def m(a):return np.asarray(a,dtype=float)/U
def close(v,w,tol=3e-7):
    assert np.max(np.abs(np.array(v)-w))<tol,(v,w)
@lru_cache(None)
def matrices(n,E,T,budget):
    j=len(E)
    # Signed designated transfer z, non-target withdrawal net of free injections,
    # target load y, and (if needed) pair cancellation allowances.
    nt=len(T)
    size=j+n+nt+(j if budget else 0)
    A=np.zeros((n,size))
    for l,(i,k) in enumerate(E):A[i,l]=1;A[k,l]=-1
    A[:,j:j+n]=np.eye(n)
    for l,i in enumerate(T):A[i,j+n+l]=1
    obj=np.zeros(size);obj[j+n:j+n+nt]=1
    if not budget:return A,obj,None
    B=np.zeros((2*j+1,size))
    B[:j,:j]=np.eye(j);B[j:2*j,:j]=-np.eye(j)
    B[:j,-j:]=-np.eye(j);B[j:2*j,-j:]=-np.eye(j);B[-1,-j:]=1
    return A,obj,B
stats=Counter()
def solve(obj,A,b,bnds,K=None,rhs=None):
    y=linprog(obj,A_ub=K,b_ub=rhs,A_eq=A,b_eq=b,bounds=bnds,method='highs-ds',
              options={'primal_feasibility_tolerance':1e-8,'dual_feasibility_tolerance':1e-8})
    assert y.success,y.message
    close(A@y.x,b)
    if K is not None:assert np.max(K@y.x-rhs)<3e-7
    stats['programs']+=1
    return y
def primal(a,E,T,beta=None):
    n=len(a.d);j=len(E);budget=beta is not None
    A,c,K=matrices(n,tuple(E),T,budget)
    bounds=list(zip(-m(a.minus),m(a.plus))) if not budget else [(None,None)]*j
    bounds+=[(-v,w+(0 if i in T else a.d[i]/U)) for i,(v,w) in enumerate(zip(m(a.b),m(a.x)))]
    bounds+=[(0,a.d[t]/U) for t in T]
    rhs=None
    if budget:
        bounds+=[(0,None)]*j
        rhs=np.r_[m(a.plus),m(a.minus),beta/U]
    result=[]
    for sign in [1,-1]:
        p=solve(sign*c,A,m(a.c),bounds,K,rhs)
        # Reconstruct two class-specific histories, each with unidirectional use per line.
        z=p.x[:j]
        other=m(a.plus)-m(a.minus)-z
        r=(abs(z)+abs(other)-abs(z+other))/2
        if budget:assert sum(r)<=beta/U+3e-7
        else:assert np.max(r-np.minimum(m(a.plus),m(a.minus)))<3e-7
        result.append(p.fun*sign+sum(a.fixed[i] for i in T)/U)
    return np.asarray(result)
def budgetflow(a,E,T,beta):
    # Separate max flow with parallel free and paid arcs, injections and target sink.
    n=len(a.d);arcs=[]
    for (i,j),p,r in zip(E,a.plus,a.minus):
        if p:arcs.append((i,j,p,0))
        if r:arcs.append((j,i,r,0))
        arcs.extend([(i,j,beta,1),(j,i,beta,1)])
    size=len(arcs)+n+len(T)
    A=np.zeros((n,size));cost=np.zeros(size);obj=np.zeros(size)
    caps=[]
    for k,(i,j,cap,f) in enumerate(arcs):
        A[i,k]=1;A[j,k]=-1;cost[k]=f
        caps.append((0,cap/U))
    for i in range(n):A[i,len(arcs)+i]=-1
    for k,i in enumerate(T,1):A[i,-k]=1;obj[-k]=-1
    tot=totalin(a,E)
    mx=[]
    for s in [[q-c for q,c in zip(tot,a.c)],[c+b for b,c in zip(a.b,a.c)]]:
        b=caps+[(0,q/U) for q in s]+[(0,a.d[i]/U) for i in reversed(T)]
        p=solve(obj,A,np.zeros(n),b,cost[None,:],np.array([beta/U]))
        mx.append(-p.fun)
    return np.array([target(a,T)/U-mx[0],mx[1]])
def component(a,E,T):
    group=list(range(len(a.d)))
    for i,j in E:
        w=group[j];v=group[i];group=[v if q==w else q for q in group]
    tot=totalin(a,E);lo=hi=0
    for component_id in set(group):
        I=[i for i,v in enumerate(group) if v==component_id]
        d=sum(a.d[i] for i in I if i in T)
        lo+=max(0,d-sum(tot[i]-a.c[i] for i in I))
        hi+=min(d,sum(a.c[i]+a.b[i] for i in I))
    return m([lo,hi])
def release(a,E,T):
    net=signed(a);beta=sum(map(min,a.plus,a.minus))
    D=target(a,T)/U
    pooled=component(a,E,T)
    sharp=primal(net,E,T,beta)
    flow=budgetflow(net,E,T,beta)
    delta=max(abs(sharp-flow));close(sharp,flow)
    netval=primal(net,E,T)
    pad=np.array([max(pooled[0],netval[0]-beta/U),min(pooled[1],netval[1]+beta/U)])
    gross=primal(a,E,T)
    for x,y in zip([pooled,pad,sharp,gross],[pad,sharp,gross,netval]):
        assert x[0]<=y[0]+3e-7 and x[1]>=y[1]-3e-7
    line={'cancelled':beta/U,'dual_diff_MWh':float(delta)}
    for key,x in [('Pool',pooled),('Pad',pad),('Budget',sharp),('G',gross),('N',netval)]:
        assert min(abs(x-D/4))>1e-6
        line.update({key+'_lo':float(x[0]/D),key+'_hi':float(x[1]/D),key:verdict(*x,D)})
    return line
def toy():
    z=(0,0,0)
    x=Account((U,0,U),(U,0,0),z,z,z,z,(0,0),(0,0))
    E=[(0,1),(1,2)];T=(0,)
    for q in [0,U//2,U,2*U,3*U]:
        expect=[max(0,1-q/(2*U)),1]
        close(primal(x,E,T,q),expect);close(budgetflow(x,E,T,q),expect)
    close(component(x,E,T),[0,1]);close(component(x,E[:1],T),[1,1])
    print('Three-node path and disconnected control passed.')
def run():
    toy()
    data,E,T=getUS();dk=getDK();hydro=getUS(hydro=True)[0]
    with open('results/replication.csv',newline='') as f:records=list(csv.DictReader(f))
    rows=[];cache={}
    worst=0
    for r in records:
        area=r['area'];mode=r['mode'];n=int(r['n'])
        times=[dt.datetime.fromisoformat(r['first'])+i*HOUR for i in range(n)]
        assert times[-1].isoformat()==r['last']
        if area=='CA':
            seq=[(hydro if mode=='Hydro' else data)[t] for t in times];edges=E;tar=T
        else:
            seq=[variant(dk[t],mode) for t in times];edges=[(0,1)];tar=(int(area[-1])-1,)
        for t,a in zip(times,seq):
            key=(area,t,mode if area!='CA' or mode=='Hydro' else '')
            if key not in cache:cache[key]=primal(a,edges,tar)
        h=sum(cache[(area,t,mode if area!='CA' or mode=='Hydro' else '')] for t in times)
        g=combined(seq);D=target(g,tar)/U
        assert D==float(r['D'])
        if mode=='Original':
            row={k:r[k] for k in ['area','label','hours','D','H']}
            row.update(release(g,edges,tar))
            rows.append(row)
            results=[h]+[np.array([row[k+'_lo'],row[k+'_hi']])*D for k in 'GN']
        else:results=[h,primal(g,edges,tar),primal(signed(g),edges,tar)]
        for k,y in zip('HGN',results):
            ref=np.array([float(r[k+'_lo']),float(r[k+'_hi'])])*D
            worst=max(worst,float(max(abs(y-ref))))
            close(y,ref,2e-6)
            assert min(abs(y-D/4))>1e-6 and verdict(*y,D)==r[k]
    assert len(rows)==350
    print('Verified signed-label LP',len(records),'blocks x HGN x 2. Max absolute MWh error',worst,'hourly records',len(cache),'LPs',stats)
    print('Max paid flow vs direct budget LP error MWh',max(q['dual_diff_MWh'] for q in rows))
    for area in ('CA','DK'):
        for n in ('6','24'):
            group=[r for r in rows if r['area'].startswith(area) and r['hours']==n]
            print(area,n,len(group),[(k,sum(r[k]=='Y' for r in group)) for k in ['H','Pool','Pad','Budget','G','N']])
            for key in ['Pool','Pad','Budget','G']:
                assert all(r[key]=='?' or r[key]==r['H'] for r in group)
    save('release',rows)
if __name__=='__main__':run()
