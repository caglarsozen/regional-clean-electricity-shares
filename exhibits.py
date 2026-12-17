"""Reproducible exhibits. No manually entered empirical results."""
import numpy as np, pandas as pd
from pathlib import Path
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import datetime as dt
mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':9.2,'axes.spines.right':False,'axes.spines.top':False,
  'axes.edgecolor':'#91a1ac','axes.linewidth':.65,'xtick.major.width':.55,'ytick.major.width':.55,
  'axes.titleweight':'bold','axes.titlesize':10,'pdf.fonttype':42,'text.color':'#152b42','axes.labelcolor':'#152b42',
  'xtick.color':'#30465b','ytick.color':'#30465b','xtick.labelsize':8.1,'ytick.labelsize':8.1})
def render(name):
    plt.savefig('figures/'+name+'.pdf',bbox_inches='tight',pad_inches=.04,metadata={'CreationDate':None,'ModDate':None})
    plt.close()
def book(name,layout,header,rows):
    tab=[r'\begin{tabular}{@{}'+layout+r'@{}}',r'\toprule',header+r' \\',r'\midrule']
    for row in rows:tab.append(' & '.join(map(str,row))+r' \\' if row else r'\addlinespace[3pt]')
    Path('tables',name+'.tex').write_text('\n'.join(tab+[r'\bottomrule',r'\end{tabular}'])+'\n',encoding='utf-8')
b=pd.read_csv('results/blocks.csv',float_precision='round_trip')
w=pd.read_csv('results/witnesses.csv')
z=b[b.over==1]
def place(a):return 'CA' if a=='CA' else 'DK'
b['source']=b.area.map(place)
rows=[]
for (place,phase,n),a in b.groupby(['source','phase','hours']):
    if rows and n==6:rows.append([])
    rows.append([place,phase,n,len(a),sum(a.H=='Y'),sum(a.G=='Y'),sum(a.N=='Y'),a.over.sum(),sum((a.H=='Y')&(a.N=='?')),a.miss.sum(),f'{a.gap_pp.max():.3f}'])
book('counts','llrrrrrrrrr',r'Set & Stage & h & $n$ & $H+$ & $G+$ & $N+$ & Extra & Lost & Miss & Max',rows)
rows=[];audit=[]
for _,a in z.iterrows():
    dtm=pd.Timestamp(a.label)
    block=dtm.strftime('%d %b')+(' 12' if a.hours==6 else '')
    head=[a.area,block,a.hours]
    rows.append(head+[f'{a.D/1000:.3f}']+[f'{100*a[k]:.3f}' for k in ('H_lo','H_hi','G_lo','N_lo','N_hi')])
    audit.append(head+[f'{v:.1f}' for v in (a.padL,a.slackL,a.D*(.25-a.H_lo),a.D*(a.N_lo-.25))])
book('cases','llrrrrrrr',r'Area & Label & h & GWh & $L_H$ & $U_H$ & $L_G$ & $L_N$ & $U_N$',rows)
book('margins','llrrrrr',r'Area & Label & h & Removed & Slack & Shortfall & Surplus',audit)
rows=[]
for key,title in [('H','Hourly'),('G','Directional'),('N','Signed net'),('C','Cut bound')]:
    for typ,m in ([('All',key),('Two cuts','B'+('' if key=='H' else key)),('Mixing','P'+('' if key=='H' else key))] if key!='C' else [('Fixed',key)]):
        vals=[]
        for size in (6,24):
            a=b[b.hours==size];s=a[m]
            vals.extend([sum((a.H=='Y')&(s=='Y')),sum((a.H=='?')&(s=='Y')),sum((a.H=='?')&(s=='N')),sum(s=='?')])
            assert not sum((a.H=='Y')&(s=='N'))
        rows.append([title,typ]+vals)
    if key!='C':rows.append([])
