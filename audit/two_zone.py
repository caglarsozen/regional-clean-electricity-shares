"""Independent Danish check by two elementary cuts. No graph or LP libraries."""
import csv,json,datetime,collections
from pathlib import Path
from decimal import Decimal as Dec
from itertools import chain
from statistics import median
D=Dec
def records(folder,key):
    doc=json.loads((folder/(key+'.json')).read_text(),parse_float=D)
    return {(r['HourDK'],r['PriceArea']):r for r in doc['records']}
def table(path,key):
    with open(path,newline='') as f:return {key(r):r for r in csv.DictReader(f)}
b=table('results/blocks.csv',lambda r:(r['area'],r['label'],int(r['hours'])))
units=collections.defaultdict(dict)
for sub in ['','Mar','Jan']:
    x=Path('denmark')/sub
    p=records(x,'ProductionConsumptionSettlement');ext=records(x,'ForeignExchange')
    assert p.keys()==ext.keys() and len(p)==336
    for (t,a),r in p.items():
        other='DK1' if a=='DK2' else 'DK2'
        f=ext[t,a]
        inc=sum(v or 0 for k,v in f.items() if 'Import' in k)
        ex=-sum(v or 0 for k,v in f.items() if 'Export' in k)
        c=sum(v or 0 for k,v in r.items() if 'Wind' in k or 'Solar' in k)
        gbr=r['ExchangeGreatBelt_MWh']
        # Compute non-designated supply using total withdrawals and exchange, independently of production fields.
        d=r['GrossConsumptionMWh']
        residue=d+ex-gbr-c
        units[t][a]=[d,c+inc,residue,max(gbr,0)]
assert len(units)==504
def end(s,other):
    d,c,o,i=s;_,c2,o2,_=other
    return max(0,d-o-min(o2,i)),min(d,c+min(c2,i)),d
def sums(rows):return list(map(sum,zip(*rows)))
count=0;worst=0;examples=[]
for (a,t,n),row in b.items():
    if a=='CA':continue
    other='DK1' if a=='DK2' else 'DK2'
    ts=[(datetime.datetime.fromisoformat(t)+datetime.timedelta(hours=j)).isoformat() for j in range(n)]
    h=sums(end(units[q][a],units[q][other]) for q in ts)
    x=sums(units[q][a] for q in ts);y=sums(units[q][other] for q in ts)
    g=end(x,y);x[-1]=max(0,x[-1]-y[-1]);net=end(x,y)
    for key,(l,u,d) in zip('HGN',[h,g,net]):
        assert d==D(row['D'])
        worst=max(worst,abs(l/d-D(row[key+'_lo'])),abs(u/d-D(row[key+'_hi'])))
        assert row[key]==('Y' if 4*l>=d else 'N' if 4*u<d else '?')
        count+=1
    if 4*h[0]<h[2]<=4*net[0]:examples.append((a,t,n))
assert count==630 and worst<D('1e-14') and len(examples)==2
print('Danish closed form, Decimal arithmetic. 630 decisions, 1260 endpoints. Largest absolute share discrepancy',worst)
print('Unsupported positives',examples)

