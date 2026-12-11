from nhess_runtime import workspace_dir, local_path
"""Describe derivative disagreement and fixed-bin transitions; no predictive accuracy claims."""
from pathlib import Path
import json,csv,hashlib
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.stats import spearmanr
from osgeo import gdal
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=workspace_dir('NHESS_terrain_derivatives_comparison_20261210');B=R.parent;O=R/'calculated';gdal.UseExceptions();m=json.loads((R/'processing_manifest_PRIVATE.json').read_text(encoding='utf-8'));assert m['status']=='complete';support=np.load(O/'comparison_support.npz');common=support['common'];fraction=support['domain_fraction'];distance=distance_transform_edt(common)*30;cfg=json.loads((B/'NHESS_flood_reference/flood_reference_scoring.json').read_text(encoding='utf-8'));breaks={'slope':cfg['slope']['breaks'],'TWI':cfg['twi']['breaks']};arrays={};valid={}
for chain in m['chains']:
 name=chain['product'];arrays[name]={};v=common.copy()
 for k in ['slope','TWI']:
  ds=gdal.Open(chain['paths'][k]);a=ds.ReadAsArray();nd=ds.GetRasterBand(1).GetNoDataValue();v&=np.isfinite(a)&(a!=nd);arrays[name][k]=a
  assert np.allclose(ds.GetGeoTransform(),m['grid']['geotransform'],rtol=0,atol=1e-8)
 valid[name]=v
allvalid=(fraction>=.95)
for v in valid.values():allvalid&=v
interior=allvalid&(distance>=500);assert allvalid.sum()>3_000_000 and interior.sum()>2_000_000
indices=np.flatnonzero(allvalid);displayix=indices[np.linspace(0,len(indices)-1,min(200000,len(indices))).astype(int)]
def metric(a,b,mask,threshold):
 x=a[mask].astype('float64');y=b[mask].astype('float64');d=y-x;med=float(np.median(d));ca=np.searchsorted(threshold,x,side='right');cb=np.searchsorted(threshold,y,side='right');trans=np.bincount(ca*5+cb,minlength=25).reshape(5,5);uppera=ca>=3;upperb=cb>=3;return {'n':int(len(x)),'difference_sign':'Copernicus minus ASF','mean_difference':float(d.mean()),'median_difference':med,'mae':float(np.abs(d).mean()),'rms_difference':float(np.sqrt(np.mean(d*d))),'nmad':float(1.4826*np.median(np.abs(d-med))),'p05':float(np.percentile(d,5)),'p95':float(np.percentile(d,95)),'pearson_full':float(np.corrcoef(x,y)[0,1]),'different_fixed_bin_pct':float(100*np.mean(ca!=cb)),'transition_rows_ASF_columns_Copernicus':trans.tolist(),'upper_two_bin_intersection_over_union':float(np.sum(uppera&upperb)/np.sum(uppera|upperb)) if np.any(uppera|upperb) else None,'ASF_median':float(np.median(x)),'Copernicus_median':float(np.median(y))}
report={'date':'2026-12-10','comparison':'Derivative source sensitivity at matched 30 m support; not terrain or prediction accuracy','common_valid_land_cells':int(allvalid.sum()),'interior_500m_cells':int(interior.sum()),'area_km2':float(allvalid.sum()*900/1e6),'interior_rule':'Centres at least 500 m from processing-footprint NoData, not proof of complete upstream catchments','fixed_bins':breaks,'fixed_bin_warning':'Original physical-value boundaries held fixed for a diagnostic only; not recalibrated classes or AHP output changes','rank_sample_n':len(displayix),'rank_sample_method':'Evenly spaced indices in row-major common-valid-land order; same sample for all chains; descriptive, spatial dependence retained','primary_EGM2008':{},'alternative_ellipsoidal':{},'within_product_slope_TWI':{},'vertical_representation_sensitivity':{},'source_manifest':str(R/'processing_manifest_PRIVATE.json'),'reference_AHP_changed':False,'limits':['Common clipped footprint omits some upstream contributions; interior buffer does not restore them.','Coarse grid and resampling alter slopes and routing, so these are not the adopted 12.5 m AHP derivatives.','Surface objects, DEM acquisition epochs, elevation quantization and possible Copernicus SRTM infill affect comparisons.','TWI is D8 routing and flat-cell convention dependent; lower residuals or higher correlation are not independent validation.']}
for datum,label in [('EGM2008','primary_EGM2008'),('ellipsoid','alternative_ellipsoidal')]:
 for k in ['slope','TWI']:
  a=arrays['asf_'+datum][k];b=arrays['copernicus_'+datum][k];result=metric(a,b,allvalid,breaks[k]);result['interior_500m']=metric(a,b,interior,breaks[k]);result['spearman_display_sample']=float(spearmanr(a.ravel()[displayix],b.ravel()[displayix]).statistic);report[label][k]=result
