"""Check a declared multi-position observation against a fixed raster grid.
CLI: python audit_grouped_flood_observation.py CONFIG.local.json
Aggregate contextual extraction only; no ROC, accuracy or independent-event count.
"""
from pathlib import Path
import json,math,collections,hashlib,sys

def run(config_path):
 import arcpy
 import numpy as np
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 decisions=json.loads(local(cfg['decisions']).read_text(encoding='utf-8'))
 source=local(cfg['records']);assert hashlib.sha256(source.read_bytes()).hexdigest()==decisions['expected_input_sha256']
 group=next(g for g in decisions['observation_groups'] if g['group_id']==cfg['group_id'])
 records={r['record_uid']:r for r in json.loads(source.read_text(encoding='utf-8'))}
 rasters={k:arcpy.Raster(str(local(cfg[k]))) for k in ['domain','flood_index','flood_classes']}
 domain=rasters['domain'];sr=domain.spatialReference
 for raster in rasters.values():
  assert raster.spatialReference.factoryCode==sr.factoryCode==32630
  assert (raster.width,raster.height)==(domain.width,domain.height)
  assert all(abs(a-b)<1e-8 for a,b in [(raster.extent.XMin,domain.extent.XMin),(raster.extent.YMax,domain.extent.YMax),(raster.meanCellWidth,domain.meanCellWidth),(raster.meanCellHeight,domain.meanCellHeight)])
 arrays={k:arcpy.RasterToNumPyArray(r,nodata_to_value=-9999) if k=='flood_index' else arcpy.RasterToNumPyArray(r) for k,r in rasters.items()}
 wgs=arcpy.SpatialReference(4326);rows=[];xy=[]
 for uid in group['record_uids']:
  record=records[uid];point=arcpy.PointGeometry(arcpy.Point(record['longitude'],record['latitude']),wgs).projectAs(sr).firstPoint;xy.append((point.X,point.Y))
  col=math.floor((point.X-domain.extent.XMin)/domain.meanCellWidth);row=math.floor((domain.extent.YMax-point.Y)/domain.meanCellHeight)
  state='outside_grid';code=None;index=None;cls=None
  if 0<=col<domain.width and 0<=row<domain.height:
   code=int(arrays['domain'][row,col]);state={1:'included',0:'excluded_inside_boundary',255:'outside_boundary'}.get(code,'unexpected_code')
   if code==1:index=float(arrays['flood_index'][row,col]);cls=int(arrays['flood_classes'][row,col]);assert 0<=index<=1 and 1<=cls<=5
  rows.append({'record_uid':uid,'row':row,'column':col,'domain_state':state,'flood_index':index,'diagnostic_class':cls,'x_utm':point.X,'y_utm':point.Y})
 public=local(cfg['public_output']);private=local(cfg['private_output']);public.mkdir(parents=True,exist_ok=False);private.mkdir(parents=True,exist_ok=False)
 (private/'group_grid_positions_PRIVATE.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
 included=[r for r in rows if r['domain_state']=='included'];maxsep=max((math.dist(a,b) for a in xy for b in xy),default=0)
 report={'group_id':group['group_id'],'reported_date':group['reported_date'],'position_records':len(rows),'author_confirmed_observation_units':1,'position_records_are_independent_events':False,'domain_state_counts':dict(collections.Counter(r['domain_state'] for r in rows)),'distinct_sampled_cells':len({(r['row'],r['column']) for r in included}),'maximum_separation_between_supplied_positions_m':maxsep,'flood_index_min':min((r['flood_index'] for r in included),default=None),'flood_index_max':max((r['flood_index'] for r in included),default=None),'diagnostic_class_position_counts':dict(collections.Counter(str(r['diagnostic_class']) for r in included)),'selection':'Group membership fixed by source/author evidence before model-value extraction. No positions moved or dropped based on susceptibility.','scope':'Contextual extraction for one observed road segment. Not ROC, predictive accuracy or eight independent events. Coordinate separation is not positional uncertainty. No line or inundation polygon is inferred from point order.','temporal_limit':'Reported event2017 compared with fixed reference criteria including2020 land cover; no temporal prediction claim.','rasters':{k:{'file':local(cfg[k]).name,'sha256':hashlib.sha256(local(cfg[k]).read_bytes()).hexdigest()} for k in rasters}}
 (public/'grouped_observation_grid_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
