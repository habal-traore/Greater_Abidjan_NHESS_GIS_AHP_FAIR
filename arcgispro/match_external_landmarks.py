"""Find named geographic anchors without creating flood-event coordinates.
CLI: python match_external_landmarks.py CONFIG.local.json
Names are matched within stated municipality polygons. Full source geometry is
retained privately; no centroid, nearest high-score cell, or automatic admission.
"""
from pathlib import Path
import json,csv,re,unicodedata,collections,hashlib,sys

def normal(value):
 return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFKD',str(value or '').lower()) if not unicodedata.combining(c))).strip()

def run(config_path):
 import arcpy
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def path(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 public=path(cfg['public_output']);private=path(cfg['private_output'])
 public.mkdir(parents=True,exist_ok=False);private.mkdir(parents=True,exist_ok=False)
 rules=json.loads(path(cfg['rules']).read_text(encoding='utf-8'))['rules']
 compiled=[(r,[(term,re.compile(r'(?<![a-z0-9])'+re.escape(normal(term))+r'(?![a-z0-9])')) for term in r['aliases']]) for r in rules]
 wgs=arcpy.SpatialReference(4326);units={}
 with arcpy.da.SearchCursor(str(path(cfg['local_units'])),['SHAPENAME','SHAPE@']) as cur:
  for name,shape in cur:units[normal(name)]=shape.projectAs(wgs)
 matches=[];layer_counts=[];fingerprints=[]
 for spec in cfg['layers']:
  source=path(spec['path']);fields={f.name.lower():f.name for f in arcpy.ListFields(str(source))}
  wanted=[fields[x] for x in ['osm_id','fclass','name'] if x in fields]
  if 'name' not in fields:continue
  n=0
  with arcpy.da.SearchCursor(str(source),['OID@','SHAPE@']+wanted) as cur:
   for oid,geom,*values in cur:
    n+=1;a=dict(zip([x.lower() for x in wanted],values));name=normal(a['name'])
    if not name or not geom or not geom.pointCount:continue
    found=[]
    for rule,patterns in compiled:
     terms=[term for term,pattern in patterns if pattern.search(name)]
     if terms:found.append((rule,terms))
    if not found:continue
    projected=geom.projectAs(wgs)
    containing=[unit for unit,polygon in units.items() if not polygon.disjoint(projected)]
    for rule,terms in found:
     expected=[normal(x) for x in rule['municipalities']]
     if not any(x in containing for x in expected):continue
     matches.append({'candidate_id':rule['candidate_id'],'source_layer':spec['label'],'source_oid':oid,'osm_id':str(a.get('osm_id') or ''),'source_name':a['name'],'source_fclass':a.get('fclass'),'matched_aliases':terms,'intersecting_project_units':containing,'geometry_type':projected.type,'esri_geometry_wgs84':json.loads(projected.JSON),'status':'Geographic anchor candidate only; not a verified flood coordinate','hazard_evaluation_approved':False})
  layer_counts.append({'label':spec['label'],'records_scanned':n})
  for suffix in ['.shp','.shx','.dbf','.prj','.cpg']:
   p=source.with_suffix(suffix)
   if p.exists():fingerprints.append({'layer':spec['label'],'component':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 (private/'landmark_matches_PRIVATE.json').write_text(json.dumps(matches,indent=2,ensure_ascii=False),encoding='utf-8')
 summary=[]
 for rule in rules:
  selected=[x for x in matches if x['candidate_id']==rule['candidate_id']]
  # A point and a polygon can describe one POI: no automatic independent count.
  summary.append({'candidate_id':rule['candidate_id'],'anchor_feature_matches':len(selected),'distinct_osm_ids':len({x['osm_id'] for x in selected if x['osm_id']}),'status':'anchor_candidates_require_site_link_review' if selected else 'no_matching_anchor_in_examined_layers','location_support':rule['support'],'hazard_evaluation_approved':False})
 with (public/'landmark_match_summary.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
 report={'rules':len(rules),'site_mentions_with_anchor_candidates':sum(x['anchor_feature_matches']>0 for x in summary),'matched_source_features_across_site_mentions':len(matches),'new_validated_flood_points':0,'layers':layer_counts,'source_components':fingerprints,'method':'Normalised alias matches intersecting declared municipality polygons. No model values or hazard rasters read. Original anchor geometries retained; no centroid or flood-point creation.','rights':'Local OpenStreetMap-derived layers; ODbL attribution and derivative/database obligations remain separate from code licence. Anchor geometries and full record output kept local.'}
 (public/'landmark_matching_provenance.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k!='source_components'}));return report

if __name__=='__main__':run(sys.argv[1])
