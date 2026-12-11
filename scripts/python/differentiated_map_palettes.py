"""Re-render fixed NHESS map data with quantity-specific accessible palettes.

No scores, thresholds, coordinates or raster values are modified. Inputs and
outputs are external manifests. GDAL/OGR, NumPy, Matplotlib, Pillow required.
"""
from pathlib import Path
import argparse,json,hashlib,csv,unicodedata
import numpy as np
from osgeo import gdal,ogr,osr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap,BoundaryNorm,to_hex
from matplotlib.patches import Patch,PathPatch,Polygon
from matplotlib.path import Path as MplPath
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import matplotlib.patheffects as pe
from PIL import Image,ImageOps,ImageDraw
gdal.UseExceptions();ogr.UseExceptions()
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42})
POSITIONS=[.12,.315,.51,.705,.90]
PALETTES={'rainfall':'Blues','slope':'YlOrBr','twi':'Purples','distance':'BuGn','landcover_score':'OrRd','susceptibility':'cividis_r'}
SUSCEPTIBILITY_POSITIONS=[.05,.275,.5,.725,.95]
# Machado, Oliveira & Fernandes (2009), doi:10.1109/TVCG.2009.113,
# severity=100, published supplementary matrices; applied in linear sRGB.
CVD={
 'protanopia':[[.152286,1.052583,-.204868],[.114503,.786281,.099216],[-.003882,-.048116,1.051998]],
 'deuteranopia':[[.367322,.860646,-.227968],[.280085,.672501,.047413],[-.011820,.042940,.968881]],
 'tritanopia':[[1.255528,-.076749,-.178779],[-.078411,.930809,.147602],[.004733,.691367,.303900]]}
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def linear(rgb):return np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
def srgb(rgb):
 rgb=np.clip(rgb,0,1)
 return np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
def simulate(rgb,mode):
 x=linear(np.asarray(rgb,dtype=float))
 if mode=='grayscale':return np.repeat((x@np.array([.2126,.7152,.0722]))[...,None],3,axis=-1)**(1/2.2)
 return srgb(x@np.asarray(CVD[mode]).T)
def colors(key):
 pos=SUSCEPTIBILITY_POSITIONS if key=='susceptibility' else POSITIONS
 return [plt.get_cmap(PALETTES[key])(p) for p in pos]
def save(fig,out,name):
 fig.savefig(out/(name+'.pdf'));fig.savefig(out/(name+'.png'),dpi=300);plt.close(fig)
def srs(epsg):
 s=osr.SpatialReference();s.ImportFromEPSG(epsg);s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);return s
def vectors(path,target,field=None):
 d=ogr.Open(str(path));lyr=d.GetLayer();sr=lyr.GetSpatialRef().Clone();sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);tr=osr.CoordinateTransformation(sr,target);out=[]
 for f in lyr:
  g=f.GetGeometryRef().Clone();g.Transform(tr);out.append((f.GetField(field) if field else None,g))
 return out
def rings(g):
 if g.GetGeometryName()=='POLYGON':
  for i in range(g.GetGeometryCount()):yield np.asarray(g.GetGeometryRef(i).GetPoints())[:,:2]
 else:
  for i in range(g.GetGeometryCount()):yield from rings(g.GetGeometryRef(i))
def path(g):
 verts=[];codes=[]
 for pts in rings(g):
  if not np.array_equal(pts[0],pts[-1]):pts=np.vstack([pts,pts[0]])
  verts.extend(pts);codes.extend([MplPath.MOVETO]+[MplPath.LINETO]*(len(pts)-2)+[MplPath.CLOSEPOLY])
 return MplPath(verts,codes)
def patch(ax,g,face='none',edge='none',lw=.5,style='-',z=1):
 obj=PathPatch(path(g),facecolor=face,edgecolor=edge,linewidth=lw,linestyle=style,zorder=z);ax.add_patch(obj);return obj
