"""Download a pinned public source, or verify an existing copy, against a manifest.
CLI: python fetch_verified_source.py manifest.json source_id destination [--verify-only]
Historical sources without an exact URL must be supplied from their archives;
current OSM exports are never substituted silently.
"""
import argparse,json,hashlib,urllib.request,tempfile,os
from pathlib import Path
def verify(path,record):
 h=hashlib.sha256();size=0
 with Path(path).open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block);size+=len(block)
 if size!=record['bytes'] or h.hexdigest()!=record['sha256']:raise ValueError('Source bytes or SHA256 differ from the pinned manifest')
 return {'source_id':record['source_id'],'bytes':size,'sha256':h.hexdigest(),'verified':True}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest');p.add_argument('source_id');p.add_argument('destination');p.add_argument('--verify-only',action='store_true');a=p.parse_args()
 manifest=json.loads(Path(a.manifest).read_text(encoding='utf-8'));record=next(r for r in manifest['sources'] if r['source_id']==a.source_id);target=Path(a.destination)
 if a.verify_only or target.exists():print(json.dumps(verify(target,record)));return
 if not record.get('download_url'):raise ValueError('No verified URL for this historical archive; supply the exact file and use --verify-only')
 target.parent.mkdir(exist_ok=True,parents=True)
 with tempfile.NamedTemporaryFile(prefix='nhess_download_',suffix='.part',dir=target.parent,delete=False) as f:temporary=Path(f.name)
 try:
  with urllib.request.urlopen(record['download_url'],timeout=30) as source,temporary.open('wb') as f:
   for block in iter(lambda:source.read(1024*1024),b''):f.write(block)
  report=verify(temporary,record)
  # Never replace an unrelated file created while downloading.
  with target.open('xb') as dest,temporary.open('rb') as source:
   for block in iter(lambda:source.read(1024*1024),b''):dest.write(block)
  print(json.dumps(report))
 finally:temporary.unlink(missing_ok=True)
if __name__=='__main__':main()