book('comparators','llrrrrrrrr',r'Inputs & Rule & \multicolumn{4}{c}{6 h ($n=280$)} & \multicolumn{4}{c}{24 h ($n=70$)} \\ \cmidrule(lr){3-6}\cmidrule(l){7-10} & & Keep & $+?$ & $-?$ & Open & Keep & $+?$ & $-?$ & Open',rows)
rows=[]
for (a,n),s in b[b.source=='DK'].groupby(['area','hours']):
    lo=100*(s.L0_lo-s.L1_lo);hi=100*(s.L0_hi-s.L1_hi)
    rows.append([a,n,len(s),sum(lo>1e-8),f'{lo.max():.3f}',sum(hi>1e-8),f'{hi.max():.3f}',sum(s.L0!=s.L1)])
book('loss','lrrrrrrr',r'Area & h & $n$ & $L$ moved & Max $\Delta L$ & $U$ moved & Max $\Delta U$ & Switch',rows)
navy='#193c5e';teal='#007871';rust='#b4401c';sky='#d7e6eb'
fig,ax=plt.subplots(figsize=(5.5,3.05))
s=pd.read_csv('results/synthetic.csv')
for col,subset in [(sky,s[s.N=='N']),(teal,s[s.H=='Y']),(rust,s[s.opposite==1])]:
    zrange=subset.groupby('r').q.agg(['min','max'])
    xx=np.repeat(zrange.index.to_numpy(),2)+np.tile([-.5,.5],len(zrange))
    ax.fill_between(xx,np.repeat(zrange['min'].to_numpy()-.5,2),np.repeat(zrange['max'].to_numpy()+.5,2),
                    color=col,linewidth=0)
ax.set(xlim=(-1,101),ylim=(-1,101),xticks=[0,25,50,75,100],yticks=[0,25,50,75,100],
       xlabel='Flow in each direction, r (MWh)',ylabel='Local designated energy, q (MWh)')
ax.text(19,48,'Both pass',color='white',weight='bold')
ax.text(39,10,'Only net passes',color='white',weight='bold')
ax.text(1.8,3,'Neither',fontsize=7.8)
ax.text(64,60,'Infeasible\nq + r > 100',ha='center',color=navy)
render('grid')
fig,axs=plt.subplots(2,2,figsize=(6.3,3.9),layout='constrained')
for ax,((area,label),a) in zip(axs.flat,w.groupby(['area','block'])):
    t=pd.to_datetime(a.hour).dt.hour
    ax.bar(t,a.outbound/1000,width=.8,color=teal)
    ax.bar(t,-a.inbound/1000,width=.8,color=rust)
    ax.axhline(0,color=navy,lw=.55);ax.set_xticks(t.iloc[::4 if len(a)==24 else 1])
    ax.set_title(area+'   '+pd.Timestamp(label).strftime('%d %b')+('   UTC' if area=='CA' else '   local'),loc='left')
    ax.grid(axis='y',alpha=.16)
fig.supxlabel('Hour label',fontsize=9)
fig.supylabel('Hourly cut crossings (GWh)',fontsize=9)
render('hours')
fig,axs=plt.subplots(1,2,figsize=(6.3,2.98),layout='constrained')
for ax,(k,a) in zip(axs,b.groupby('source')):
    ax.set_title('California' if k=='CA' else 'Denmark',loc='left')
    y=100*a.slackL/a.D;x=100*a.padL/a.D
    top=max(max(x),max(y))*1.05
    ax.fill_between([0,top],[0,0],[0,top],color='#faeae3',linewidth=0)
    ax.plot([0,top],[0,top],lw=1,color=navy)
    for n,m,c in [(6,'o',teal),(24,'^',navy)]:
        j=a.hours==n
        ax.scatter(x[j],y[j],s=18 if n==6 else 28,marker=m,c=c,alpha=.72,edgecolors='white',linewidths=.35,label=str(n)+' h')
    j=a.over==1
    ax.scatter(x[j],y[j],marker='o',s=78,edgecolor=rust,facecolors='none',lw=1.35,label='Extra pass')
    ax.set(xlim=(-top*.033,top),ylim=(-top*.033,top))
    ax.legend(loc='upper left',fontsize=8,frameon=False,handlelength=1)
