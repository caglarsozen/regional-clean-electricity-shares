"""Conservative rounding of a cancellation cap. Read derived results only, no third-party dependencies."""
import csv
from decimal import Decimal as D,ROUND_CEILING
from pathlib import Path
from collections import Counter
Q=D('0.25')
def classify(lo,hi):
    if lo>hi:raise ValueError('empty interval')
    return 'Y' if lo>=Q else 'N' if hi<Q else '?'
def upper(value,unit):
    if value<0 or unit<0:raise ValueError('negative energy or reporting unit')
    if not unit:return value
    return (value/unit).to_integral_value(rounding=ROUND_CEILING)*unit
def evaluate(r,unit):
    d=D(r['D'])
    if d<=0:raise ValueError('positive load required')
    cap=upper(D(r['cancelled']),unit)
    lo=max(D(r['Pool_lo']),D(r['N_lo'])-cap/d)
    hi=min(D(r['Pool_hi']),D(r['N_hi'])+cap/d)
    # Only the cap is rounded. Isolate share endpoints close to a decision boundary.
    assert min(abs(lo-Q),abs(hi-Q))>D('1e-10')
    return cap,lo,hi,classify(lo,hi)
def run():
    assert __debug__ and upper(D(0),D(1000))==0 and upper(D(1000),D(1000))==1000
    assert classify(Q,Q)=='Y' and classify(D(0),Q)=='?'
    with Path('results/release.csv').open(newline='',encoding='utf8') as f: data=list(csv.DictReader(f))
    assert len(data)==len({(r['area'],r['label'],r['hours']) for r in data})==350
    rows=[]
    for r in data:
        previous=None
        for unit in map(D,['0','1','1000']):
            cap,l,u,y=evaluate(r,unit)
            assert y in ('?',r['H'])
            if unit==0:
                assert y==r['Pad'] and max(abs(l-D(r['Pad_lo'])),abs(u-D(r['Pad_hi'])))<D('1e-12')
            else:
                a,b=previous
                assert l<=a and u>=b
            previous=(l,u)
            rows.append({**{k:r[k] for k in ['area','label','hours','H','cancelled']},'unit_MWh':unit,'cap_MWh':cap,
                         'lower_share':l,'upper_share':u,'decision':y})
    with open('results/precision.csv','w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for u in [0,1,1000]:
        z=[r for r in rows if r['unit_MWh']==u]
        print('unit MWh',u,'n',len(z),'decisions',dict(Counter(r['decision'] for r in z)),
              'retained passes',dict(Counter((r['area'],r['hours']) for r in z if r['decision']=='Y')))
if __name__=='__main__':run()
