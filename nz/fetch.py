"""Download the public EMI exports in sequence. Refuse edition changes."""
import time, json, hashlib, datetime as dt
from pathlib import Path
import requests
root=Path(__file__).resolve().parent
out=root/'source'
out.mkdir(exist_ok=True)
base='https://www.emi.ea.govt.nz/Wholesale/Datasets/'
files=['MappingsAndGeospatial/NetworkSupplyPointsTable/20261201_NetworkSupplyPointsTable.csv']
for m in range(202501,202507):
    for folder,name in [('Metered_data/HVDC_Flows','HVDC_flows'),('Metered_data/Grid_import','Grid_import'),('Metered_data/Grid_export','Grid_export'),('Generation/Generation_MD','Generation_MD')]:
        files.append(f'{folder}/{m}_{name}.csv')
record=root/'manifest.json'
archive=json.loads(record.read_text()) if record.exists() else {}
def sha(data):return hashlib.sha256(data).hexdigest()
session=requests.Session()
for f in files:
    key=f.split('/')[-1]
    dest=out/key
    if dest.exists():
        assert archive[key]['sha256']==sha(dest.read_bytes()), key
        continue
    for attempt in range(3):
        try:
            r=session.get(base+f,timeout=25)
            r.raise_for_status()
            assert b',' in r.content[:200] and b'html' not in r.content[:150].lower()
            break
        except (requests.RequestException,AssertionError):
            if attempt==2:raise
            time.sleep(1+attempt)
    digest=sha(r.content)
    if key in archive:
        assert archive[key]['sha256']==digest, 'EMI release has changed. Obtain the recorded vintage for '+key
    else:
        archive[key]=dict(url=base+f,bytes=len(r.content),sha256=digest,download_utc=dt.datetime.now(dt.timezone.utc).isoformat(),last_modified=r.headers.get('Last-Modified'),etag=r.headers.get('ETag'))
        record.write_text(json.dumps(archive,indent=2,sort_keys=True)+'\n')
    dest.write_bytes(r.content)
    print(key,len(r.content),digest,flush=True)
    time.sleep(.2)
print(len(archive),sum(v['bytes'] for v in archive.values()))
