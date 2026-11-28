import gzip,hashlib,json,os,sqlite3,shutil,contextlib
from pathlib import Path
r=Path(__file__).resolve().parent
p=r/'public-catalog.sqlite'
if p.exists():
 with sqlite3.connect(p) as c:
  count=c.execute('select count(*) from videos').fetchone()[0]
 if count<json.loads((r/'data/catalog-manifest.json').read_text())['records']:
  raise SystemExit('Existing smaller catalog retained. Extract the new release to a separate folder for the expanded catalog.')
 print('Existing catalog retained.');raise SystemExit(0)
m=json.loads((r/'data/catalog-manifest.json').read_text())
t=p.with_suffix('.pending')
with gzip.open(r/'data/public-catalog.sqlite.gz','rb') as f,t.open('wb') as g:shutil.copyfileobj(f,g)
with t.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==m['sha256_uncompressed']
with contextlib.closing(sqlite3.connect(t)) as c:assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok';assert c.execute('select count(*) from videos').fetchone()[0]==m['records']
os.replace(t,p)
print('Catalog restored:',m['records'])
