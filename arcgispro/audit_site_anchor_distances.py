"""Check supplied points against named OSM references without relocating events.
Distances describe supplied geometries, not positional errors or flood support.
"""
from pathlib import Path
import json,csv,hashlib,unicodedata,re,sys,collections

def normal(s):
 return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFKD',str(s or '').lower()) if not unicodedata.combining(c))).strip()

def run(config_path):
 import arcpy
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 source=local(cfg['records']);data=source.read_bytes();assert hashlib.sha256(data).hexdigest()==cfg['expected_input_sha256']
 raw={r['record_uid']:r for r in json.loads(data)};wgs=arcpy.SpatialReference(4326);metric=arcpy.SpatialReference(32630)
 points={r['record_uid']:arcpy.PointGeometry(arcpy.Point(raw[r['record_uid']]['longitude'],raw[r['record_uid']]['latitude']),wgs).projectAs(metric) for r in cfg['rules']}
 rules=[(r,[re.compile(r'(?<![a-z0-9])'+re.escape(normal(a))+r'(?![a-z0-9])') for a in r['aliases']]) for r in cfg['rules']]
 private=[];counts=[];fingerprints=[]
 for spec in cfg['layers']:
  path=local(spec['path']);fields={f.name.lower():f.name for f in arcpy.ListFields(str(path))};n=0
  if 'name' not in fields:continue
  wanted=[fields[x] for x in ['name','osm_id','fclass'] if x in fields]
  with arcpy.da.SearchCursor(str(path),['OID@','SHAPE@']+wanted) as cur:
   for oid,geom,*values in cur:
    n+=1;a=dict(zip([x.lower() for x in wanted],values));name=normal(a['name'])
    if not name or not geom or not geom.pointCount:continue
    matched=[r for r,pats in rules if any(p.search(name) for p in pats)]
    if not matched:continue
    projected=geom.projectAs(metric)
    for r in matched:private.append({'record_uid':r['record_uid'],'layer':spec['label'],'oid':oid,'osm_id':str(a.get('osm_id') or ''),'name':a['name'],'fclass':a.get('fclass'),'geometry_type':geom.type,'distance_to_supplied_point_m':points[r['record_uid']].distanceTo(projected),'geometry_wgs84':json.loads(geom.projectAs(wgs).JSON)})
  counts.append({'layer':spec['label'],'features_examined':n})
  for suffix in ['.shp','.shx','.dbf','.prj','.cpg']:
   component=path.with_suffix(suffix)
   if component.exists():fingerprints.append({'layer':spec['label'],'component':component.name,'sha256':hashlib.sha256(component.read_bytes()).hexdigest()})
 out=local(cfg['public_output']);priv=local(cfg['private_output']);out.mkdir(parents=True,exist_ok=False);priv.mkdir(parents=True,exist_ok=False)
 (priv/'site_anchor_candidates_PRIVATE.json').write_text(json.dumps(private,ensure_ascii=False,indent=2),encoding='utf-8')
 summary=[]
 for r in cfg['rules']:
  selected=[x for x in private if x['record_uid']==r['record_uid']];nearest=min(selected,key=lambda x:x['distance_to_supplied_point_m']) if selected else None
  summary.append({'record_uid':r['record_uid'],'source_location_support':r['support'],'named_feature_candidates':len(selected),'nearest_name_candidate':nearest['name'] if nearest else '', 'minimum_named_feature_distance_m':round(nearest['distance_to_supplied_point_m'],2) if nearest else '', 'meaning':'Minimum over name matches, not a verified site, positional error or matching threshold','final_validation_admitted':False})
 with (out/'site_anchor_distance_summary.csv').open('w',encoding='utf-8',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
 report={'records_checked':len(cfg['rules']),'records_with_named_feature_candidates':sum(bool(x['named_feature_candidates']) for x in summary),'named_feature_candidate_occurrences':len(private),'layers':counts,'source_components':fingerprints,'points_relocated':0,'new_event_coordinates_created':0,'new_validation_points_admitted':0,'hazard_scores_read':False,'distance_crs':'EPSG:32630','same_name_is_site_confirmation':False,'rights':'OSM-derived references: ODbL attribution and obligations separate from code. Full geometries kept local.'}
 (out/'site_anchor_distance_provenance.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=True,indent=2));return report

if __name__=='__main__':run(sys.argv[1])
