"""Study-area locator using supplied SDUGA, commune, domain and Natural Earth paths."""
import sys,json,hashlib
from pathlib import Path
def run(config,output):
 import arcpy,numpy as np,matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.colors import ListedColormap
 from matplotlib.patches import Patch,Rectangle
 from matplotlib.lines import Line2D
 from matplotlib.ticker import FuncFormatter
 cfg=json.loads(Path(config).read_text(encoding='utf-8'));out=Path(output);out.mkdir(exist_ok=True,parents=True)
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
 ref=arcpy.Raster(cfg['domain']);D=arcpy.RasterToNumPyArray(ref,nodata_to_value=255);state=arcpy.RasterToNumPyArray(arcpy.Raster(cfg['states']),nodata_to_value=255);inside=D!=255
 boundary=next(arcpy.da.SearchCursor(cfg['boundary'],['SHAPE@']))[0].projectAs(ref.spatialReference)
 def lines(ax,g,color,lw):
  for part in g:
   xy=[]
   for p in part:
    if p is None:
     if xy:ax.plot(*np.asarray(xy).T,color=color,lw=lw);xy=[]
    else:xy.append([p.X,p.Y])
   if xy:ax.plot(*np.asarray(xy).T,color=color,lw=lw)
 fig=plt.figure(figsize=(180/25.4,180/25.4));a=fig.add_axes([.09,.57,.45,.38]);a.set_facecolor('#e7f1f5')
 neighbors=['CIV','GHA','LBR','GIN','MLI','BFA'];names={'CIV':"Côte d’Ivoire",'GHA':'Ghana','LBR':'Liberia','GIN':'Guinea','MLI':'Mali','BFA':'Burkina Faso'}
 for iso,g in arcpy.da.SearchCursor(cfg['countries'],['ADM0_A3','SHAPE@']):
  if iso not in neighbors:continue
  for part in g:
   xy=[(p.X,p.Y) for p in part if p is not None]
   if xy:a.fill(*np.asarray(xy).T,facecolor='#b4b4b4' if iso=='CIV' else '#eeeeee',edgecolor='#555555',lw=.6)
  pt=g.labelPoint;a.text(pt.X,pt.Y,names[iso],ha='center',va='center',fontsize=8)
 a.set_xlim(-12,1.5);a.set_ylim(3,14);a.set_aspect('equal');a.set_xlabel('Longitude (°)');a.set_ylabel('Latitude (°)');a.set_title('(a) West African context',fontsize=11)
 geo=boundary.projectAs(arcpy.SpatialReference(4326));e=geo.extent;a.add_patch(Rectangle((e.XMin,e.YMin),e.width,e.height,fill=False,lw=1.6,edgecolor='black'));a.annotate('Study area',xy=((e.XMin+e.XMax)/2,e.YMin),xytext=(-8,3.8),fontsize=9,arrowprops=dict(arrowstyle='->'))
 legend=[Line2D([0],[0],color='black',lw=1.2,label='SDUGA study boundary'),Line2D([0],[0],color='#666666',lw=.6,label='Municipal source boundaries'),Patch(facecolor='#cfcfcf',edgecolor='black',label='Adopted terrestrial domain'),Patch(facecolor='#d7ecf6',edgecolor='black',label='Mapped water exclusions'),Patch(facecolor='#f4ece2',edgecolor='black',label='Other domain exclusions')]
 fig.legend(handles=legend,loc='upper left',bbox_to_anchor=(.56,.91),fontsize=9,frameon=False)
 fig.text(.59,.62,'National context: WGS 84\nLocal map: UTM zone 30N\nBoundary and commune\nsource versions pending.',fontsize=9,ha='left')
 ax=fig.add_axes([.1,.12,.87,.34]);extent=[ref.extent.XMin,ref.extent.XMax,ref.extent.YMin,ref.extent.YMax];bg=np.zeros(D.shape,dtype='uint8');bg[inside]=1;bg[D==1]=2;bg[inside&np.isin(state,[2,3,4])]=3
 ax.imshow(bg[::5,::5],extent=extent,origin='upper',cmap=ListedColormap(['white','#f4ece2','#cfcfcf','#d7ecf6']),vmin=0,vmax=3,interpolation='nearest')
 for name,g in arcpy.da.SearchCursor(cfg['communes'],['SHAPENAME','SHAPE@']):
  clipped=g.projectAs(ref.spatialReference).intersect(boundary,4)
  if clipped and clipped.pointCount:lines(ax,clipped,'#666666',.5)
 lines(ax,boundary,'black',1.0);ax.set_title('(b) Greater Abidjan and the adopted calculation domain',fontsize=11)
 for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'))
 ax.set_xlabel('Easting (km)');ax.set_ylabel('Northing (km)');ax.tick_params(labelsize=9)
 ax.annotate('N',xy=(.94,.94),xytext=(.94,.70),xycoords='axes fraction',ha='center',arrowprops=dict(arrowstyle='->'))
 ax.plot([extent[0]+4000,extent[0]+24000],[extent[2]+3000]*2,color='black',lw=2);ax.text(extent[0]+14000,extent[2]+4800,'20 km',ha='center',fontsize=9,bbox=dict(facecolor='white',edgecolor='none'))
 pt=arcpy.PointGeometry(arcpy.Point(-4.05,5.27),arcpy.SpatialReference(4326)).projectAs(ref.spatialReference).firstPoint;ax.text(pt.X,pt.Y,'Ébrié Lagoon',fontsize=9,ha='center',bbox=dict(facecolor='white',edgecolor='none',alpha=.8))
 fig.text(.5,.015,'Sources: Natural Earth countries 1:110m v5.1.1; SDUGA boundary and commune source layers;\nJRC 2020 and land-cover water exclusions. Local display ≈62.5 m; no terrain score on excluded water.',ha='center',fontsize=9)
 fig.savefig(out/'study_area_location.png',dpi=300);fig.savefig(out/'study_area_location.pdf');plt.close(fig)
 (out/'location_provenance.json').write_text(json.dumps({'national_source':'Natural Earth Admin 0 countries 1:110m v5.1.1','source_page':'https://www.naturalearthdata.com/downloads/110m-cultural-vectors/110m-admin-0-countries/','download_url':'https://naturalearth.s3.amazonaws.com/110m_cultural/ne_110m_admin_0_countries.zip','national_rights':'Public domain','national_shp_sha256':hashlib.sha256(Path(cfg['countries']).read_bytes()).hexdigest(),'local_boundary_source':'SDUGA project source; version/rights still pending','commune_source':'Communes_SDUGA; version/rights still pending','communes':'Clipped for display only; no exposure totals assigned by municipality','lagoon_label':'Contextual label placement, not a measured site'},indent=2));print('Study-area locator rendered.',flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2])
