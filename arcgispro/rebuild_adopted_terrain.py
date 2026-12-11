"""Rebuild the recovered ASF terrain chain; compare stored pixels, not accuracy."""
from pathlib import Path
import json,argparse,time
import arcpy,numpy as np
from osgeo import gdal
gdal.UseExceptions()
def compare(actual,expected):
 a=gdal.Open(str(actual));b=gdal.Open(str(expected));result={'actual':str(actual),'reference':str(expected),'same_size':[a.RasterXSize,a.RasterYSize]==[b.RasterXSize,b.RasterYSize],'same_grid':np.allclose(a.GetGeoTransform(),b.GetGeoTransform(),rtol=0,atol=1e-7)}
 if not result['same_size'] or not result['same_grid']:return result
 n=same=mismatch=0;ss=maximum=0.
 for row in range(0,a.RasterYSize,128):
  h=min(128,a.RasterYSize-row);x=a.ReadAsArray(0,row,a.RasterXSize,h);y=b.ReadAsArray(0,row,b.RasterXSize,h);va=x!=a.GetRasterBand(1).GetNoDataValue();vb=y!=b.GetRasterBand(1).GetNoDataValue();mismatch+=int(np.sum(va!=vb));valid=va&vb;delta=x[valid].astype(float)-y[valid].astype(float);n+=delta.size;same+=int(np.sum(delta==0));ss+=float(np.sum(delta*delta));maximum=max(maximum,float(np.abs(delta).max(initial=0)))
 result.update(valid_cells=n,exact_pixels=same,mask_mismatch=mismatch,max_absolute_difference=maximum,RMSE=(ss/n)**.5 if n else None,all_values_and_masks_identical=n==same and mismatch==0);return result
def build(source,reference_dir,output):
 out=Path(output);out.mkdir(parents=True,exist_ok=False);arcpy.CheckOutExtension('Spatial');ref=Path(reference_dir);checks=[];start=time.monotonic()
 def save(raster,name):
  p=out/name;raster.save(str(p));entry=compare(p,ref/name);checks.append(entry);(out/'replay_checks.json').write_text(json.dumps(checks,indent=2));print(json.dumps(entry),flush=True);return str(p)
 with arcpy.EnvManager(overwriteOutput=False,compression='LZW',parallelProcessingFactor='0'):
  filled=save(arcpy.sa.Fill(source),'1-Remplissage.tif')
  direction=save(arcpy.sa.FlowDirection(filled,'NORMAL',None,'D8'),'2-Direction_flux.tif')
  accumulation=save(arcpy.sa.FlowAccumulation(direction,None,'FLOAT','D8'),'3-Accumulation_flux.tif')
  slope=save(arcpy.sa.Slope(filled,'DEGREE',1,'PLANAR','METER','GPU_THEN_CPU'),'4-Pente_degre.tif')
  radians=save(arcpy.Raster(slope)*(3.14/180),'5-Pente_en_radian.tif')
  tangent=save(arcpy.sa.Con(arcpy.Raster(radians)>0,arcpy.sa.Tan(radians),0.001),'6-Tangente_pente.tif')
  numerator=save((arcpy.Raster(accumulation)+1)*12.499754749024397,'7-Accumulation_flux_ajusté.tif')
  twi=save(arcpy.sa.Ln(arcpy.Raster(numerator)/arcpy.Raster(tangent)),'8-TWI.tif')
 arcpy.CheckInExtension('Spatial');report={'steps':checks,'all_steps_exact':all(x.get('all_values_and_masks_identical',False) for x in checks),'seconds':time.monotonic()-start,'accuracy_validation':False,'originals_modified':False};(out/'terrain_replay_report.json').write_text(json.dumps(report,indent=2));return report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('reference_dir');p.add_argument('output');a=p.parse_args();build(a.source,a.reference_dir,a.output)