def base(ax,D,state,extent):
 inside=D!=255;bg=np.zeros(D.shape,dtype='uint8');bg[inside]=1;bg[inside&np.isin(state,[2,3,4])]=2
 ax.imshow(bg[::5,::5],extent=extent,origin='upper',cmap=ListedColormap(['white','#eeeeee','#d7ecf6']),vmin=0,vmax=2,interpolation='nearest')
 ax.contour(inside[::5,::5].astype(float),levels=[.5],colors='black',linewidths=.5,extent=extent,origin='upper')
 for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'))
 ax.set_xlabel('Easting (km)');ax.set_ylabel('Northing (km)');ax.tick_params(labelsize=9)
 ax.annotate('N',xy=(.95,.94),xytext=(.95,.71),xycoords='axes fraction',ha='center',arrowprops=dict(arrowstyle='->'),fontsize=10)
 ax.plot([extent[0]+4000,extent[0]+24000],[extent[2]+3000]*2,color='black',lw=2)
 ax.text(extent[0]+14000,extent[2]+4500,'20 km',ha='center',fontsize=9,bbox=dict(facecolor='white',edgecolor='none'))
def criteria(cfg,out):
 ref=gdal.Open(cfg['domain']);D=ref.ReadAsArray();mask=D==1;gt=ref.GetGeoTransform();state=gdal.Open(cfg['states']).ReadAsArray();extent=[gt[0],gt[0]+ref.RasterXSize*gt[1],gt[3]+ref.RasterYSize*gt[5],gt[3]]
 flood=json.loads(Path(cfg['flood_config']).read_text(encoding='utf-8'));land=json.loads(Path(cfg['landslide_config']).read_text(encoding='utf-8'));stats=[]
 def read(k):
  ds=gdal.Open(cfg[k]);assert (ds.RasterYSize,ds.RasterXSize)==D.shape;assert np.allclose(ds.GetGeoTransform(),gt,rtol=0,atol=1e-7)
  a=ds.ReadAsArray();assert np.isfinite(a[mask]).all();return a
 def pair(keys,titles,palette_keys,name):
  fig=plt.figure(figsize=(180/25.4,220/25.4));axes=[fig.add_axes([.1,.66,.87,.28]),fig.add_axes([.1,.22,.87,.28])]
  for ax,key,title,pk,ly in zip(axes,keys,titles,palette_keys,[.55,.105]):
   a=read(key);br=flood[key]['breaks'];bins=np.digitize(a,br,right=False);base(ax,D,state,extent);cols=colors(pk)
   ax.imshow(np.ma.masked_where(~mask[::5,::5],bins[::5,::5]),extent=extent,origin='upper',cmap=ListedColormap(cols),norm=BoundaryNorm(np.arange(6)-.5,5),interpolation='nearest');ax.set_title(title,fontsize=10)
   handles=[Patch(facecolor=c,edgecolor='black',linewidth=.3,label=str(i+1)) for i,c in enumerate(cols)]
   fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,ly),ncol=5,title='Physical-value bins: low to high (not scores)',fontsize=8.5,title_fontsize=8.5)
   fig.text(.5,ly-.014,'Internal boundaries: '+', '.join(f'{v:.6f}'.rstrip('0').rstrip('.') if key=='twi' else f'{v:g}' for v in br),ha='center',fontsize=8.5)
   stats.append({'criterion':key,'min':float(a[mask].min()),'max':float(a[mask].max()),'internal_boundaries':br,'cells':int(mask.sum()),'palette':PALETTES[pk]})
  fig.text(.5,.015,'Boundaries enter the higher bin. White: outside SDUGA; blue: water; grey: other exclusions.\nEPSG:32630; calculation ≈12.5 m, display ≈62.5 m. Terrain, HydroRIVERS/OSM, JRC 2020, SDUGA.',ha='center',fontsize=8)
  save(fig,out,name)
 pair(['slope','twi'],['(a) Slope (degrees)','(b) TWI (dimensionless)'],['slope','twi'],'terrain_criteria_reference')
 pair(['river','road'],['(a) Distance to mapped river lines (m)','(b) Distance to selected roads (m)'],['distance','distance'],'distance_criteria_reference')
 lc=read('landcover');assert set(np.unique(lc[mask]).tolist())<=set(map(int,flood['landcover']['scores']))
 fig=plt.figure(figsize=(180/25.4,205/25.4));axes=[fig.add_axes([.1,.60,.87,.32]),fig.add_axes([.1,.20,.87,.32])];cols=colors('landcover_score')
 for ax,spec,title in zip(axes,[flood,land],['(a) Land-cover scores for flood susceptibility','(b) Land-cover scores for landslide susceptibility']):
  scores=np.zeros(lc.shape,dtype='uint8')
  for code,value in spec['landcover']['scores'].items():scores[lc==int(code)]=value
  assert np.isin(scores[mask],[1,2,3,4,5]).all();base(ax,D,state,extent)
  ax.imshow(np.ma.masked_where(~mask[::5,::5],scores[::5,::5]),extent=extent,origin='upper',cmap=ListedColormap(cols),norm=BoundaryNorm(np.arange(.5,6),5),interpolation='nearest');ax.set_title(title,fontsize=11)
 handles=[Patch(facecolor=c,edgecolor='black',linewidth=.3,label=str(i+1)) for i,c in enumerate(cols)];fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.075),ncol=5,title='Ordinal land-cover score (not a probability)',fontsize=9,title_fontsize=9)
 fig.text(.5,.015,'Exact level-2 mappings: land-cover score table and reference configurations.\nWhite: outside SDUGA; pale blue: mapped water exclusions; grey: other exclusions.\nEPSG:32630; calculation ≈12.5 m, display ≈62.5 m.\nSentinel-2A, 5 January 2020, corine_landcover model; JRC 2020; SDUGA.',ha='center',fontsize=8)
 save(fig,out,'landcover_scores_reference')
 return stats
