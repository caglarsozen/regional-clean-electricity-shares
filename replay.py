"""Recreate exhibits from the linked derived data or rerun the estimators using external files."""
from pathlib import Path
import sys, subprocess, os, hashlib, zipfile, json
root=Path(__file__).resolve().parent
os.chdir(root)
assert __debug__, 'Use Python without -O'
args=sys.argv[1:] or ['restore','exhibits']
allowed={'restore','exhibits','nzfetch','nz','original','independent'}
if not set(args)<=allowed:raise SystemExit('Stages: '+', '.join(sorted(allowed)))
for d in ['audit','results','figures','tables','tmp']:
    Path(d).mkdir(exist_ok=True)
env=dict(os.environ,PYTHONUTF8='1',PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',MPLBACKEND='Agg',MPLCONFIGDIR=str(root/'tmp'/'mpl'))
def sha(data):return hashlib.sha256(data).hexdigest()
def run(name):
    print('Running',name,flush=True)
    subprocess.run([sys.executable,name],timeout=290,check=True,env=env)
def preflight():
    for line in Path('inputs.sha256').read_text().splitlines():
        digest,name=line.split('  ')
        if not Path(name).is_file() or sha(Path(name).read_bytes())!=digest:
            raise SystemExit('Missing file or different data vintage: '+name+'. See README.md.')
if 'restore' in args:
    expected=json.loads(Path('derived/manifest.json').read_text())
    count=0
    for fn,h in expected.items():
        assert Path(fn).name==fn and fn.endswith('.csv')
        with zipfile.ZipFile(Path('derived')/(fn+'.zip')) as z:
            assert z.namelist()==[fn]
            block=z.read(fn)
            assert sha(block)==h
            target=Path('results')/fn
            if target.exists() and target.read_bytes()!=block:
                raise SystemExit('Existing local result differs. Use a fresh checkout or run exhibits only: '+fn)
            target.write_bytes(block)
            count+=1
    print('Verified derived files',count)
if 'original' in args or 'independent' in args:preflight()
if 'original' in args:run('analysis.py')
if 'independent' in args:
    run('audit/independent.py')
    run('audit/two_zone.py')
    run('audit/release.py')
if 'nzfetch' in args:run('nz/fetch.py')
if 'nz' in args:
    for name in ('nz/profile_emi.py','nz/panel.py','nz/verify.py'):run(name)
if 'exhibits' in args:
    for name in ('publication/precision.py','exhibits.py','nz/table.py','verify_outputs.py'):run(name)
    print('Verified all eight tables and the inputs to four figures.')
