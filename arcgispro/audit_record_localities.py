"""Intersect supplied points with local administrative polygons.
Administrative agreement does not establish a flood footprint or point accuracy.
"""
from pathlib import Path
import json,csv,hashlib,collections,unicodedata,re,sys

def normal(s):
 return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFKD',str(s).lower()) if not unicodedata.combining(c))).strip()

def run(config_path):
 import arcpy
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 rawp=local(cfg['records']);data=rawp.read_bytes();assert hashlib.sha256(data).hexdigest()==cfg['expected_input_sha256'];raw=json.loads(data)
 wgs=arcpy.SpatialReference(4326);units=[];path=local(cfg['local_units'])
 with arcpy.da.SearchCursor(str(path),['SHAPENAME','SHAPE@']) as cur:
  for name,geom in cur:units.append((name,geom.projectAs(wgs)))
 checks={r['record_uid']:r for r in cfg['source_locality_checks']};rows=[]
 for r in raw:
  x,y=r.get('longitude'),r.get('latitude');valid=bool(r.get('geometry_valid')) and isinstance(x,(int,float)) and isinstance(y,(int,float)) and -180<=x<=180 and -90<=y<=90
  names=[]
  if valid:
   point=arcpy.PointGeometry(arcpy.Point(x,y),wgs);names=[name for name,polygon in units if not polygon.disjoint(point)]
  check=checks.get(r['record_uid']);state='not_selected_for_named_scene_check'
  if check:
   state='invalid_point_geometry' if not valid else 'outside_examined_local_polygons' if not names else 'administrative_agreement_only' if {normal(n) for n in names}&{normal(n) for n in check['municipalities']} else 'outside_named_scene_municipality_requires_review'
  rows.append({'record_uid':r['record_uid'],'source':r['source'],'containing_local_units':' | '.join(names),'geometry_valid_for_intersection':valid,'named_scene_check':state,'named_scene_role':check['role'] if check else '', 'named_scene_municipalities':' | '.join(check['municipalities']) if check else '', 'exact_site_or_flood_footprint_verified':False,'automatic_point_relocation':False})
 out=local(cfg['public_output']);out.mkdir(parents=True,exist_ok=False)
 with (out/'record_locality_checks.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 report={'records_checked':len(rows),'selected_named_scene_checks':len(checks),'named_scene_results':dict(collections.Counter(r['named_scene_check'] for r in rows if r['record_uid'] in checks)),'valid_points_without_examined_local_polygon':sum(r['geometry_valid_for_intersection'] and not r['containing_local_units'] for r in rows),'points_moved':0,'new_validation_points':0,'hazard_scores_read':False,'interpretation':'A point outside one named scene is not evidence that no flooding occurred there; a multi-site report may describe other places. Agreement verifies only administrative intersection, never exact flood support.','input_record_sha256':hashlib.sha256(data).hexdigest(),'polygon_components':[]}
 for suffix in ['.shp','.shx','.dbf','.prj','.cpg']:
  component=path.with_suffix(suffix)
  if component.exists():report['polygon_components'].append({'component':component.name,'sha256':hashlib.sha256(component.read_bytes()).hexdigest()})
 (out/'record_locality_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k!='polygon_components'},indent=2));print(json.dumps([r for r in rows if r['record_uid'] in checks],ensure_ascii=True,indent=2));return report

if __name__=='__main__':run(sys.argv[1])
