"""Audit documentary point support against fixed rasters, without validation labels.

CLI: python audit_validation_support.py external_config.local.json
Raw narratives and point-level results stay outside the public directory.
"""
from pathlib import Path
import json, csv, math, hashlib, collections, sys

def run(config_path):
 import arcpy
 import numpy as np
 cp=Path(config_path).resolve(); cfg=json.loads(cp.read_text(encoding='utf-8'))
 def p(key):
  v=Path(cfg[key]); return v if v.is_absolute() else (cp.parent/v).resolve()
 private=p('private_output'); public=p('public_output')
 private.mkdir(parents=True,exist_ok=False); public.mkdir(parents=True,exist_ok=False)
 records=json.loads(p('records').read_text(encoding='utf-8'))
 arrays={}; rasters={}; fingerprints={}
 for key in ['domain','flood_index','flood_classes']:
  path=p(key); r=arcpy.Raster(str(path)); rasters[key]=r
  arrays[key]=arcpy.RasterToNumPyArray(r,nodata_to_value=-9999) if key=='flood_index' else arcpy.RasterToNumPyArray(r)
  h=hashlib.sha256()
  with path.open('rb') as f:
   for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
  fingerprints[key]={'file':path.name,'sha256':h.hexdigest()}
 d=rasters['domain']; sr=d.spatialReference
 assert sr.factoryCode==32630
 for r in rasters.values():
  assert r.spatialReference.factoryCode==sr.factoryCode
  assert (r.width,r.height)==(d.width,d.height)
  assert all(abs(a-b)<1e-8 for a,b in [(r.meanCellWidth,d.meanCellWidth),(r.meanCellHeight,d.meanCellHeight),(r.extent.XMin,d.extent.XMin),(r.extent.YMax,d.extent.YMax)])
 ledger=[]; counts=collections.Counter(); wgs=arcpy.SpatialReference(4326)
 for record in records:
  a=record.get('raw_attributes',{}); flags=[]; source=record['source']
  hazard=record.get('hazard_status','review_required')
  subtype=str(a.get('Disaster_Subtype') or '').lower()
  broad_flood=hazard in ['runoff_flood_candidate','flood_candidate']
  if 'landslide' in subtype:
   flags.append('landslide_subtype_not_automatic_flood'); broad_flood=False
  date=record.get('event_date',{}).get('normalised'); eid=str(record.get('source_event_id') or '')
  if not date:flags.append('event_date_unresolved')
  if date and eid[:4].isdigit() and eid[:4]!=date[:4]:flags.append('identifier_date_year_conflict')
  if record.get('end_before_start'):flags.append('date_interval_conflict')
  if hazard=='review_required':flags.append('hazard_requires_documentary_review')
  state='invalid_geometry'; domain_code=None; index=None; cls=None; row=None; col=None
  if record.get('geometry_valid') and all(math.isfinite(record.get(k,float('nan'))) for k in ['longitude','latitude']):
   point=arcpy.PointGeometry(arcpy.Point(record['longitude'],record['latitude']),wgs).projectAs(sr).firstPoint
   col=math.floor((point.X-d.extent.XMin)/d.meanCellWidth);row=math.floor((d.extent.YMax-point.Y)/d.meanCellHeight)
   if 0<=row<d.height and 0<=col<d.width:
    domain_code=int(arrays['domain'][row,col]); state={1:'included',0:'excluded_inside_boundary',255:'outside_boundary'}.get(domain_code,'unexpected_domain_code')
    if domain_code==1:
     index=float(arrays['flood_index'][row,col]);cls=int(arrays['flood_classes'][row,col])
     assert 0<=index<=1 and 1<=cls<=5
   else:state='outside_grid'
  if state!='included':flags.append('outside_primary_calculation_support')
  flags.append('event_site_link_and_duplicate_review_pending')
  if not cfg.get('independence_author_confirmed'):flags.append('independence_confirmation_pending')
  entry={'record_uid':record['record_uid'],'source':source,'source_event_id':eid,'date':date,'hazard_status':hazard,'flood_candidate_after_subtype_screen':broad_flood,'domain_state':state,'domain_code':domain_code,'flood_index':index,'flood_class':cls,'row':row,'column':col,'flags':flags,'evaluation_approved':False}
  ledger.append(entry);counts[(source,'all',state)]+=1
  if broad_flood:counts[(source,'flood_candidate_after_subtype_screen',state)]+=1
 # Same pixel does not prove a duplicate event. This is a review flag only.
 groups=collections.defaultdict(list)
 for x in ledger:
  if x['domain_state']=='included':groups[(x['row'],x['column'])].append(x)
 for group in groups.values():
  if len(group)>1:
   for x in group:x['flags'].append('shared_pixel_review_not_duplicate_decision')
 (private/'point_support_ledger_PRIVATE.json').write_text(json.dumps(ledger,indent=2),encoding='utf-8')
 with (public/'source_domain_counts.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.writer(f);w.writerow(['source','selection','domain_state','records'])
  for k,n in sorted(counts.items()):w.writerow([*k,n])
 report={'records':len(ledger),'flood_candidates_after_subtype_screen':sum(x['flood_candidate_after_subtype_screen'] for x in ledger),'flood_candidates_in_domain':sum(x['flood_candidate_after_subtype_screen'] and x['domain_state']=='included' for x in ledger),'approved_evaluation_records':0,'flag_counts':dict(collections.Counter(flag for x in ledger for flag in x['flags'])),'rasters':fingerprints,'input_records_sha256':hashlib.sha256(p('records').read_bytes()).hexdigest(),'status':'Support audit only. No AUC, ROC, predictive accuracy, automatic deduplication or model selection.','location_statement':'Author confirms disaster sites; landslide coordinates locate damage rather than initiation. Per-record source/site linkage remains to review.','independence':'Pending author confirmation; no independence inferred from source names.'}
 if cfg.get('independence_author_confirmed'):
  report['independence']='Author confirms records were reserved for evaluation, not used to adjust criteria, scores or weights (2026-12-05). Event/spatial independence not established by this statement.'
 (public/'validation_support_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ['rasters','input_records_sha256']}))
 return report

if __name__=='__main__':run(sys.argv[1])
