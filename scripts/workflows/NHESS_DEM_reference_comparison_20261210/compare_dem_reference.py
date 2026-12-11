from nhess_runtime import workspace_dir, local_path
"""Documented inter-product comparison. No source or AHP raster is modified."""
from pathlib import Path
import json,hashlib,math,csv
import numpy as np
from osgeo import gdal,osr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=workspace_dir('NHESS_DEM_reference_comparison_20261210');B=R.parent;D=R/'official_downloads';O=R/'calculated';O.mkdir(exist_ok=True);gdal.UseExceptions()
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**23),b''):h.update(b)
 return h.hexdigest()
inv=json.loads((B/'NHESS_DEM_provenance_20261210/dem_raster_inventory_PRIVATE.json').read_text(encoding='utf-8'));ap=Path(next(x['path_PRIVATE'] for x in inv if x.get('sha256')=='022696b56f92fed39c7ce0e33d07ecbb86e22c8949336f40dc92c750e4c4e0a6'));dp=B/'NHESS_domain_check/primary_domain/primary_terrestrial_domain.tif'
assert digest(ap)=='022696b56f92fed39c7ce0e33d07ecbb86e22c8949336f40dc92c750e4c4e0a6'
manifest=json.loads((R/'download_manifest.json').read_text(encoding='utf-8'));assert all(x['status']=='available' for x in manifest if x['file'].endswith('.tif'))
for m in manifest:
 if m['status']=='available':assert digest(D/m['file'])==m['sha256']
a=gdal.Open(str(ap));gt=a.GetGeoTransform();src=osr.SpatialReference();src.ImportFromWkt(a.GetProjection());src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);geo=osr.SpatialReference();geo.ImportFromEPSG(4326);geo.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);tr=osr.CoordinateTransformation(src,geo)
# Densify edges before transforming extent; never infer coordinates from a filename.
xy=[]
for q in np.linspace(0,1,101):
 for col,row in [(q*a.RasterXSize,0),(q*a.RasterXSize,a.RasterYSize),(0,q*a.RasterYSize),(a.RasterXSize,q*a.RasterYSize)]:xy.append(tr.TransformPoint(gt[0]+col*gt[1],gt[3]+row*gt[5])[:2])
xy=np.array(xy);tiles=sorted(D.glob('Copernicus*.tif'));v=gdal.BuildVRT(str(O/'copernicus_native_mosaic.vrt'),[str(p) for p in tiles]);vg=v.GetGeoTransform();res=vg[1]
c0=math.floor((xy[:,0].min()-vg[0])/res)-1;c1=math.ceil((xy[:,0].max()-vg[0])/res)+1;r0=math.floor((vg[3]-xy[:,1].max())/res)-1;r1=math.ceil((vg[3]-xy[:,1].min())/res)+1
ref=gdal.Translate(str(O/'copernicus_native_crop.tif'),v,srcWin=[c0,r0,c1-c0,r1-r0],creationOptions=['COMPRESS=LZW']);ng=ref.GetGeoTransform();w=ref.RasterXSize;h=ref.RasterYSize;bounds=[ng[0],ng[3]+h*ng[5],ng[0]+w*ng[1],ng[3]]
print('Comparison grid:',w,h,ng,flush=True)
def warp(p,alg,out):
 return gdal.Warp(str(O/out),str(p),dstSRS='EPSG:4326',outputBounds=bounds,width=w,height=h,resampleAlg=alg,outputType=gdal.GDT_Float32,dstNodata=-9999,creationOptions=['COMPRESS=LZW'],warpOptions=['UNIFIED_SRC_NODATA=YES'],errorThreshold=0,overviewLevel='NONE')
# Grid matching is horizontal only. Vertical transformations are explicit below, avoiding implicit GDAL compound-CRS shifts.
asf=warp(ap,'average','asf_mean_on_reference_grid.tif');z=asf.ReadAsArray().astype(float);cop=ref.ReadAsArray().astype(float)
domain=gdal.Open(str(dp));assert domain.RasterXSize==a.RasterXSize and domain.RasterYSize==a.RasterYSize
# Domain has a slightly different (square Fill) grid; keep its own transform.
def byte_grid(out,ds,func):
 p=O/out;x=gdal.GetDriverByName('GTiff').Create(str(p),ds.RasterXSize,ds.RasterYSize,1,gdal.GDT_Byte,options=['COMPRESS=LZW']);x.SetGeoTransform(ds.GetGeoTransform());x.SetProjection(ds.GetProjection())
 for row in range(0,ds.RasterYSize,256):
  ht=min(256,ds.RasterYSize-row);arr=ds.ReadAsArray(0,row,ds.RasterXSize,ht);x.GetRasterBand(1).WriteArray(func(arr).astype('uint8'),0,row)
 x=None;return p
