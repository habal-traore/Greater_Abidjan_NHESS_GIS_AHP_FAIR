"""Assign native population-cell counts to candidate classes by cell centre.
Adopted terrestrial domain. No bilinear interpolation, losses or risk probability.
"""
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument('--domain',required=True);p.add_argument('--models',required=True);p.add_argument('--source',required=True);p.add_argument('--output',required=True);args=p.parse_args();output=Path(args.output);output.mkdir(parents=True,exist_ok=True)
import sys,json,math,csv
sys.path.insert(0,str(Path('work/vendor').resolve()))
from pyproj import Transformer
import arcpy,numpy as np
out=output;ref=arcpy.Raster(args.domain);state=arcpy.RasterToNumPyArray(ref,nodata_to_value=255)
to_geo=Transformer.from_crs(32630,4326,always_xy=True);to_utm=Transformer.from_crs(4326,32630,always_xy=True)
xs=np.linspace(ref.extent.XMin,ref.extent.XMax,101);ys=np.linspace(ref.extent.YMin,ref.extent.YMax,101);ex=np.r_[xs,xs,np.repeat(ref.extent.XMin,101),np.repeat(ref.extent.XMax,101)];ey=np.r_[np.repeat(ref.extent.YMin,101),np.repeat(ref.extent.YMax,101),ys,ys];lon,lat=to_geo.transform(ex,ey)
path=args.source;pop=arcpy.Raster(path);dx=pop.meanCellWidth;dy=pop.meanCellHeight
x0=pop.extent.XMin+math.floor((min(lon)-pop.extent.XMin)/dx)*dx;y0=pop.extent.YMin+math.floor((min(lat)-pop.extent.YMin)/dy)*dy;nc=math.ceil((max(lon)-x0)/dx);nr=math.ceil((max(lat)-y0)/dy)
a=arcpy.RasterToNumPyArray(pop,arcpy.Point(x0,y0),nc,nr).astype(float);valid=np.isfinite(a);nd=pop.noDataValue
if nd is not None and np.isfinite(nd):valid &= a!=nd
i,j=np.nonzero(valid);values=a[i,j];assert np.all(values>=0);longitude=x0+(j+.5)*dx;latitude=y0+(nr-i-.5)*dy;del a
x,y=to_utm.transform(longitude,latitude);col=np.floor((x-ref.extent.XMin)/ref.meanCellWidth).astype(int);row=np.floor((ref.extent.YMax-y)/ref.meanCellHeight).astype(int);inside=(col>=0)&(col<ref.width)&(row>=0)&(row<ref.height)
# Independent projection sanity check on nine actual native cell centres.
errors=[]
for k in np.linspace(0,len(values)-1,9,dtype=int):
 point=arcpy.PointGeometry(arcpy.Point(longitude[k],latitude[k]),arcpy.SpatialReference(4326)).projectAs(ref.spatialReference).firstPoint;errors.append(float(np.hypot(point.X-x[k],point.Y-y[k])))
assert max(errors)<.01
support=np.full(len(values),254,dtype=np.uint8);support[inside]=state[row[inside],col[inside]];scored=support==1;total=float(values.sum());bystate={str(s):float(values[support==s].sum()) for s in np.unique(support)};assert np.isclose(sum(bystate.values()),total,rtol=1e-12)
models=[(m['id'],Path(m['path'])) for m in json.loads(Path(args.models).read_text(encoding='utf-8'))]
result=[]
for name,path in models:
 r=arcpy.Raster(str(path));assert (r.width,r.height,r.spatialReference.factoryCode)==(ref.width,ref.height,32630);assert np.allclose([r.extent.XMin,r.extent.YMin,r.meanCellWidth,r.meanCellHeight],[ref.extent.XMin,ref.extent.YMin,ref.meanCellWidth,ref.meanCellHeight],atol=1e-7,rtol=0)
 raster=arcpy.RasterToNumPyArray(r,nodata_to_value=255);classes=raster[row[scored],col[scored]];assert np.all(np.isin(classes,[1,2,3,4,5]));sums=np.bincount(classes,weights=values[scored],minlength=6)[1:6];assert np.isclose(sums.sum(),values[scored].sum(),rtol=1e-12)
 for c,n in enumerate(sums,1):result.append(dict(candidate=name,index_class=c,index_lower=(c-1)/5,index_upper=c/5,estimated_people=float(n),percent_of_population_in_scored_domain=float(n/sums.sum()*100)))
 del raster
with (out/'population_reference_exposure.csv').open('w',encoding='utf-8-sig',newline='') as h:w=csv.DictWriter(h,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
metadata=dict(status='Potential exposure to adopted reference index classes; not people affected',population_source='civ_general_2020.tif',population_valid_native_cells=len(values),native_window_bounds=[x0,y0,x0+nc*dx,y0+nr*dy],native_window_total=total,scored_domain_total=float(values[scored].sum()),population_by_domain_state=bystate,state_labels={'0': 'Excluded within study boundary: water or incomplete criteria', '1': 'Adopted common terrestrial domain', '254': 'Outside working raster rectangle', '255': 'Outside study boundary within raster rectangle'},assignment='Sum estimated native people assigned by projected cell centre; counts not resampled',max_projection_difference_against_arcpy_m=max(errors),checks=['Window sum equals scored plus excluded','Each model class sum equals same scored population','Projected-centre benchmark below 0.01m','Common raster grid verified'],caveats=['Population source version/year still to verify','Native NoData not imputed as observed zero population','Boundary effects from cell-centre assignment','Reference class thresholds uncalibrated','No sum across flood and landslide: possible overlapping populations'])
(out/'population_reference_exposure_provenance.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8');print(json.dumps(metadata),flush=True)
