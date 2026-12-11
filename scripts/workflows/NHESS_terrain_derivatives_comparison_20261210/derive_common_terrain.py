from nhess_runtime import workspace_dir, local_path
"""Apply identical terrain chains; no land/water scoring mask during flow routing."""
from pathlib import Path
import arcpy,json,time
import numpy as np
from osgeo import gdal
R=workspace_dir('NHESS_terrain_derivatives_comparison_20261210');O=R/'calculated';gdal.UseExceptions();arcpy.CheckOutExtension('Spatial');manifest=json.loads((R/'processing_manifest_PRIVATE.json').read_text(encoding='utf-8'));chains=[]
for product in ['asf_EGM2008','copernicus_EGM2008','asf_ellipsoid','copernicus_ellipsoid']:
 folder=O/product;folder.mkdir(exist_ok=True);dem=O/(product+'.tif');paths={k:folder/(k+'.tif') for k in ['filled','slope','direction','accumulation','TWI']};t=time.monotonic();print('Starting '+product,flush=True)
 with arcpy.EnvManager(overwriteOutput=True,outputCoordinateSystem=arcpy.SpatialReference(32630),cellSize=30,snapRaster=str(dem),extent=str(dem),mask=None,parallelProcessingFactor='0',compression='LZW'):
  arcpy.sa.Fill(str(dem)).save(str(paths['filled']));print(product+' Fill done',flush=True)
  arcpy.sa.Slope(str(paths['filled']),'DEGREE',1,'PLANAR','METER','CPU_ONLY').save(str(paths['slope']));print(product+' slope done',flush=True)
  arcpy.sa.FlowDirection(str(paths['filled']),'NORMAL',None,'D8').save(str(paths['direction']));print(product+' direction done',flush=True)
  arcpy.sa.FlowAccumulation(str(paths['direction']),None,'DOUBLE','D8').save(str(paths['accumulation']));print(product+' accumulation done',flush=True)
 ds=gdal.Open(str(paths['slope']));s=ds.ReadAsArray().astype('float64');ad=gdal.Open(str(paths['accumulation']));f=ad.ReadAsArray();valid=(s!=ds.GetRasterBand(1).GetNoDataValue())&(f>=0)&np.isfinite(f)&np.isfinite(s);r=s*(3.14/180);den=np.full(s.shape,.001,dtype='float64');positive=valid&(r>0);den[positive]=np.tan(r[positive]);out=np.full(s.shape,-9999,dtype='float32');out[valid]=np.log(((f[valid]+1)*30)/den[valid]);x=gdal.GetDriverByName('GTiff').Create(str(paths['TWI']),ds.RasterXSize,ds.RasterYSize,1,gdal.GDT_Float32,options=['COMPRESS=LZW']);x.SetGeoTransform(ds.GetGeoTransform());x.SetProjection(ds.GetProjection());x.GetRasterBand(1).SetNoDataValue(-9999);x.GetRasterBand(1).WriteArray(out);x=None
 inputds=gdal.Open(str(dem));inputz=inputds.ReadAsArray();filled=gdal.Open(str(paths['filled'])).ReadAsArray();v=(inputz!=-9999);delta=filled[v].astype(float)-inputz[v].astype(float);assert np.min(delta)>=-1e-5
 item={'product':product,'seconds':time.monotonic()-t,'paths':{k:str(v) for k,v in paths.items()},'fill_changed_pct':100*float(np.mean(delta>1e-5)),'maximum_fill_m':float(delta.max()),'valid_TWI_cells':int(valid.sum()),'zero_slope_pct_of_valid':100*float(np.mean(s[valid]==0))};chains.append(item);manifest['chains']=chains;manifest['status']='processing';(R/'processing_manifest_PRIVATE.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print(json.dumps(item),flush=True)
manifest['status']='complete';manifest['arcgis_version']=arcpy.GetInstallInfo().get('Version');(R/'processing_manifest_PRIVATE.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');arcpy.CheckInExtension('Spatial')