mask=byte_grid('domain_binary.tif',domain,lambda x:x==1);valid=byte_grid('asf_valid_binary.tif',a,lambda x:x!=a.GetRasterBand(1).GetNoDataValue())
fraction=warp(mask,'average','domain_fraction_on_reference_grid.tif').ReadAsArray();coverage=warp(valid,'average','asf_coverage_on_reference_grid.tif').ReadAsArray()
# Bilinear interpolation of geoid undulation only (coarse smooth model), not of Copernicus elevations.
n08=warp(D/'us_nga_egm08_25.tif','bilinear','egm2008_undulation_on_reference_grid.tif').ReadAsArray().astype(float);n96=warp(D/'us_nga_egm96_15.tif','bilinear','egm96_undulation_on_reference_grid.tif').ReadAsArray().astype(float)
base=np.isfinite(z)&(z!=-9999)&np.isfinite(cop)&(cop>-1000)&(n08!=-9999)&(coverage>=0.999999)
selected=base&(fraction>=0.95);strict=base&(fraction>=0.999999);assert selected.sum()>1_000_000
raw=z-cop;harm=z-(cop+n08);orth96=z-(cop+n08-n96)
def stats(values):
 values=np.asarray(values,dtype=float);med=float(np.median(values));return {'n':int(len(values)),'mean_difference_m':float(values.mean()),'median_difference_m':med,'mae_m':float(np.abs(values).mean()),'rmse_m':float(np.sqrt(np.mean(values**2))),'sd_m':float(values.std()),'nmad_m':float(1.4826*np.median(np.abs(values-med))),'p05_m':float(np.percentile(values,5)),'p95_m':float(np.percentile(values,95)),'min_m':float(values.min()),'max_m':float(values.max())}
report={'date':'2026-12-10','comparison_type':'Inter-product agreement, not absolute elevation accuracy','reference':'Copernicus DEM GLO-30 Public, AWS 2021 release, two COG tiles N05W005 and N05W004','reference_vertical':'EGM2008 height (EPSG:3855)','asf_vertical_assumption':'WGS84 ellipsoidal height per ASF RTC guide; numerical consistency tested, not a local geodetic certification','formula':'delta = ASF - (Copernicus_EGM2008 + N_EGM2008); h=H+N','horizontal_grid':'Unchanged native Copernicus 1 arc-second posts; GDAL geotransform contains half-cell extent; ASF valid cells average-resampled to this grid','geotransform':ng,'size':[w,h],'selection':'At least 95% common terrestrial-domain occupancy and full ASF valid-data coverage; no residual trimming, fitted offset or horizontal co-registration','source_hashes':{'asf':digest(ap),'domain':digest(dp)},'statistics':{'unharmonized':stats(raw[selected]),'ellipsoidal_hypothesis':stats(harm[selected]),'EGM96_orthometric_alternative':stats(orth96[selected]),'ellipsoidal_strict_domain':stats(harm[strict])},'N2008_range_m':[float(n08[selected].min()),float(n08[selected].max())],'N96_range_m':[float(n96[selected].min()),float(n96[selected].max())],'N2008_minus_N96_range_m':[float((n08-n96)[selected].min()),float((n08-n96)[selected].max())],'source_asf_path_PRIVATE':str(ap),'excluded_partial_domain_or_missing_cells':int((~selected).sum()),'no_ground_control':True,'copernicus_filling_mask_available':False,'originals_modified':False,'AHP_references_modified':False,'gdal_version':gdal.VersionInfo(),'limits':['Neither raster is ground truth; Copernicus is a DSM, not bare-earth DTM.','Different acquisition epochs, canopy/buildings, source processing and spatial support affect residuals.','Copernicus can include SRTM infill; no source/filling mask in acquired COGs, so full source independence is not established.','No independent-cell inference, accuracy confidence interval, absolute LE90 or fitted datum correction.']}
# Geographic cell area varies: descriptive point statistics, not area-weighted independent observations.
report['statistical_support']='One value per selected Copernicus grid post; spatially dependent, unweighted descriptive statistics.'
for name,arr in [('difference_unharmonized.tif',raw),('difference_ellipsoidal.tif',harm)]:
 ds=gdal.GetDriverByName('GTiff').Create(str(O/name),w,h,1,gdal.GDT_Float32,options=['COMPRESS=LZW']);ds.SetGeoTransform(ng);ds.SetProjection(ref.GetProjection());ds.GetRasterBand(1).SetNoDataValue(-9999);ds.GetRasterBand(1).WriteArray(np.where(selected,arr,-9999).astype('float32'));ds=None