for name,data in arrays.items():
 x=data['slope'][allvalid].astype(float);y=data['TWI'][allvalid].astype(float);report['within_product_slope_TWI'][name]={'pearson_full':float(np.corrcoef(x,y)[0,1]),'spearman_display_sample':float(spearmanr(data['slope'].ravel()[displayix],data['TWI'].ravel()[displayix]).statistic),'zero_slope_pct':float(100*np.mean(x==0))}
for product in ['asf','copernicus']:
 for k in ['slope','TWI']:
  a=arrays[product+'_EGM2008'][k][allvalid].astype(float);b=arrays[product+'_ellipsoid'][k][allvalid].astype(float);d=b-a;report['vertical_representation_sensitivity'][product+'_'+k]={'difference_sign':'ellipsoidal minus EGM2008','mean_difference':float(d.mean()),'mae':float(np.mean(np.abs(d))),'rms_difference':float(np.sqrt(np.mean(d*d))),'different_fixed_bin_pct':float(100*np.mean(np.searchsorted(breaks[k],a,side='right')!=np.searchsorted(breaks[k],b,side='right')))}
(R/'derivative_comparison_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
rows=[]
for datum in ['primary_EGM2008','alternative_ellipsoidal']:
 for k in ['slope','TWI']:
  for subset in ['all_land','interior_500m']:
   x=report[datum][k] if subset=='all_land' else report[datum][k][subset];rows.append({'datum':datum,'criterion':k,'subset':subset,**{j:x[j] for j in ['n','mean_difference','mae','rms_difference','nmad','pearson_full','different_fixed_bin_pct']}})
with (R/'derivative_statistics.csv').open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
plt.rcParams.update({'font.size':12,'pdf.fonttype':42,'ps.fonttype':42});gt=m['grid']['geotransform'];ext=[m['grid']['bounds'][0]/1000,m['grid']['bounds'][2]/1000,m['grid']['bounds'][1]/1000,m['grid']['bounds'][3]/1000]
for k,title,units,maximum,dmax in [('slope','Slope','degrees',20,10),('TWI','Topographic wetness index','dimensionless',20,8)]:
 a=arrays['asf_EGM2008'][k];b=arrays['copernicus_EGM2008'][k];d=b-a;fig,axs=plt.subplots(2,2,figsize=(10,8.5),layout='constrained')
 for ax,z,name in [(axs[0,0],a,'(a) ASF-derived'),(axs[0,1],b,'(b) Copernicus-derived')]:
  im=ax.imshow(np.where(allvalid,z,np.nan),origin='upper',extent=ext,cmap='cividis',vmin=0,vmax=maximum,interpolation='nearest');ax.set(title=name,xlabel='Easting (km)',ylabel='Northing (km)');fig.colorbar(im,ax=ax,label=units,extend='max',shrink=.8)
 im=axs[1,0].imshow(np.where(allvalid,d,np.nan),extent=ext,origin='upper',cmap='PuOr_r',vmin=-dmax,vmax=dmax,interpolation='nearest');axs[1,0].set(title='(c) Copernicus minus ASF',xlabel='Easting (km)',ylabel='Northing (km)');fig.colorbar(im,ax=axs[1,0],label='Difference ('+units+')',extend='both',shrink=.8)
 x=a.ravel()[displayix];y=b.ravel()[displayix];hb=axs[1,1].hexbin(x,y,gridsize=90,mincnt=1,bins='log',cmap='cividis');lim=[float(min(x.min(),y.min())),float(max(x.max(),y.max()))];axs[1,1].plot(lim,lim,'k--',lw=1);axs[1,1].set(title='(d) Matched-cell comparison',xlabel='ASF-derived ('+units+')',ylabel='Copernicus-derived ('+units+')');fig.colorbar(hb,ax=axs[1,1],label='Sample count (log scale)')
 fig.suptitle(title+' — common 30 m grid and EGM2008 heights',fontsize=14);fig.text(.5,-.025,'Source sensitivity, not accuracy. produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and\n© Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.',ha='center',fontsize=8)
 for suffix in ['png','pdf']:fig.savefig(R/(k+'_source_comparison.'+suffix),dpi=250,bbox_inches='tight')
 plt.close(fig)
 ds=gdal.GetDriverByName('GTiff').Create(str(O/(k+'_difference_primary.tif')),d.shape[1],d.shape[0],1,gdal.GDT_Float32,options=['COMPRESS=LZW']);ds.SetGeoTransform(gt);ds.SetProjection(gdal.Open(str(O/'asf_EGM2008.tif')).GetProjection());ds.GetRasterBand(1).SetNoDataValue(-9999);ds.GetRasterBand(1).WriteArray(np.where(allvalid,d,-9999));ds=None
np.save(O/'evaluation_mask.npy',allvalid);print(json.dumps({k:report[k] for k in ['common_valid_land_cells','primary_EGM2008','alternative_ellipsoidal','vertical_representation_sensitivity']},indent=2),flush=True)