def rainfall(cfg,out):
 target=srs(32630);study=vectors(cfg['study_boundary'],target)[0][1];country=vectors(cfg['official_country'],target)[0][1]
 fold=lambda x:''.join(c for c in unicodedata.normalize('NFKD',str(x).lower()) if c.isalnum())
 district=next(g for n,g in vectors(cfg['official_admin1'],target,'adm1_name') if 'abidjan' in fold(n));water=[];units=[]
 for n,g in vectors(cfg['water'],target,'NATURE'):
  if n in ['Lac, étang','Fleuve, rivière']:
   gg=g.Intersection(study)
   if not gg.IsEmpty():water.append(gg)
 for n,g in vectors(cfg['local_units'],target,'SHAPENAME'):
  gg=g.Intersection(study)
  if not gg.IsEmpty():units.append((n,gg))
 ds=gdal.Open(cfg['rainfall']);a=ds.ReadAsArray();gt=ds.GetGeoTransform();valid=np.isfinite(a)&(a!=ds.GetRasterBand(1).GetNoDataValue());lon=gt[0]+np.arange(a.shape[1]+1)*gt[1];lat=gt[3]+np.arange(a.shape[0]+1)*gt[5];xx,yy=np.meshgrid(lon,lat);tr=osr.CoordinateTransformation(srs(4326),target);coords=np.asarray(tr.TransformPoints(np.c_[xx.ravel(),yy.ravel()]));X=coords[:,0].reshape(xx.shape);Y=coords[:,1].reshape(yy.shape)
 mem=gdal.GetDriverByName('MEM').Create('',a.shape[1],a.shape[0],1,gdal.GDT_Byte);mem.SetGeoTransform(gt);mem.SetProjection(ds.GetProjection());sg=study.Clone();sg.Transform(osr.CoordinateTransformation(target,srs(4326)));v=ogr.GetDriverByName('Memory').CreateDataSource('');lyr=v.CreateLayer('extent',srs(4326),ogr.wkbUnknown);f=ogr.Feature(lyr.GetLayerDefn());f.SetGeometry(sg);lyr.CreateFeature(f);gdal.RasterizeLayer(mem,[1],lyr,burn_values=[1],options=['ALL_TOUCHED=TRUE']);intersects=mem.ReadAsArray()>0;values=a[valid&intersects];vmin=25*np.floor(values.min()/25);vmax=25*np.ceil(values.max()/25)
 fig=plt.figure(figsize=(7.2,6.2));ax=fig.add_axes([.095,.35,.865,.53]);ax.set_facecolor('#e6f4f6');patch(ax,country,face='#ededed');patch(ax,study,face='#dddddd',z=2)
 mesh=ax.pcolormesh(X,Y,np.ma.masked_where(~valid,a),cmap=PALETTES['rainfall'],vmin=vmin,vmax=vmax,shading='flat',rasterized=True,zorder=3);mesh.set_clip_path(PathPatch(path(study),transform=ax.transData))
 for rr,cc in zip(*np.where(~valid)):
  poly=Polygon([(X[rr,cc],Y[rr,cc]),(X[rr,cc+1],Y[rr,cc+1]),(X[rr+1,cc+1],Y[rr+1,cc+1]),(X[rr+1,cc],Y[rr+1,cc])],facecolor='#dddddd',edgecolor='#999999',hatch='///',linewidth=0,zorder=3.1);ax.add_patch(poly);poly.set_clip_path(PathPatch(path(study),transform=ax.transData))
 for g in water:patch(ax,g,face='#e6f4f6',edge='#7997a0',lw=.35,z=4)
 for n,g in units:patch(ax,g,edge='#777777',lw=.45,z=5)
 patch(ax,district,edge='#222222',lw=1,style=(0,(4,2)),z=6);patch(ax,study,edge='black',lw=1.2,z=7);xmin,xmax,ymin,ymax=study.GetEnvelope();ax.set_xlim(xmin-4500,xmax+3500);ax.set_ylim(ymin-4500,ymax+3500);ax.set_aspect('equal')
 for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'))
 ax.set_xlabel('Easting (km)');ax.set_ylabel('Northing (km)');ax.tick_params(labelsize=9)
 names={'azaguie':'Azaguié','anyama':'Anyama','dabou':'Dabou','bingerville':'Bingerville','grandbassam':'Grand-Bassam','bonoua':'Bonoua','alepe':'Alépé','plateau':'Abidjan'}
 for n,g in units:
  if fold(n) not in names:continue
  land=g.Intersection(country)
  for surface in water:
   if not land.IsEmpty() and land.Intersects(surface):land=land.Difference(surface)
  pt=(land if not land.IsEmpty() else g).PointOnSurface();dx,dy=(0,-2400) if fold(n)=='plateau' else (0,0)
  ax.text(pt.GetX()+dx,pt.GetY()+dy,names[fold(n)],ha='center',va='center',fontsize=8.5,color='#111111',path_effects=[pe.withStroke(linewidth=2.1,foreground='white')],zorder=9)
 ax.text(398000,582000,'Ébrié Lagoon',fontsize=9,fontstyle='italic',ha='center',color='#385c68',path_effects=[pe.withStroke(linewidth=1.7,foreground='#e6f4f6')],zorder=10)
 x0=xmin+2500;y0=ymin+1800;ax.plot([x0,x0+20000],[y0,y0],color='black',lw=2,zorder=11);ax.text(x0+10000,y0+1600,'20 km',ha='center',fontsize=9,bbox=dict(facecolor='white',edgecolor='none',pad=1.5),zorder=12);ax.annotate('N',xy=(.955,.94),xytext=(.955,.77),xycoords='axes fraction',ha='center',fontsize=10,arrowprops=dict(arrowstyle='->',lw=1.1),zorder=12)
 cax=fig.add_axes([.21,.23,.65,.032]);cb=fig.colorbar(mesh,cax=cax,orientation='horizontal');cb.set_ticks(np.arange(vmin,vmax+1,50));cb.set_label('Mean June total precipitation, 1991–2020 (mm)',fontsize=10);cb.ax.tick_params(labelsize=9)
 handles=[Line2D([0],[0],color='black',lw=1.2,label='Operational study extent (SDUGA layer)'),Line2D([0],[0],color='#222222',lw=1,ls='--',label='Autonomous District of Abidjan'),Line2D([0],[0],color='#777777',lw=.65,label='Local project boundaries'),Patch(facecolor='#e6f4f6',edgecolor='#7997a0',label='Water / lagoon'),Patch(facecolor='#dddddd',edgecolor='#999999',hatch='///',label='CHIRPS estimate unavailable')];fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.52,.055),ncol=2,frameon=False,fontsize=8.5,columnspacing=1.3,handlelength=2.5)
 fig.suptitle('June precipitation climatology — CHIRPS v2.0',y=.975,fontsize=12);fig.text(.53,.915,'Mean of 30 June monthly totals • native 0.05° grid • no spatial smoothing',ha='center',fontsize=9);fig.text(.52,.018,'CHIRPS: CHC/UCSB, public domain. Boundaries: CNTIG/OCHA COD-AB and project layers.\nWater: project source, © OpenStreetMap contributors (ODbL). Display: WGS 84 / UTM 30N.',ha='center',fontsize=7.1)
 save(fig,out,'rainfall_June_1991_2020_reference');return {'limits_mm':[float(vmin),float(vmax)],'range_mm':[float(values.min()),float(values.max())],'valid_native_cells_intersecting_extent':int((valid&intersects).sum()),'missing_native_cells_intersecting_extent':int((~valid&intersects).sum()),'native_cell_values_unchanged':True,'interpolation':'none; projected native cell corners','palette':PALETTES['rainfall']}