fig.supxlabel('Cancelled capacity across the cut (% of load)',fontsize=9)
fig.supylabel('Hourly slack (% of load)',fontsize=9)
render('cuts')
fig,axs=plt.subplots(2,2,figsize=(6.25,3.85),sharex=True,layout='constrained')
profile=[]
for pair,(h,a) in zip(axs,b.groupby('hours')):
    for ax,(k,df) in zip(pair,a.groupby('source')):
        xs=np.unique(np.r_[0.,.25,1.,df.H_lo,df.N_lo,df.H_hi,df.N_hi])
        count=[sum(((df.N_lo>=t)&(df.H_lo<t))|((df.N_hi<t)&(df.H_hi>=t))) for t in xs]
        profile.extend(dict(source=k,hours=h,t=t,count=v) for t,v in zip(xs,count))
        col=navy if k=='CA' else teal
        ax.fill_between(xs*100,0,count,step='pre',color=col,alpha=.18)
        ax.step(xs*100,count,where='pre',color=col,lw=.86)
        ax.axvline(25,color=rust,lw=1,ls=':')
        ax.scatter([25],[count[list(xs).index(.25)]],s=29,color=rust,zorder=5,edgecolors='white',linewidths=.65)
        ax.set_xlim(0,100);ax.set_ylim(-.28,5.35)
        ax.set_title(('California' if k=='CA' else 'Denmark')+f'   {h} h   (n = {len(df)})',loc='left',pad=3,fontsize=9)
        ax.set_yticks([0,1,2,3,4,5]);ax.set_xticks([0,25,50,75,100])
        ax.grid(axis='y',alpha=.12)
fig.supxlabel('Threshold (% of target demand)',fontsize=9)
fig.supylabel('Unsupported decisions (count)',fontsize=9)
render('thresholds')
d=pd.DataFrame(profile);d.to_csv('results/thresholds.csv',index=False)
print(d[d.t==.25]);print(d.groupby(['source','hours'])['count'].max())


# Additional release comparisons and retrospective challenges. Keep denominators separate.
r=pd.read_csv('results/release.csv',float_precision='round_trip')
tests=pd.read_csv('results/replication.csv',float_precision='round_trip')
rows=[]
for source in ('CA','DK'):
    for n in (6,24):
        s=r[r.area.str.startswith(source)&(r.hours==n)]
        rows.append([source,n,len(s)]+[int((s[k]=='Y').sum()) for k in ['H','Pool','Pad','Budget','G']]+
                    [f'{100*(s.G_lo-s.Budget_lo).max():.3f}',f'{100*(s.Budget_hi-s.G_hi).max():.3f}'])
book('release','lrrrrrrrrr',r'Area & h & $n$ & $H$ & Pool & Simple & Budget & Pairs & $\Delta L$ & $\Delta U$',rows)
rows=[]
variants=[('Extension','CA additional'),('Relaxed','CA residual'),('UTCstart','CA UTC start'),
          ('Pacific','CA Pacific'),('PacificExtra','CA add. Pacific'),('Hydro','CA hydro'),
          ('fix','DK on-site'),('omit','DK omit'),('omit_fix','DK omit + fix')]
for name,title in variants:
    if rows:rows.append([])
    for n in (6,24):
        v=tests[(tests['mode']==name)&(tests.hours==n)]
        def lost(k):return sum((v.H!='?')&(v[k]=='?'))
        def over(k):return sum((v[k]!='?')&(v[k]!=v.H))
        assert over('G')==over('BG')==0
        rows.append([title if n==6 else '',n,len(v),sum(v.H=='Y'),sum(v.H=='N'),over('N'),lost('N'),lost('G'),over('BN'),lost('BG'),sum(v.miss)])
book('challenge','lrrrrrrrrrr',r'Panel & h & $n$ & $H+$ & $H-$ & $E_N$ & $A_N$ & $A_G$ & $E_{2N}$ & $A_{2G}$ & Miss',rows)

