"""Check local preparation structure, parseability and accidental personal paths."""
from pathlib import Path
import json,csv,re,hashlib
ROOT=Path(__file__).resolve().parents[2]
errors=[];assets=[]
for p in sorted(ROOT.rglob('*')):
 if not p.is_file() or p.name in ['MANIFEST_SHA256.json','preparation_checks.json'] or '__pycache__' in p.parts:continue
 rel=p.relative_to(ROOT).as_posix();data=p.read_bytes()
 if p.suffix in ['.py','.json','.csv','.md','.txt','.cff','.ipynb'] or p.name in ['.gitignore','.gitattributes']:
  text=data.decode('utf-8-sig')
  scan_text=text
  if p.suffix in ['.json','.ipynb']:
   def strings(value):
    if isinstance(value,str):yield value
    elif isinstance(value,list):
     for item in value:yield from strings(item)
    elif isinstance(value,dict):
     for key,item in value.items():
      yield str(key)
      yield from strings(item)
   scan_text='\n'.join(strings(json.loads(text)))
  if re.search(r'(?<![A-Za-z])[A-Za-z]:[\\/]',scan_text):errors.append(rel+': absolute Windows path')
  if 'PRIVATE' in p.name:errors.append(rel+': private file name')
  if p.suffix in ['.json','.ipynb']:json.loads(text)
  if p.suffix=='.py':compile(text,str(p),'exec')
  if p.suffix=='.csv':
   records=list(csv.reader(text.splitlines()))
   if records and any(len(r)!=len(records[0]) for r in records[1:]):errors.append(rel+': inconsistent CSV columns')
 assets.append({'path':rel,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
report={'files_checked':len(assets),'errors':errors,'meaning':'Structure/parseability/path scan only; no FAIR certification or end-to-end rerun','scientific_release_ready':False}
(ROOT/'metadata/MANIFEST_SHA256.json').write_text(json.dumps(assets,indent=2),encoding='utf-8');(ROOT/'metadata/preparation_checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
if errors:raise SystemExit(1)
