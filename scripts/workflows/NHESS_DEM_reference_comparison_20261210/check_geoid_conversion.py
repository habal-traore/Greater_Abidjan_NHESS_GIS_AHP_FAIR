from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import json
import numpy as np
from osgeo import osr,gdal
R=workspace_dir('NHESS_DEM_reference_comparison_20261210');gdal.UseExceptions();osr.UseExceptions()
a=np.load(R/'calculated/comparison_arrays.npz');selected=a['selected'];gt=a['geotransform'];ix=np.flatnonzero(selected);ix=ix[np.linspace(0,len(ix)-1,9).astype(int)]
# Explicit longitude/latitude CRS avoids the EPSG latitude/longitude axis order in a user-specified pipeline.
s=osr.SpatialReference();s.SetFromUserInput('+proj=longlat +datum=WGS84 +type=crs');grid=(R/'official_downloads/us_nga_egm08_25.tif').as_posix();operation=f'+proj=pipeline +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=vgridshift +grids={grid} +multiplier=1 +step +proj=unitconvert +xy_in=rad +xy_out=deg';opts=osr.CoordinateTransformationOptions();opts.SetOperation(operation);tr=osr.CreateCoordinateTransformation(s,s,opts);rows=[]
for i in ix:
 row,col=np.unravel_index(i,selected.shape);lon=gt[0]+(col+.5)*gt[1];lat=gt[3]+(row+.5)*gt[5];N=tr.TransformPoint(float(lon),float(lat),0)[2];raster=float(a['geoid2008'][row,col]);rows.append({'longitude':lon,'latitude':lat,'PROJ_H0_to_h_m':N,'raster_N_m':raster,'difference_m':raster-N})
maximum=max(abs(x['difference_m']) for x in rows);assert maximum<0.0001
(R/'geoid_conversion_check.json').write_text(json.dumps({'pipeline':operation,'axis_order':'longitude latitude','controls':rows,'max_difference_m':maximum,'passed':True},indent=2));print('Vertical conversion checked against explicit PROJ pipeline; maximum difference (m):',maximum)
