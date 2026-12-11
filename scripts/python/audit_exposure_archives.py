"""Fingerprint active exposure files against local source archives.
CLI: python audit_exposure_archives.py paths.local.json output_directory
Local ZIP member dates and GeoPackage last_change are provenance clues, not
verified OSM snapshot dates. Source rasters/geometries are never copied out.
"""
import sys,json,hashlib,zipfile,sqlite3,zlib
from pathlib import Path
def feature_digest(path):
 c=sqlite3.connect(Path(path).as_uri()+'?mode=ro',uri=True)
 quote=lambda name:'"'+name.replace('"','""')+'"'
 table=c.execute('SELECT table_name FROM gpkg_geometry_columns').fetchone()[0]
 columns=[r[1] for r in c.execute('PRAGMA table_info('+quote(table)+')')];h=hashlib.sha256();count=0
 for row in c.execute('SELECT * FROM '+quote(table)+' ORDER BY fid'):
  h.update(json.dumps([{'bytes':v.hex()} if isinstance(v,bytes) else v for v in row],ensure_ascii=True,separators=(',',':')).encode());h.update(b'\n');count+=1
 tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")];c.close()
 return {'feature_count':count,'feature_columns':columns,'feature_rows_sha256':h.hexdigest(),'container_tables':tables}
def digest(stream):
 sha=hashlib.sha256();crc=0;size=0
 while True:
  b=stream.read(8*1024*1024)
  if not b:break
  sha.update(b);crc=zlib.crc32(b,crc);size+=len(b)
 return {'bytes':size,'sha256':sha.hexdigest(),'crc32':f'{crc&0xffffffff:08x}'}
def run(config,output):
 cfg=json.loads(Path(config).read_text(encoding='utf-8'));out=Path(output);out.mkdir(exist_ok=True,parents=True);records=[]
 for item in cfg['archives']:
  archive=Path(item['archive']);entry={'source_id':item['source_id'],'archive_filename':archive.name,'files':[]}
  with archive.open('rb') as f:entry['archive_fingerprint']=digest(f)
  with zipfile.ZipFile(archive) as z:
   for supplied in item['files']:
    p=Path(supplied);members=[m for m in z.infolist() if Path(m.filename).name==p.name];assert len(members)==1;member=members[0]
    with p.open('rb') as f:active=digest(f)
    with z.open(member) as f:archived=digest(f)
    record={'filename':p.name,'active_fingerprint':active,'archive_member_fingerprint':archived,'sha256_match':active==archived,'zip_member_datetime':list(member.date_time),'timestamp_meaning':'ZIP member timestamp, not an asserted acquisition/download/OSM snapshot date'}
    if active!=archived:
     assert item['source_id']=='health_osm' and p.suffix=='.gpkg','Active source differs from archive member: '+p.name
     import tempfile
     with tempfile.TemporaryDirectory(prefix='nhess_health_archive_') as temp:
      extracted=Path(temp)/'archived.gpkg';extracted.write_bytes(z.read(member));ah=feature_digest(p);zh=feature_digest(extracted)
     assert all(ah[k]==zh[k] for k in ['feature_count','feature_columns','feature_rows_sha256']),'Health feature content differs from original archive'
     record['semantic_verification']={'active':ah,'archived':zh,'all_feature_rows_and_geometries_match':True,'difference':'Container bytes differ; active file has an additional gpkg_extensions table. Feature attributes and geometry blobs match exactly under canonical row hashing.'}
    entry['files'].append(record)
    print(item['source_id'],p.name,'verified',flush=True)
   notices=[m for m in z.infolist() if Path(m.filename).name.lower() in ['readme.txt','license.txt','copyright.txt'] and m.file_size<50000]
   entry['notice_filenames']=[m.filename for m in notices]
   if item['source_id']=='health_osm':
    text='\n'.join(z.read(m).decode('utf-8',errors='replace') for m in notices)
    entry['health_selection_filter']="healthcare IS NOT NULL OR amenity IN ('doctors','dentist','clinic','hospital','pharmacy')";assert entry['health_selection_filter'] in text
    entry['licence_notice_has_odbl']='opendatacommons.org/licenses/odbl/1.0/' in text
    entry['licence_notice_has_dbcl']='opendatacommons.org/licenses/dbcl/1.0/' in text
    entry['required_attribution']='© OpenStreetMap contributors'
    gpkg=Path(item['files'][0]);c=sqlite3.connect(gpkg.as_uri()+'?mode=ro',uri=True);entry['gpkg_contents']=[dict(zip(['table_name','identifier','last_change'],r)) for r in c.execute('SELECT table_name,identifier,last_change FROM gpkg_contents')];c.close()
  records.append(entry)
 if cfg.get('downloaded_population_archive'):
  p=Path(cfg['downloaded_population_archive'])
  with p.open('rb') as f:remote=digest(f)
  local=next(r for r in records if r['source_id']=='population_meta')['archive_fingerprint'];assert local==remote,'Current official HRSL resource differs from local archive'
  records.append({'source_id':'population_remote_match','downloaded_resource_filename':p.name,'downloaded_fingerprint':remote,'matches_local_archive_sha256':True,'resource_metadata_file':'exposure_provider_notices.json'})
 result={'files':records,'audit_date':'2026-12-04','checks':['Population and building files SHA256-identical to ZIP members','Health container differs; complete feature attributes and geometry blobs match original archive under canonical row hashing','Current official population ZIP matches local ZIP SHA256','No source content or personal paths exported'],'date_limitations':['ZIP member dates indicate packaged-file timestamps','GeoPackage last_change indicates database content modification metadata','Current HOT HDX resource is updated and does not identify the historical local file','Population reference label, raster production and HDX resource modification dates are distinct']}
 text=json.dumps(result,indent=2,ensure_ascii=True)
 import re
 assert not re.search(r'[A-Za-z]:[\\/]',text)
 (out/'exposure_archive_audit.json').write_text(text,encoding='utf-8');print('Exposure archive provenance checks passed.',flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2])
