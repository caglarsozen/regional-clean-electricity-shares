"""Typeset the third-system comparison from the deterministic CSV only."""
from pathlib import Path
import csv
out=Path('tables/nz.tex')
with Path('results/nz_summary.csv').open(newline='') as f:
    allrows=list(csv.DictReader(f))
rows=[r'\begin{tabular}{@{}lllrrrrrrr@{}}',r'\toprule',
      r'List & Block & Test & $n$ & $+$ & $-$ & $?$ & Miss & Max. & Lost \\',r'\midrule']
for ix,(source,model,method,ref) in enumerate([('WS','free','N','H'),('WS','free','H','J'),('WS','free','N','J'),('WSHG','free','N','H')]):
    if ix:rows.append(r'\addlinespace[2pt]')
    for horizon in ['day','quarter']:
        r,=[r for r in allrows if [r[k] for k in ('source','model','method','ref','horizon')]==[source,model,method,ref,horizon]]
        assert r['plus']==r['minus']=='0'
        cells=[source if horizon=='day' else '',horizon.capitalize(),'$'+method+'/'+ref+'$']+[r[k] for k in ['n','pos','neg','unknown','miss']]+[f"{float(r['max_pp']):.3f}",r['lost']]
        rows.append(' & '.join(cells)+r' \\')
rows += [r'\bottomrule',r'\end{tabular}']
out.write_text('\n'.join(rows)+'\n',encoding='utf8')
print('New Zealand table generated from nz_summary.csv. Eight rows for four paired comparisons.')