def susceptibility(cfg,out):
 ref=gdal.Open(cfg['domain']);D=ref.ReadAsArray();s=gdal.Open(cfg['states']).ReadAsArray();gt=ref.GetGeoTransform();extent=[gt[0],gt[0]+ref.RasterXSize*gt[1],gt[3]+ref.RasterYSize*gt[5],gt[3]];cols=colors('susceptibility');other=['white','#d7ecf6','#b6c8d0','#bb99bb'];counts={}
 for hazard in ['flood','landslide']:
  ds=gdal.Open(cfg[hazard+'_classes']);assert ds.GetGeoTransform()==gt;r=ds.ReadAsArray();assert np.array_equal(r!=255,D==1);counts[hazard]=np.bincount(r[D==1],minlength=6)[1:6].tolist();inside=D!=255;bg=np.zeros(r.shape,dtype=np.uint8);bg[inside]=3;bg[inside&(s==2)]=1;bg[inside&np.isin(s,[3,4])]=2
  fig,ax=plt.subplots(figsize=(180/25.4,150/25.4));ax.imshow(bg[::5,::5],extent=extent,origin='upper',cmap=ListedColormap(other),norm=BoundaryNorm(np.arange(5)-.5,4),interpolation='nearest');small=r[::5,::5];ax.imshow(np.ma.masked_where(small==255,small),extent=extent,origin='upper',cmap=ListedColormap(cols),norm=BoundaryNorm(np.arange(.5,6),5),interpolation='nearest');ax.contour(inside[::5,::5].astype(float),levels=[.5],colors='black',linewidths=.5,extent=extent,origin='upper')
  ax.set_title(f'Greater Abidjan: {hazard} susceptibility reference',fontsize=11,pad=11);ax.set_xlabel('Easting (km)');ax.set_ylabel('Northing (km)');ax.tick_params(labelsize=10)
  for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'))
  ax.annotate('N',xy=(.94,.92),xytext=(.94,.74),xycoords='axes fraction',ha='center',arrowprops=dict(arrowstyle='->'),fontsize=10);ax.plot([extent[0]+4000,extent[0]+24000],[extent[2]+3500]*2,color='black',lw=2);ax.text(extent[0]+14000,extent[2]+5100,'20 km',ha='center',fontsize=10,bbox=dict(facecolor='white',edgecolor='none'))
  labels=['[0, 0.2)','[0.2, 0.4)','[0.4, 0.6)','[0.6, 0.8)','[0.8, 1]'];handles=[Patch(facecolor=c,edgecolor='black',linewidth=.3,label=l) for c,l in zip(cols,labels)];handles.extend([Patch(facecolor=other[1],edgecolor='black',linewidth=.3,label='Permanent water'),Patch(facecolor=other[2],edgecolor='black',linewidth=.3,label='Other mapped water'),Patch(facecolor=other[3],edgecolor='black',linewidth=.3,label='Data unavailable'),Line2D([0],[0],color='black',lw=1,label='SDUGA boundary')]);fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.105),ncol=3,fontsize=10,frameon=True,title='Relative index intervals and unscored areas',title_fontsize=10);fig.text(.5,.015,'Reference assumptions; intervals are not calibrated probabilities. No loss estimate.\nWGS 84 / UTM 30N; calculation ≈12.5 m, display ≈62.5 m.\nTerrain and Sentinel-2 derivatives; water: JRC 2020; boundary: SDUGA.'+('\nFlood proximity inputs: HydroRIVERS; © OpenStreetMap contributors.' if hazard=='flood' else ''),ha='center',fontsize=8.5);fig.subplots_adjust(left=.1,right=.98,top=.89,bottom=.35)
  save(fig,out,'fig07_flood_reference' if hazard=='flood' else 'fig08_landslide_reference')
 return counts
