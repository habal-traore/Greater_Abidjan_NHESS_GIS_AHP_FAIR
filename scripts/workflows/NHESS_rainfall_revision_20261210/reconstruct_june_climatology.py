from nhess_runtime import workspace_dir, local_path
"""Rebuild June 1991–2020 CHIRPS v2 climatology at native 0.05 degree grid."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
import json,hashlib,math,csv,gzip
import requests,numpy as np
from osgeo import gdal,ogr,osr
R=workspace_dir('NHESS_rainfall_revision_20261210');RAW=R/'official_downloads';CROP=R/'annual_native_crops';RAW.mkdir(exist_ok=True);CROP.mkdir(exist_ok=True)
gdal.UseExceptions()
cfg=json.loads((R.parent/'NHESS_study_area_notebook/study_area_inputs.local.json').read_text(encoding='utf-8'))
ds=ogr.Open(cfg['study_boundary']);layer=ds.GetLayer()
feature=layer.GetNextFeature();boundary=feature.GetGeometryRef().Clone()
src=layer.GetSpatialRef().Clone();src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);dst=osr.SpatialReference();dst.ImportFromEPSG(4326);dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
boundary.Transform(osr.CoordinateTransformation(src,dst));xmin,xmax,ymin,ymax=boundary.GetEnvelope()
base='https://data.chc.ucsb.edu/products/CHIRPS/v2.0/global_monthly/tifs/'
def acquire(year):
    name=f'chirps-v2.0.{year}.06.tif.gz';p=RAW/name;url=base+name
    if not p.exists():
        error=None
        for attempt in range(3):
            try:
                response=requests.get(url,timeout=(15,45));response.raise_for_status();content=response.content
                assert content[:2]==b'\x1f\x8b';gzip.decompress(content)
                temp=p.with_suffix('.download');temp.write_bytes(content);temp.replace(p);error=None;break
            except Exception as e:error=e
        if error:raise RuntimeError(f'{year}: {error}')
    return {'year':year,'month':6,'url':url,'filename':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
records=[]
with ThreadPoolExecutor(max_workers=4) as pool:
    jobs={pool.submit(acquire,y):y for y in range(1991,2021)}
    for future in as_completed(jobs):
        r=future.result();records.append(r);print(f"CHIRPS June {r['year']} verified ({r['bytes']/1e6:.1f} MB)",flush=True)
records.sort(key=lambda r:r['year']);assert [r['year'] for r in records]==list(range(1991,2021))
arrays=[];gtout=None;proj=None;annual=[]
for rec in records:
    p=RAW/rec['filename'];ds=gdal.Open('/vsigzip/'+str(p).replace('\\','/'));gt=ds.GetGeoTransform();assert abs(gt[1]-.05)<1e-8 and abs(gt[5]+.05)<1e-8
    c0=math.floor((xmin-gt[0])/gt[1])-1;c1=math.ceil((xmax-gt[0])/gt[1])+1
    r0=math.floor((ymax-gt[3])/gt[5])-1;r1=math.ceil((ymin-gt[3])/gt[5])+1
    band=ds.GetRasterBand(1);a=band.ReadAsArray(c0,r0,c1-c0,r1-r0).astype('float64');valid=np.isfinite(a)&(a>=0)&(a!=band.GetNoDataValue());a[~valid]=np.nan
    localgt=(gt[0]+c0*gt[1],gt[1],0,gt[3]+r0*gt[5],0,gt[5]);proj=ds.GetProjection()
    if gtout is None:gtout=localgt
    assert gtout==localgt
    out=CROP/f'CHIRPS_v2_June_{rec["year"]}_native.tif'
    result=gdal.Translate(str(out),ds,srcWin=[c0,r0,c1-c0,r1-r0],creationOptions=['COMPRESS=DEFLATE']);result.SetMetadataItem('SOURCE_URL',rec['url']);result.GetRasterBand(1).SetUnitType('mm');result=None
    arrays.append(a);annual.append({'year':rec['year'],'window_min_mm':float(np.nanmin(a)),'window_max_mm':float(np.nanmax(a)),'window_mean_mm':float(np.nanmean(a)),'missing_window_cells':int((~valid).sum())})
stack=np.stack(arrays);count=np.isfinite(stack).sum(axis=0);complete=count==30;mean=np.full(count.shape,-9999.,dtype=np.float64);mean[complete]=np.sum(stack[:,complete],axis=0)/30;assert stack.shape[0]==30 and complete.any()
assert np.allclose(mean[complete],np.sum(stack[:,complete]/30,axis=0),rtol=0,atol=1e-10)
out=R/'CHIRPS_v2_mean_June_1991_2020_native.tif';result=gdal.GetDriverByName('GTiff').Create(str(out),mean.shape[1],mean.shape[0],1,gdal.GDT_Float64,options=['COMPRESS=DEFLATE']);result.SetGeoTransform(gtout);result.SetProjection(proj);result.GetRasterBand(1).WriteArray(mean);result.GetRasterBand(1).SetNoDataValue(-9999);result.GetRasterBand(1).SetUnitType('mm');result.SetMetadata({'PRODUCT':'CHIRPS v2.0 global monthly final','PERIOD':'June 1991-2020 inclusive','OPERATOR':'arithmetic mean of 30 June monthly totals; equal year weights','UNITS':'mm per June; climatological mean monthly total','NATIVE_GRID':'0.05 degree; no interpolation','SOURCE_BASE_URL':base});result=None
assert np.array_equal(gdal.Open(str(out)).ReadAsArray(),mean)
with (R/'annual_June_window_statistics.csv').open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(annual[0]));w.writeheader();w.writerows(annual)
manifest={'product':'CHIRPS v2.0 final global monthly','period_start':1991,'period_end':2020,'month':6,'years':30,'units':'mean June total precipitation, mm','operator':'sum of the 30 June monthly totals / 30; not a 30-year cumulative total, not a daily mean','native_spacing_degrees':.05,'crop_bounds_wgs84':[xmin,ymin,xmax,ymax],'output_geotransform':gtout,'output_shape':list(mean.shape),'output_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'window_value_range_mm':[float(mean[complete].min()),float(mean[complete].max())],'window_complete_cells':int(complete.sum()),'window_no_data_cells':int((count==0).sum()),'window_partial_record_cells':int(((count>0)&(count<30)).sum()),'missing_rule':'Mean only where all 30 June totals exist; ocean/missing cells remain NoData, never zero or interpolated.','records':records,'official_description_url':'https://www.chc.ucsb.edu/data/chirps','units_reference_url':'https://wiki.chc.ucsb.edu/CHIRPS_FAQ','retrieved_date':'2026-12-10','rights':'public domain per CHC CHIRPS v2 official page; retain attribution and source citation','legacy_local_climatology_recovered':False,'replacement_type':'fresh reconstruction from official monthly rasters, not recreation of undocumented old reclassification','source_originals_modified':False}
(R/'rainfall_climatology_provenance.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in manifest.items() if k!='records'},ensure_ascii=False,indent=2),flush=True)
