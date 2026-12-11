"""Count building polygon records by candidate class using interior label points.
CLI inputs only. ArcGIS Pro plus numpy and pyproj required. No source mutation.
"""
import argparse,json,csv,collections
from pathlib import Path

def run(source,domain,models_json,output):
 import arcpy,numpy as np
 from pyproj import Transformer
 source=Path(source);output=Path(output);output.mkdir(parents=True,exist_ok=False)
 if source.suffix.lower()!='.shp':raise ValueError('This adapter is for shapefiles; mixed GeoPackages require their own reader')
 desc=arcpy.Describe(str(source))
 if desc.shapeType!='Polygon' or desc.spatialReference.factoryCode!=4326:raise ValueError('Expected source polygons in EPSG4326')
 ref=arcpy.Raster(str(domain))
 if ref.spatialReference.factoryCode!=32630:raise ValueError('Expected analysis domain in EPSG32630')
 states=arcpy.RasterToNumPyArray(ref,nodata_to_value=255);to_geo=Transformer.from_crs(32630,4326,always_xy=True);to_grid=Transformer.from_crs(4326,32630,always_xy=True)
 xs=np.linspace(ref.extent.XMin,ref.extent.XMax,101);ys=np.linspace(ref.extent.YMin,ref.extent.YMax,101);ex=np.r_[xs,xs,np.repeat(ref.extent.XMin,101),np.repeat(ref.extent.XMax,101)];ey=np.r_[np.repeat(ref.extent.YMin,101),np.repeat(ref.extent.YMax,101),ys,ys];lon,lat=to_geo.transform(ex,ey)
 xmin,xmax,ymin,ymax=min(lon),max(lon),min(lat),max(lat);ring=arcpy.Array([arcpy.Point(xmin,ymin),arcpy.Point(xmin,ymax),arcpy.Point(xmax,ymax),arcpy.Point(xmax,ymin),arcpy.Point(xmin,ymin)]);spatial=arcpy.Polygon(ring,arcpy.SpatialReference(4326))
 coords=[];ids=[];missing=0
 total=int(arcpy.management.GetCount(str(source))[0])
 with arcpy.da.SearchCursor(str(source),['osm_id','SHAPE@'],spatial_filter=spatial,spatial_relationship='INTERSECTS') as cursor:
  for osm,geom in cursor:
   if geom is None or geom.pointCount==0:missing+=1;continue
   pt=geom.labelPoint;coords.append((pt.X,pt.Y));ids.append(str(osm) if osm is not None and str(osm).strip() else None)
 if not coords:raise ValueError('No source polygons intersect analysis envelope')
 xy=np.asarray(coords);x,y=to_grid.transform(xy[:,0],xy[:,1]);cols=np.floor((x-ref.extent.XMin)/ref.meanCellWidth).astype(int);rows=np.floor((ref.extent.YMax-y)/ref.meanCellHeight).astype(int);inside=(cols>=0)&(cols<ref.width)&(rows>=0)&(rows<ref.height);support=np.full(len(rows),254,dtype=np.uint8);support[inside]=states[rows[inside],cols[inside]];mask=support==1;results=[]
 for model in json.loads(Path(models_json).read_text(encoding='utf-8')):
  raster=arcpy.Raster(model['path']);assert (raster.width,raster.height,raster.spatialReference.factoryCode)==(ref.width,ref.height,32630);assert np.allclose([raster.extent.XMin,raster.extent.YMin,raster.meanCellWidth,raster.meanCellHeight],[ref.extent.XMin,ref.extent.YMin,ref.meanCellWidth,ref.meanCellHeight],atol=1e-7,rtol=0)
  a=arcpy.RasterToNumPyArray(raster,nodata_to_value=255);v=a[rows[mask],cols[mask]];assert np.isin(v,[1,2,3,4,5]).all();counts=np.bincount(v,minlength=6)[1:6];assert int(counts.sum())==int(mask.sum())
  for c,n in enumerate(counts,1):results.append(dict(candidate=model['id'],index_class=c,source_polygon_records=int(n),percent_of_scored_records=float(n/mask.sum()*100)))
  del a
 idcount=collections.Counter(v for v in ids if v is not None);summary=dict(status='Exploratory polygon-record exposure, not damage or unique-building counts',source_filename=source.name,total_source_records=total,source_records_intersecting_envelope=len(coords)+missing,empty_geometries_in_selection=missing,selected_valid_records=len(coords),scored_domain_records=int(mask.sum()),records_by_state={str(k):int(n) for k,n in zip(*np.unique(support,return_counts=True))},source_geometry='Polygon',assignment='Interior label point; not footprint-area intersection',repeated_source_IDs=sum(n>1 for n in idcount.values()),records_beyond_one_per_source_ID=sum(n-1 for n in idcount.values()),records_beyond_one_per_exact_labelpoint=len(coords)-len(set(coords)),checks=['Common grids checked','Class totals equal scored-record denominator','All selected polygons accounted for'],limitations=['Source version/date/coverage and semantic duplicates pending','Representative location may omit footprint exposure across classes','No source versions merged','No structural fragility, occupancy or runout model','No addition of counts across hazards without overlap analysis'])
 assert sum(summary['records_by_state'].values())==len(coords)
 with (output/'building_exposure.csv').open('w',encoding='utf-8',newline='') as h:w=csv.DictWriter(h,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
 (output/'provenance.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['source','domain','models_json','output']:p.add_argument(name)
 a=p.parse_args();run(a.source,a.domain,a.models_json,a.output)
