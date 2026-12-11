from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import json
from osgeo import osr,gdal
import numpy as np
R=workspace_dir('NHESS_terrain_derivatives_comparison_20261210');gdal.UseExceptions();osr.UseExceptions();s=np.load(R/'calculated/comparison_support.npz');common=s['common'];ix=np.flatnonzero(common);ix=ix[np.linspace(0,len(ix)-1,9).astype(int)];d=gdal.Open(str(R/'calculated/geoid2008_30m.tif'));a=d.ReadAsArray();gt=d.GetGeoTransform();utm=osr.SpatialReference();utm.ImportFromEPSG(32630);utm.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);geo=osr.SpatialReference();geo.SetFromUserInput('+proj=longlat +datum=WGS84 +type=crs');xy=osr.CoordinateTransformation(utm,geo);grid=(R.parent/'NHESS_DEM_reference_comparison_20261210/official_downloads/us_nga_egm08_25.tif').as_posix();operation=f'+proj=pipeline +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=vgridshift +grids={grid} +multiplier=1 +step +proj=unitconvert +xy_in=rad +xy_out=deg';options=osr.CoordinateTransformationOptions();options.SetOperation(operation);vertical=osr.CreateCoordinateTransformation(geo,geo,options);rows=[]
for i in ix:
 row,col=np.unravel_index(i,common.shape);x=gt[0]+(col+.5)*30;y=gt[3]-(row+.5)*30;lon,lat,_=xy.TransformPoint(float(x),float(y));n=vertical.TransformPoint(lon,lat,0)[2];raster=float(a[row,col]);rows.append({'x':x,'y':y,'longitude':lon,'latitude':lat,'PROJ_N_m':n,'raster_N_m':raster,'difference_m':raster-n})
maximum=max(abs(x['difference_m']) for x in rows);assert maximum<.0001
(R/'geoid_projection_check.json').write_text(json.dumps({'passed':True,'max_difference_m':maximum,'control_points':rows,'note':'Source geoid is a technical transformation grid; EPSG4326 assigned only to regional working copy to express its documented longitude/latitude coordinates.'},indent=2));print('Geoid projection verified:',maximum,'m maximum difference')