def communal(cfg,out):
 import importlib.util
 spec=__import__('importlib.util',fromlist=['spec_from_file_location']).spec_from_file_location('communal_renderer',cfg['communal_script']);mod=__import__('importlib.util',fromlist=['module_from_spec']).module_from_spec(spec);spec.loader.exec_module(mod)
 rows=list(csv.DictReader(Path(cfg['communal_summary']).open(encoding='utf-8-sig')))
 for r in rows:
  for k in r:
   if k.startswith('class_') or k in ['upper_percent','upper_km2']:r[k]=float(r[k]) if r[k] else None
 mod.plot(rows,out,palette_colors=[to_hex(c) for c in colors('susceptibility')])
def accessibility(out,extra_figures):
 audit={};modes=['normal','grayscale',*CVD];fig,axes=plt.subplots(6,5,figsize=(10,6));names=list(PALETTES)
 for i,key in enumerate(names):
  rgb=np.asarray(colors(key))[:,:3];row={}
  for j,mode in enumerate(modes):
   c=rgb if mode=='normal' else simulate(rgb,mode);lum=linear(c)@np.array([.2126,.7152,.0722]);descending=bool(np.all(np.diff(lum)<0));assert descending,(key,mode,lum)
   axes[i,j].imshow(c[None,:,:],aspect='auto');axes[i,j].set_xticks(range(5),range(1,6),fontsize=7);axes[i,j].set_yticks([])
   if i==0:axes[i,j].set_title(mode,fontsize=9)
   if j==0:axes[i,j].set_ylabel(key,rotation=0,ha='right',va='center',fontsize=8)
   row[mode]={'relative_luminance':lum.tolist(),'strictly_decreasing':descending,'minimum_adjacent_luminance_difference':float(np.min(-np.diff(lum)))}
  audit[key]={'matplotlib_palette':PALETTES[key],'hex_colors':[to_hex(c) for c in rgb],'checks':row}
 fig.tight_layout();save(fig,out,'palette_accessibility_check');check=out/'accessibility';check.mkdir(exist_ok=True)
 files=list(out.glob('*.png'));files=[p for p in files if p.stem!='palette_accessibility_check']+[Path(p) for p in extra_figures]
 for p in files:
  im=Image.open(p).convert('RGB');im.thumbnail((1100,1100));rgb=np.asarray(im,dtype=float)/255
  panes=[im]+[Image.fromarray(np.uint8(np.round(np.clip(simulate(rgb,m),0,1)*255))) for m in modes[1:]]
  w,h=im.size;sheet=Image.new('RGB',(3*w,2*(h+28)),'white');draw=ImageDraw.Draw(sheet)
  for i,(pane,mode) in enumerate(zip(panes,modes)):
   x=(i%3)*w;y=(i//3)*(h+28);sheet.paste(pane,(x,y+28));draw.text((x+8,y+5),mode,fill='black')
  sheet.save(check/(p.stem+'_simulations.jpg'),quality=92)
 (out/'palette_accessibility_audit.json').write_text(json.dumps({'method':'Local Machado et al. (2009) severity-100 matrices, linear sRGB then gamut clipping; grayscale; not a Coblis run or certification','source':'https://doi.org/10.1109/TVCG.2009.113','NHESS_guidance':'https://www.natural-hazards-and-earth-system-sciences.net/submission.html#figures-and-tables','palette_checks':audit,'simulated_figures':[p.stem for p in files],'visual_review_pending':True},indent=2),encoding='utf-8')
def main(config,output):
 cfg=json.loads(Path(config).read_text(encoding='utf-8'));out=Path(output);out.mkdir(parents=True,exist_ok=True)
 hashkeys=['domain','states','slope','twi','landcover','river','road','flood_config','landslide_config','flood_classes','landslide_classes','rainfall','communal_summary'];before={k:sha(cfg[k]) for k in hashkeys}
 report={'criteria':criteria(cfg,out),'rainfall':rainfall(cfg,out),'class_counts':susceptibility(cfg,out)};communal(cfg,out);accessibility(out,cfg.get('additional_check_figures',[]));after={k:sha(cfg[k]) for k in hashkeys};assert before==after
 report.update({'inputs_sha256':before,'all_inputs_unchanged':True,'palette_by_quantity':PALETTES,'no_model_or_cohort_change':True,'display_stride_criteria_and_susceptibility':5,'date':'2026-12-11'});(out/'palette_render_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8');return report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--output',required=True);a=p.parse_args();main(a.config,a.output)
