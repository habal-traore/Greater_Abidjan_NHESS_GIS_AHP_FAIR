"""Render exact reference criterion bins, with explicit domain and score direction.
CLI: python render_revision_criteria.py input_paths.json output_directory
Paths are supplied externally; no source coordinates are exported.
"""
import sys,json,hashlib
from pathlib import Path
def run(config,output):
 import arcpy,numpy as np,matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.colors import ListedColormap,BoundaryNorm
 from matplotlib.ticker import FuncFormatter
 from matplotlib.patches import Patch
 from matplotlib.lines import Line2D
 cfg=json.loads(Path(config).read_text(encoding='utf-8'));out=Path(output);out.mkdir(parents=True,exist_ok=True)
 ref=arcpy.Raster(cfg['domain']);D=arcpy.RasterToNumPyArray(ref,nodata_to_value=255);mask=D==1;inside=D!=255
 state=arcpy.RasterToNumPyArray(arcpy.Raster(cfg['states']),nodata_to_value=255)
 extent=[ref.extent.XMin,ref.extent.XMax,ref.extent.YMin,ref.extent.YMax]
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
 colors=[plt.get_cmap('cividis_r')(x) for x in [.05,.275,.5,.725,.95]];cmap=ListedColormap(colors)
 flood=json.loads(Path(cfg['flood_config']).read_text(encoding='utf-8'));land=json.loads(Path(cfg['landslide_config']).read_text(encoding='utf-8'))
 def read(key):
  r=arcpy.Raster(cfg[key]);assert (r.width,r.height,r.spatialReference.factoryCode)==(ref.width,ref.height,32630)
  assert np.allclose([r.extent.XMin,r.extent.YMin,r.meanCellWidth,r.meanCellHeight],[ref.extent.XMin,ref.extent.YMin,ref.meanCellWidth,ref.meanCellHeight],atol=1e-7,rtol=0)
  return arcpy.RasterToNumPyArray(r)
 def base(ax):
  bg=np.zeros(D.shape,dtype='uint8');bg[inside]=1;bg[inside&np.isin(state,[2,3,4])]=2
  ax.imshow(bg[::5,::5],extent=extent,origin='upper',cmap=ListedColormap(['white','#eeeeee','#d7ecf6']),vmin=0,vmax=2,interpolation='nearest')
  ax.contour(inside[::5,::5].astype(float),levels=[.5],colors='black',linewidths=.5,extent=extent,origin='upper')
  for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'))
  ax.set_xlabel('Easting (km)');ax.set_ylabel('Northing (km)');ax.tick_params(labelsize=9)
  ax.annotate('N',xy=(.95,.94),xytext=(.95,.71),xycoords='axes fraction',ha='center',arrowprops=dict(arrowstyle='->'),fontsize=10)
  ax.plot([extent[0]+4000,extent[0]+24000],[extent[2]+3000]*2,color='black',lw=2)
  ax.text(extent[0]+14000,extent[2]+4500,'20 km',ha='center',fontsize=9,bbox=dict(facecolor='white',edgecolor='none'))
 def save(fig,name):
  fig.savefig(out/(name+'.png'),dpi=300);fig.savefig(out/(name+'.pdf'));plt.close(fig)
 def pair(keys,titles,config_keys,name):
  fig=plt.figure(figsize=(180/25.4,220/25.4));axes=[fig.add_axes([.1,.60,.87,.32]),fig.add_axes([.1,.20,.87,.32])];stats=[]
  for ax,key,title,ck in zip(axes,keys,titles,config_keys):
   a=read(key);assert np.isfinite(a[mask]).all();br=flood[ck]['breaks'];bins=np.digitize(a,br,right=False);base(ax)
   ax.imshow(np.ma.masked_where(~mask[::5,::5],bins[::5,::5]),extent=extent,origin='upper',cmap=cmap,norm=BoundaryNorm(np.arange(6)-.5,5),interpolation='nearest')
   ax.set_title(title,fontsize=10)
   lo=float(a[mask].min());hi=float(a[mask].max());stats.append(dict(criterion=key,min=lo,max=hi,internal_boundaries=br,cells=int(mask.sum())))
  handles=[Patch(facecolor=c,edgecolor='black',linewidth=.3,label=str(i+1)) for i,c in enumerate(colors)]
  fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.085),ncol=5,title='Physical-value bins: low to high (not scores)',fontsize=9,title_fontsize=9)
  for y,item in zip([.065,.044],stats):fig.text(.5,y,item['criterion']+' boundaries: '+', '.join(f'{v:.6f}'.rstrip('0').rstrip('.') if item['criterion']=='twi' else f'{v:g}' for v in item['internal_boundaries']),ha='center',fontsize=9)
  fig.text(.5,.008,'Boundaries enter the higher bin. White: outside SDUGA; blue: water; grey: other exclusions.\nEPSG:32630; calculation ≈12.5 m, display ≈62.5 m. Terrain, HydroRIVERS/OSM, JRC 2020, SDUGA.',ha='center',fontsize=8)
  save(fig,name);return stats
 stats=pair(['slope','twi'],['(a) Slope (degrees)','(b) TWI (dimensionless)'],['slope','twi'],'terrain_criteria_reference')
 stats+=pair(['river','road'],['(a) Distance to mapped river lines (m)','(b) Distance to selected roads (m)'],['river','road'],'distance_criteria_reference')
 lc=read('landcover');assert set(np.unique(lc[mask]).tolist())<=set(map(int,flood['landcover']['scores']))
 fig=plt.figure(figsize=(180/25.4,205/25.4));axes=[fig.add_axes([.1,.60,.87,.32]),fig.add_axes([.1,.20,.87,.32])]
 for ax,spec,title in zip(axes,[flood,land],['(a) Land-cover scores for flood susceptibility','(b) Land-cover scores for landslide susceptibility']):
  scores=np.zeros(lc.shape,dtype='uint8')
  for code,value in spec['landcover']['scores'].items():scores[lc==int(code)]=value
  assert np.all(np.isin(scores[mask],[1,2,3,4,5]));base(ax)
  im=ax.imshow(np.ma.masked_where(~mask[::5,::5],scores[::5,::5]),extent=extent,origin='upper',cmap=cmap,norm=BoundaryNorm(np.arange(.5,6),5),interpolation='nearest');ax.set_title(title,fontsize=11)
 handles=[Patch(facecolor=c,edgecolor='black',linewidth=.3,label=str(i+1)) for i,c in enumerate(colors)]
 fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.075),ncol=5,title='Ordinal land-cover score (not a probability)',fontsize=9,title_fontsize=9)
 fig.text(.5,.015,'Exact level-2 mappings: land-cover score table and reference configurations.\nWhite: outside SDUGA; pale blue: mapped water exclusions; grey: other exclusions.\nEPSG:32630; calculation ≈12.5 m, display ≈62.5 m.\nSentinel-2A, 5 January 2020, corine_landcover model; JRC 2020; SDUGA.',ha='center',fontsize=8)
 save(fig,'landcover_scores_reference')
 (out/'criterion_render_provenance.json').write_text(json.dumps({'criteria':stats,'checks':['Exact common grid verified','Finite values throughout adopted domain','Bin thresholds read from adopted flood configuration','Land-cover codes and score ranges verified against both adopted configurations'],'display':'Every fifth row/column for display only; calculations unchanged','configuration_sha256':hashlib.sha256(Path(cfg['flood_config']).read_bytes()).hexdigest()},indent=2))
 print('Terrain and distance figures rendered.',flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2])

