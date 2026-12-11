"""Create the author-adopted binary terrestrial analysis mask, not a susceptibility model."""
import argparse,json,hashlib
from pathlib import Path

def build(states,boundary,output):
 import arcpy,numpy as np
 output=Path(output);output.mkdir(parents=True,exist_ok=False);ref=arcpy.Raster(str(states));b=arcpy.Raster(str(boundary))
 assert (ref.width,ref.height,ref.spatialReference.factoryCode)==(b.width,b.height,b.spatialReference.factoryCode)
 attrs=lambda r:[r.extent.XMin,r.extent.YMin,r.extent.XMax,r.extent.YMax,r.meanCellWidth,r.meanCellHeight]
 assert np.allclose(attrs(ref),attrs(b),atol=1e-7,rtol=0)
 s=arcpy.RasterToNumPyArray(ref,nodata_to_value=255);boundary_inside=arcpy.RasterToNumPyArray(b,nodata_to_value=255)==1;assert set(np.unique(s))<={0,1,2,3,4,5,6,255}
 included=(s==1)&boundary_inside
 if not np.array_equal(included,s==1):raise ValueError('Adopted mask would change previous scored domain')
 mask=np.full(s.shape,255,dtype=np.uint8);mask[boundary_inside]=0;mask[included]=1
 p=output/'primary_terrestrial_domain.tif';r=arcpy.NumPyArrayToRaster(mask,arcpy.Point(ref.extent.XMin,ref.extent.YMin),ref.meanCellWidth,ref.meanCellHeight,255);r.save(str(p.resolve()));arcpy.management.DefineProjection(str(p),ref.spatialReference)
 actual=arcpy.Raster(str(p));stored=arcpy.RasterToNumPyArray(actual,nodata_to_value=255);assert np.array_equal(stored,mask);assert np.allclose(attrs(actual),attrs(ref),atol=1e-7,rtol=0)
 summary=dict(status='Author-adopted primary analysis domain; not approval of weights/scores/validation',author_decision_date='2026-12-04',codes={'1':'Included complete-data terrestrial domain','0':'Excluded within study boundary, not a low susceptibility score','255':'Outside study boundary / NoData'},cells_included=int(included.sum()),area_included_km2=float(included.sum()*ref.meanCellWidth*ref.meanCellHeight/1e6),cells_excluded_within_boundary=int(((mask==0)).sum()),crs=ref.spatialReference.factoryCode,grid=attrs(ref),unchanged_relative_to_previous_state1=True,policy=['Include mapped wetlands where not permanent water and all criteria available','Exclude permanent water','Withhold mapped seasonal or unresolved-water surfaces without assigning susceptibility scores','Exclude missing/unknown criteria; do not impute low scores','Retain all exclusions as separately described domain states'],sha256=hashlib.sha256(p.read_bytes()).hexdigest(),checks=['Reference grid','Exact stored pixels','Previous scored domain unchanged'])
 (output/'primary_domain_metadata.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('states');p.add_argument('boundary');p.add_argument('output');a=p.parse_args();build(a.states,a.boundary,a.output)