np.savez_compressed(O/'comparison_arrays.npz',asf=z.astype('float32'),copernicus=cop.astype('float32'),geoid2008=n08.astype('float32'),selected=selected,strict=strict,geotransform=np.array(ng))
(R/'comparison_report_PRIVATE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
with (R/'comparison_statistics.csv').open('w',newline='',encoding='utf-8') as f:
 rows=[dict(case=k,**val) for k,val in report['statistics'].items()];writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
plt.rcParams.update({'font.size':11,'pdf.fonttype':42,'ps.fonttype':42})
fig,axs=plt.subplots(2,2,figsize=(11,9),layout='constrained');extent=[bounds[0],bounds[2],bounds[1],bounds[3]]
for ax,delta,title in [(axs[0,0],raw,'(a) Before vertical harmonization'),(axs[0,1],harm,'(b) Common ellipsoidal-height assumption')]:
 im=ax.imshow(np.where(selected,delta,np.nan),extent=extent,origin='upper',cmap='PuOr_r',vmin=-40,vmax=40,interpolation='nearest',aspect=1/np.cos(np.deg2rad(5.4)));ax.set(title=title,xlabel='Longitude (degrees)',ylabel='Latitude (degrees)');fig.colorbar(im,ax=ax,label='ASF minus reference (m)',extend='both',shrink=.8)
axs[1,0].hist(raw[selected],bins=np.arange(-100,101,1),density=False,histtype='step',lw=1.5,color='#0072B2',label='Before harmonization');axs[1,0].hist(harm[selected],bins=np.arange(-100,101,1),histtype='step',lw=1.5,color='#D55E00',linestyle='--',label='Ellipsoidal assumption');axs[1,0].axvline(0,color='grey',lw=.8);axs[1,0].set(title='(c) Differences (no fitted offset)',xlabel='ASF minus reference (m)',ylabel='Grid-post count');axs[1,0].legend(fontsize=9);report['histogram_outside_display_range']={'raw':int(np.sum(np.abs(raw[selected])>100)),'harmonized':int(np.sum(np.abs(harm[selected])>100))}
ix=np.flatnonzero(selected);ix=ix[np.linspace(0,len(ix)-1,min(200000,len(ix))).astype(int)];x=(cop+n08).ravel()[ix];y=z.ravel()[ix];hb=axs[1,1].hexbin(x,y,gridsize=90,mincnt=1,bins='log',cmap='cividis');lims=[min(x.min(),y.min()),max(x.max(),y.max())];axs[1,1].plot(lims,lims,'k--',lw=1);axs[1,1].set(title='(d) Elevations (deterministic display sample)',xlabel='Copernicus + EGM2008 undulation (m)',ylabel='ASF ancillary elevation (m)');fig.colorbar(hb,ax=axs[1,1],label='Sample count (log scale)')
fig.suptitle('Terrain comparison — agreement between products, not ground-truth accuracy',fontsize=13)
fig.text(.5,-.025,'produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018\nprovided under COPERNICUS by the European Union and ESA; all rights reserved. Geoid grids: NGA / PROJ, public domain.',ha='center',fontsize=8)
for ext in ['pdf','png']:fig.savefig(R/f'dem_reference_comparison.{ext}',dpi=300,bbox_inches='tight')
plt.close(fig);(R/'comparison_report_PRIVATE.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report['statistics'],indent=2),flush=True)
