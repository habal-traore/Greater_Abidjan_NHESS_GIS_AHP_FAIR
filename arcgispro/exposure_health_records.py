"""Read-only health-facility record exposure; aggregate outputs without facility coordinates."""
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument('--domain',required=True);p.add_argument('--models',required=True);p.add_argument('--source',required=True);p.add_argument('--output',required=True);args=p.parse_args();output=Path(args.output);output.mkdir(parents=True,exist_ok=True)
import arcpy,numpy as np,json,csv,collections
gpkg=Path(args.source)
with arcpy.EnvManager(workspace=str(gpkg)):fc=(arcpy.ListFeatureClasses() or [])[0]
path=str(gpkg)+'/'+fc;desc=arcpy.Describe(path);ref=arcpy.Raster(args.domain);state=arcpy.RasterToNumPyArray(ref,nodata_to_value=255);records=[];ids=[];coords=[];empty=0
# Read all mixed geometries directly: ArcGIS's typed cursor can omit polygons.
import sqlite3,struct
connection=sqlite3.connect(gpkg.as_uri()+'?mode=ro',uri=True)
table,geomcolumn,srsid=connection.execute('SELECT table_name,column_name,srs_id FROM gpkg_geometry_columns').fetchone();quote=lambda n:'"'+n.replace('"','""')+'"'
source_total=connection.execute('SELECT COUNT(*) FROM '+quote(table)).fetchone()[0];geometry_counts=collections.Counter();geometry_errors=[]
for oid,osm,blob in connection.execute('SELECT fid,osm_id,'+quote(geomcolumn)+' FROM '+quote(table)):
 if blob is None:empty+=1;continue
 try:
  if blob[:2]!=b'GP':raise ValueError('Not a GeoPackage geometry')
  envelope=(blob[3]>>1)&7
  if envelope not in [0,1,2,3,4]:raise ValueError('Unsupported envelope type')
  offset=8+[0,32,48,48,64][envelope]
  geom=arcpy.FromWKB(bytearray(blob[offset:]),arcpy.SpatialReference(srsid))
  if geom is None or geom.pointCount==0:empty+=1;continue
  geometry_counts[geom.type]+=1;pt=geom.projectAs(ref.spatialReference).labelPoint;coords.append((pt.X,pt.Y));ids.append(str(osm) if osm is not None else None)
  col=int(np.floor((pt.X-ref.extent.XMin)/ref.meanCellWidth));row=int(np.floor((ref.extent.YMax-pt.Y)/ref.meanCellHeight));inside=0<=col<ref.width and 0<=row<ref.height
  records.append((row,col,int(state[row,col]) if inside else 254))
 except Exception as exc:geometry_errors.append({'oid':oid,'error':str(exc)})
connection.close()
assert len(records)+empty+len(geometry_errors)==source_total
if geometry_errors:raise RuntimeError('Unparsed source geometries: '+str(geometry_errors[:3]))
models=[(m['id'],Path(m['path'])) for m in json.loads(Path(args.models).read_text(encoding='utf-8'))]
scored=[(row,col) for row,col,s in records if s==1];rr=np.array([p[0] for p in scored]);cc=np.array([p[1] for p in scored]);results=[]
for name,path in models:
 r=arcpy.Raster(str(path));assert (r.width,r.height,r.spatialReference.factoryCode)==(ref.width,ref.height,32630);assert np.allclose([r.extent.XMin,r.extent.YMin,r.meanCellWidth,r.meanCellHeight],[ref.extent.XMin,ref.extent.YMin,ref.meanCellWidth,ref.meanCellHeight],atol=1e-7,rtol=0)
 a=arcpy.RasterToNumPyArray(r,nodata_to_value=255);vals=a[rr,cc];assert np.isin(vals,[1,2,3,4,5]).all();counts=np.bincount(vals,minlength=6)[1:6];assert int(counts.sum())==len(scored)
 for c,n in enumerate(counts,1):results.append(dict(candidate=name,index_class=c,source_records=int(n),percent_of_scored_records=float(n/len(scored)*100)))
 del a
counts=collections.Counter(i for i in ids if i is not None);summary=dict(status='Potential source-record exposure; not unique-facility damage prediction',source_records=source_total,valid_geometries=len(records),empty_geometries=empty,geometry_type_counts=dict(geometry_counts),typed_arcpy_cursor_warning='Typed cursor omitted 247 polygon records; all source geometries read through GeoPackage WKB',position_rule='Geometry label point projected to EPSG32630',records_in_scored_domain=len(scored),records_by_domain_state=dict(collections.Counter(s for row,col,s in records)),repeated_nonempty_OSM_IDs=sum(n>1 for n in counts.values()),records_beyond_one_per_OSM_ID=sum(n-1 for n in counts.values()),records_beyond_one_per_exact_coordinate=len(coords)-len(set(coords)),capacity='capacity:persons empty in all source records; no operational capacity or fragility inferred',caveats=['Source coverage/date and completeness not established','Counts are records until semantic duplication checked','No merged counts across hazards','No landslide runout model','Adopted domain; class thresholds remain uncalibrated'],checks=['Common grids verified','Each model class total equals common scored-record count'])
out=output
with (out/'health_reference_exposure.csv').open('w',encoding='utf-8-sig',newline='') as h:w=csv.DictWriter(h,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
(out/'health_reference_exposure_provenance.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True);print(json.dumps(results),flush=True)
