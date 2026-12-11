"""Regroup existing NHESS figures from unchanged external rasters and aggregate CSVs."""
from pathlib import Path
import json,csv,hashlib,sys,unicodedata
import numpy as np
from osgeo import gdal
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap,BoundaryNorm
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
gdal.UseExceptions()
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'pdf.fonttype':42,'ps.fonttype':42})
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def main(config,output):
 cfg=json.loads(Path(config).read_text(encoding='utf-8'));out=Path(output);out.mkdir(parents=True,exist_ok=True)
 keys=['domain','states','slope','twi','landcover','river','road','flood_classes','landslide_classes','flood_config','landslide_config','communal_summary','documentary_curves','flood_all_curve','flood_recall_curve','flood_undated_curve','landslide_curve'];hashes={k:sha(cfg[k]) for k in keys}
 ref=gdal.Open(cfg['domain']);full=ref.ReadAsArray();D=full[::5,::5].copy();gt=ref.GetGeoTransform();extent=[gt[0],gt[0]+ref.RasterXSize*gt[1],gt[3]+ref.RasterYSize*gt[5],gt[3]];state=gdal.Open(cfg['states']).ReadAsArray()[::5,::5].copy();mask=D==1;inside=D!=255
 flood=json.loads(Path(cfg['flood_config']).read_text());slide=json.loads(Path(cfg['landslide_config']).read_text());binscols={k:[plt.get_cmap(v)(p) for p in [.12,.315,.51,.705,.90]] for k,v in {'slope':'YlOrBr','twi':'Purples','river':'BuGn','road':'BuGn','landcover':'OrRd'}.items()};sus=[plt.get_cmap('cividis_r')(p) for p in [.05,.275,.5,.725,.95]]
 def save(fig,name):
  fig.savefig(out/(name+'.pdf'));fig.savefig(out/(name+'.png'),dpi=300);plt.close(fig)
 def base(ax):
  bg=np.zeros(D.shape,dtype='uint8');bg[inside]=1;bg[inside&np.isin(state,[2,3,4])]=2
  ax.imshow(bg,extent=extent,origin='upper',cmap=ListedColormap(['white','#eeeeee','#d7ecf6']),vmin=0,vmax=2,interpolation='nearest');ax.contour(inside.astype(float),levels=[.5],colors='black',linewidths=.45,extent=extent,origin='upper')
  for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'))
  ax.tick_params(labelsize=8);ax.set_xlabel('Easting (km)',fontsize=8,labelpad=1);ax.set_ylabel('Northing (km)',fontsize=8,labelpad=1)
  ax.annotate('N',(.95,.94),(.95,.72),xycoords='axes fraction',ha='center',fontsize=7.5,arrowprops={'arrowstyle':'->','lw':.7})
  ax.plot([extent[0]+4000,extent[0]+24000],[extent[2]+3000]*2,color='black',lw=1.5);ax.text(extent[0]+14000,extent[2]+4500,'20 km',ha='center',fontsize=7,bbox={'facecolor':'white','edgecolor':'none','pad':.4})
 def small(k):
  ds=gdal.Open(cfg[k]);assert np.allclose(ds.GetGeoTransform(),gt,rtol=0,atol=1e-7),k;return ds.ReadAsArray()[::5,::5].copy()
 # Six original panels redrawn at their final print size, not downscaled screenshots.
 fig=plt.figure(figsize=(180/25.4,185/25.4));layout=[(.09,.79),(.585,.79),(.09,.48),(.585,.48),(.09,.17),(.585,.17)]
 panel=[('slope','(a) Slope (degrees)'),('twi','(b) TWI (dimensionless)'),('river','(c) River distance (m)'),('road','(d) Road distance (m)'),('landcover','(e) Land-cover score, flood'),('landcover','(f) Land-cover score, landslide')]
 for i,((x,y),(k,title)) in enumerate(zip(layout,panel)):
  ax=fig.add_axes([x,y,.38,.15]);base(ax);a=small(k)
  if k=='landcover':
   z=np.zeros(a.shape,dtype='uint8');spec=flood if i==4 else slide
   for code,val in spec['landcover']['scores'].items():z[a==int(code)]=val
   z=z-1;note='Ordinal criterion scores 1 to 5'
  else:
   br=flood[k]['breaks'];z=np.digitize(a,br,right=False);values=[f'{v:.6f}'.rstrip('0').rstrip('.') if k=='twi' else f'{v:g}' for v in br];note='Boundaries: '+', '.join(values[:2])+'\n'+', '.join(values[2:])
  ax.imshow(np.ma.masked_where(~mask,z),extent=extent,origin='upper',cmap=ListedColormap(binscols[k]),norm=BoundaryNorm(np.arange(6)-.5,5),interpolation='nearest');ax.set_title(title,loc='left',fontsize=9,pad=4)
  leg=fig.add_axes([x,y-.065,.38,.014]);leg.imshow(np.arange(5)[None,:],aspect='auto',cmap=ListedColormap(binscols[k]),vmin=0,vmax=4);leg.set_yticks([]);leg.set_xticks(range(5),range(1,6));leg.tick_params(axis='x',labelsize=8,length=0,pad=1);leg.set_title('',fontsize=7,pad=2)
  fig.text(x+.19,y-.092,note,ha='center',va='top',fontsize=8)
 fig.text(.5,.008,'White: outside study extent; blue: water; grey: other exclusions. UTM 30N.\nTerrain: ASF ancillary SRTMGL1; land cover: Sentinel-2A. Rivers: HydroRIVERS; roads: © OpenStreetMap contributors, ODbL.',ha='center',fontsize=6.8)
 save(fig,'grouped_criteria')
 # Two susceptibility maps with one common numerical legend, unchanged classes.
 fig=plt.figure(figsize=(180/25.4,184/25.4));classcounts={}
 other=['white','#d7ecf6','#b6c8d0','#bb99bb'];bg=np.zeros(D.shape,dtype='uint8');bg[inside]=3;bg[inside&(state==2)]=1;bg[inside&np.isin(state,[3,4])]=2
 for y,k,title in [(.60,'flood','(a) Flood susceptibility'),(.21,'landslide','(b) Landslide susceptibility')]:
  ax=fig.add_axes([.09,y,.88,.29]);base(ax);a=small(k+'_classes');ax.imshow(bg,extent=extent,origin='upper',cmap=ListedColormap(other),norm=BoundaryNorm(np.arange(5)-.5,4),interpolation='nearest');ax.imshow(np.ma.masked_where(a==255,a),extent=extent,origin='upper',cmap=ListedColormap(sus),norm=BoundaryNorm(np.arange(.5,6),5),interpolation='nearest');ax.set_title(title,loc='left',fontsize=9)
  native=gdal.Open(cfg[k+'_classes']).ReadAsArray();assert np.array_equal(native!=255,full==1);classcounts[k]=np.bincount(native[full==1],minlength=6)[1:6].tolist();del native
 intervals=['[0, 0.2)','[0.2, 0.4)','[0.4, 0.6)','[0.6, 0.8)','[0.8, 1]'];handles=[Patch(facecolor=c,edgecolor='#333',lw=.3,label=l) for c,l in zip(sus,intervals)]+[Patch(facecolor=other[j],edgecolor='#333',lw=.3,label=l) for j,l in [(1,'Permanent water'),(2,'Other mapped water'),(3,'Data unavailable')]]+[Line2D([],[],color='black',lw=.6,label='Study boundary')]
 fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.035),ncol=3,fontsize=8,title='Relative index intervals and unscored areas',title_fontsize=8,frameon=False)
 fig.text(.5,.005,'Separate indices, not calibrated probabilities. © OpenStreetMap contributors, ODbL (flood road inputs).',ha='center',fontsize=7)
 save(fig,'grouped_susceptibility')
 # Municipal charts share row labels and ordering, retain every numerical annotation.
 rows=list(csv.DictReader(Path(cfg['communal_summary']).open(encoding='utf-8-sig')));fold=lambda s:''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if not unicodedata.combining(c));fig=plt.figure(figsize=(180/25.4,172/25.4));hatches=['','///','...','\\\\','xx'];axes=[]
 for idx,(left,k,title) in enumerate([(.19,'flood','(a) Flood'),(.61,'landslide','(b) Landslide')]):
  ax=fig.add_axes([left,.21,.26,.65]);axes.append(ax);data=sorted([r for r in rows if r['hazard']==k],key=lambda r:fold(r['display_name']));assert len(data)==23;y=np.arange(23);acc=np.zeros(23)
  for j in range(1,6):
   vals=np.array([float(r[f'class_{j}_percent'] or 0) for r in data]);ax.barh(y,vals,left=acc,height=.76,color=sus[j-1],edgecolor='#333',lw=.25,hatch=hatches[j-1]);acc+=vals
  ax.set_yticks(y,[r['display_name'] for r in data] if idx==0 else []);ax.invert_yaxis();ax.set_xlim(0,100);ax.set_xticks([0,50,100]);ax.tick_params(labelsize=8,axis='both',length=2);ax.set_axisbelow(True);ax.grid(axis='both',alpha=.15);ax.spines[['top','right']].set_visible(False);ax.set_xlabel('Included area (%)',fontsize=8);ax.set_title(title,loc='left',fontsize=9,pad=22)
  ax.text(1.05,1.015,'Index ≥ 0.6\nkm² (%)',transform=ax.transAxes,ha='left',fontsize=7,va='bottom')
  for i,r in enumerate(data):ax.text(105,i,f"{float(r['upper_km2']):.3f} ({float(r['upper_percent']):.3f})",va='center',fontsize=8,clip_on=False)
 handles=[Patch(facecolor=sus[i],edgecolor='#333',lw=.3,hatch=hatches[i],label=l) for i,l in enumerate(intervals)];fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.07),ncol=5,fontsize=8,title='Relative index intervals (not event probabilities)',title_fontsize=8,frameon=False)
 fig.text(.5,.015,'Common unit order and row labels. Denominator: uniquely assigned terrestrial cells.\nProject units are not certified current municipalities. Area composition, not population exposure or combined risk.',ha='center',fontsize=7)
 save(fig,'grouped_communal')
 # All supplied curve vertices are used, without interpolation or cohort changes.
 doc=np.genfromtxt(cfg['documentary_curves'],delimiter=',',names=True);fig=plt.figure(figsize=(180/25.4,178/25.4));curvechecks={}
 def curvebase(ax,title):
  ax.plot([0,1],[0,1],color='#999',ls='-.',lw=.7,label='Area-proportional reference');ax.set_xlim(0,1);ax.set_ylim(0,1);ax.set_xticks(np.arange(0,1.01,.2));ax.set_yticks(np.arange(0,1.01,.2));ax.tick_params(labelsize=7.5);ax.grid(alpha=.15);ax.set_title(title,loc='left',fontsize=9);ax.set_xlabel('Fraction of terrestrial area',fontsize=8)
 ax=fig.add_axes([.10,.66,.85,.25]);curvebase(ax,'(a) Documentary flood comparison');ax.plot(doc['fraction_terrestrial_area'],doc['five_confirmed_sites'],lw=1,color='#0072b2',label='Five point supports');ax.plot(doc['fraction_terrestrial_area'],doc['five_sites_one_road'],lw=1,color='#d55e00',ls='--',label='Five points + grouped road');ax.set_ylabel('Weighted fraction of supports',fontsize=8);ax.legend(loc='lower right',fontsize=8,framealpha=.9)
 for x,k,title in [(.10,'flood','(b) Survey flood damage'),(.60,'landslide','(c) Survey landslide damage')]:
  ax=fig.add_axes([x,.20,.35,.30]);curvebase(ax,title);ax.set_ylabel('Fraction of damage-site cells',fontsize=8)
  specs=[('flood_all_curve','#0072b2','-','All dates, n=74'),('flood_recall_curve','#d55e00','--','Recalled-year subset, n=71'),('flood_undated_curve','#009e73',':','No recalled date, n=3')] if k=='flood' else [('landslide_curve','#0072b2','-','Damage sites, n=22')]
  for key,color,style,label in specs:
   a=np.genfromtxt(cfg[key],delimiter=',',names=True);xx=a[a.dtype.names[0]];yy=a[a.dtype.names[1]];ax.plot(xx,yy,color=color,ls=style,lw=1,label=label);curvechecks[key]={'vertices':len(a),'integral':float(np.trapezoid(yy,xx))}
  handles,labels=ax.get_legend_handles_labels();ax.legend(handles[1:]+handles[:1],labels[1:]+labels[:1],loc='upper center',bbox_to_anchor=(.5,-.21),fontsize=8,frameon=False)
 fig.text(.5,.01,'Background: terrestrial area, not verified absences. Damage locations are not landslide rupture starts.\nSpatial supports and raster cells do not establish independent events. Integrals are not predictive accuracy.',ha='center',fontsize=7)
 save(fig,'grouped_evaluation')
 assert all(sha(cfg[k])==h for k,h in hashes.items())
 audit={'input_sha256':hashes,'all_inputs_unchanged':True,'raster_display_stride':5,'class_counts':classcounts,'curve_checks':curvechecks,'no_model_or_cohort_change':True,'figure_dimensions_mm':{'criteria':[180,185],'susceptibility':[180,184],'communal':[180,172],'evaluation':[180,178]},'font_sizes_pt':{'panel_titles':[8.5,9],'axes':[7.5,8],'legends':[7,8],'credit_notes':[6.8,7]},'scientific_text_rewritten':False};(out/'grouped_figure_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');print(json.dumps(audit,indent=2));return audit
if __name__=='__main__':
 if len(sys.argv)!=3:raise SystemExit('Usage: grouped_publication_figures.py INPUTS.local.json OUTPUT_DIRECTORY')
 main(sys.argv[1],sys.argv[2])




