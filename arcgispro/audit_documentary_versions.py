"""Compare documentary source versions using an external paths configuration.

CLI: python audit_documentary_versions.py CONFIG.local.json
Aggregate coordinate-copy matches are not measurements of location accuracy.
Only point feature classes are compared. No records are relabelled or moved.
"""
from pathlib import Path
import json,collections,sys

def run(config_path):
 import arcpy
 import numpy as np
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def resolve(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 out=resolve(cfg['output']);out.mkdir(parents=True,exist_ok=False)
 records=json.loads(resolve(cfg['records']).read_text(encoding='utf-8'))
 references={source:np.array([(r['longitude'],r['latitude']) for r in records if r['source']==source and r.get('geometry_valid')]) for source in sorted({r['source'] for r in records})}
 sr=arcpy.SpatialReference(4326);results=[]
 for spec in cfg['datasets']:
  path=str(resolve(spec['path']));item={'label':spec['label'],'exists':bool(arcpy.Exists(path))}
  if not item['exists']:results.append(item);continue
  desc=arcpy.Describe(path);item['geometry_type']=desc.shapeType
  fields=[f.name for f in arcpy.ListFields(path) if f.type not in ['Geometry','Blob','Raster','OID']]
  selected=[f for f in fields if any(t in f.lower() for t in ['date','year']) or f in ['Local_site','PHE','Degats','y2']]
  counts={f:collections.Counter() for f in selected};nonblank=collections.Counter();xy=[];n=0
  with arcpy.da.SearchCursor(path,['SHAPE@']+selected) as cur:
   for geom,*values in cur:
    n+=1
    for field,v in zip(selected,values):
     if v is not None and str(v).strip():nonblank[field]+=1;counts[field][str(v)]+=1
    if desc.shapeType=='Point' and geom and geom.pointCount:
     pt=geom.projectAs(sr).firstPoint;xy.append((pt.X,pt.Y))
  item.update(records=n,selected_field_completeness={f:{'nonblank':nonblank[f],'distinct':len(counts[f]),'value_counts':dict(counts[f])} for f in selected})
  if xy:
   item['coordinate_copy_matches']={}
   for source,ref in references.items():
    if len(ref):
     distances=np.min(np.sqrt(np.sum((np.array(xy)[:,None,:]-ref[None,:,:])**2,axis=2)),axis=1)
     item['coordinate_copy_matches'][source]=int(np.sum(distances<=1e-7))
   item['valid_point_geometries']=len(xy)
  results.append(item)
 report={'datasets':results,'comparison_tolerance_degrees':1e-7,'meaning':'Same-coordinate copy comparison only; not event matching, positional accuracy or verified absence. Dataset labels are not treated as source provenance.'}
 (out/'documentary_version_audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
 print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
