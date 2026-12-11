from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import json,hashlib,unicodedata
import numpy as np
import arcpy
from osgeo import gdal,osr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch,Patch,Polygon
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
from PIL import Image,ImageOps
R=workspace_dir('NHESS_rainfall_revision_20261210')
gdal.UseExceptions()
cfg=json.loads((R.parent/'NHESS_study_area_notebook/study_area_inputs.local.json').read_text(encoding='utf-8'))
sr=arcpy.SpatialReference(32630);geo=arcpy.SpatialReference(4326)
def folded(s):return ''.join(c for c in unicodedata.normalize('NFKD',str(s).lower()) if c.isalnum())
study=next(arcpy.da.SearchCursor(cfg['study_boundary'],['SHAPE@']))[0].projectAs(sr)
country=next(arcpy.da.SearchCursor(cfg['official_country'],['SHAPE@']))[0].projectAs(sr)
district=next(g.projectAs(sr) for name,g in arcpy.da.SearchCursor(cfg['official_admin1'],['adm1_name','SHAPE@']) if 'abidjan' in folded(name))
water=[]
for nature,g in arcpy.da.SearchCursor(cfg['water'],['NATURE','SHAPE@']):
    if nature in ['Lac, étang','Fleuve, rivière']:
        gg=g.projectAs(sr).intersect(study,4)
        if gg and gg.pointCount:water.append(gg)
units=[]
for name,g in arcpy.da.SearchCursor(cfg['local_units'],['SHAPENAME','SHAPE@']):
    gg=g.projectAs(sr).intersect(study,4)
    if gg and gg.pointCount:units.append((name,gg))
def path(geom):
    verts=[];codes=[]
    for ring in json.loads(geom.JSON).get('rings',[]):
        pts=[(p[0],p[1]) for p in ring]
        if not pts:continue
        if pts[0]!=pts[-1]:pts.append(pts[0])
        verts.extend(pts);codes.extend([MplPath.MOVETO]+[MplPath.LINETO]*(len(pts)-2)+[MplPath.CLOSEPOLY])
    return MplPath(verts,codes)
def patch(ax,g,face='none',edge='none',lw=.5,style='-',z=1):
    obj=PathPatch(path(g),facecolor=face,edgecolor=edge,linewidth=lw,linestyle=style,zorder=z);ax.add_patch(obj);return obj
p=R/'CHIRPS_v2_mean_June_1991_2020_native.tif';ds=gdal.Open(str(p));a=ds.ReadAsArray();gt=ds.GetGeoTransform();nodata=ds.GetRasterBand(1).GetNoDataValue();valid=(a!=nodata)&np.isfinite(a)
lon=gt[0]+np.arange(a.shape[1]+1)*gt[1];lat=gt[3]+np.arange(a.shape[0]+1)*gt[5];xx,yy=np.meshgrid(lon,lat)
s=osr.SpatialReference();s.ImportFromEPSG(4326);s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);t=osr.SpatialReference();t.ImportFromEPSG(32630);t.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
coords=np.asarray(osr.CoordinateTransformation(s,t).TransformPoints(np.c_[xx.ravel(),yy.ravel()]));X=coords[:,0].reshape(xx.shape);Y=coords[:,1].reshape(yy.shape)
# Count source cells intersecting the operational extent for plotted-range diagnostics.
mem=gdal.GetDriverByName('MEM').Create('',a.shape[1],a.shape[0],1,gdal.GDT_Byte);mem.SetGeoTransform(gt);mem.SetProjection(ds.GetProjection())
study_geo=study.projectAs(geo)
from osgeo import ogr
v=ogr.GetDriverByName('MEM').CreateDataSource('');lyr=v.CreateLayer('extent',s,ogr.wkbMultiPolygon);f=ogr.Feature(lyr.GetLayerDefn())
# ArcGIS JSON is not GeoJSON; WKB retains polygon holes and multipart structure.
f.SetGeometry(ogr.CreateGeometryFromWkb(bytes(study_geo.WKB)));lyr.CreateFeature(f);gdal.RasterizeLayer(mem,[1],lyr,burn_values=[1],options=['ALL_TOUCHED=TRUE']);intersects=mem.ReadAsArray()>0
statsvals=a[valid&intersects];vmin=25*np.floor(statsvals.min()/25);vmax=25*np.ceil(statsvals.max()/25)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42})
fig=plt.figure(figsize=(7.2,6.2));ax=fig.add_axes([.095,.35,.865,.53]);ax.set_facecolor('#e6f4f6')
patch(ax,country,face='#ededed',z=1);patch(ax,study,face='#dddddd',z=2)
mesh=ax.pcolormesh(X,Y,np.ma.masked_where(~valid,a),cmap='cividis_r',vmin=vmin,vmax=vmax,shading='flat',rasterized=True,zorder=3)
mesh.set_clip_path(PathPatch(path(study),transform=ax.transData))
for rr,cc in zip(*np.where(~valid)):
    poly=Polygon([(X[rr,cc],Y[rr,cc]),(X[rr,cc+1],Y[rr,cc+1]),(X[rr+1,cc+1],Y[rr+1,cc+1]),(X[rr+1,cc],Y[rr+1,cc])],facecolor='#dddddd',edgecolor='#999999',hatch='///',linewidth=0,zorder=3.1)
    ax.add_patch(poly);poly.set_clip_path(PathPatch(path(study),transform=ax.transData))
for g in water:patch(ax,g,face='#e6f4f6',edge='#7997a0',lw=.35,z=4)
for name,g in units:patch(ax,g,edge='#777777',lw=.45,z=5)
patch(ax,district,edge='#222222',lw=1,style=(0,(4,2)),z=6);patch(ax,study,edge='black',lw=1.2,z=7)
e=study.extent;ax.set_xlim(e.XMin-4500,e.XMax+3500);ax.set_ylim(e.YMin-4500,e.YMax+3500);ax.set_aspect('equal')
ax.xaxis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'));ax.yaxis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'));ax.set_xlabel('Easting (km)');ax.set_ylabel('Northing (km)');ax.tick_params(labelsize=9)
names={'azaguie':'Azaguié','anyama':'Anyama','dabou':'Dabou','bingerville':'Bingerville','grandbassam':'Grand-Bassam','bonoua':'Bonoua','alepe':'Alépé','plateau':'Abidjan'}
labels=[]
for name,g in units:
    if folded(name) not in names:continue
    land=g.intersect(country,4)
    for surface in water:
        if land and land.pointCount and not land.disjoint(surface):land=land.difference(surface)
    pt=land.labelPoint if land and land.pointCount else g.labelPoint
    dx,dy=(0,-2400) if folded(name)=='plateau' else (0,0)
    text=names[folded(name)];ax.text(pt.X+dx,pt.Y+dy,text,ha='center',va='center',fontsize=8.5,color='#111111',path_effects=[pe.withStroke(linewidth=2.1,foreground='white')],zorder=9);labels.append(text)
ax.text(398000,582000,'Ébrié Lagoon',fontsize=9,fontstyle='italic',ha='center',color='#385c68',path_effects=[pe.withStroke(linewidth=1.7,foreground='#e6f4f6')],zorder=10)
x0=e.XMin+2500;y0=e.YMin+1800;ax.plot([x0,x0+20000],[y0,y0],color='black',lw=2,zorder=11);ax.text(x0+10000,y0+1600,'20 km',ha='center',fontsize=9,bbox=dict(facecolor='white',edgecolor='none',pad=1.5),zorder=12)
ax.annotate('N',xy=(.955,.94),xytext=(.955,.77),xycoords='axes fraction',ha='center',fontsize=10,arrowprops=dict(arrowstyle='->',lw=1.1),zorder=12)
cax=fig.add_axes([.21,.23,.65,.032]);cb=fig.colorbar(mesh,cax=cax,orientation='horizontal');cb.set_ticks(np.arange(vmin,vmax+1,50));cb.set_label('Mean June total precipitation, 1991–2020 (mm)',fontsize=10);cb.ax.tick_params(labelsize=9)
handles=[Line2D([0],[0],color='black',lw=1.2,label='Operational study extent (SDUGA layer)'),Line2D([0],[0],color='#222222',lw=1,ls='--',label='Autonomous District of Abidjan'),Line2D([0],[0],color='#777777',lw=.65,label='Local project boundaries'),Patch(facecolor='#e6f4f6',edgecolor='#7997a0',label='Water / lagoon'),Patch(facecolor='#dddddd',edgecolor='#999999',hatch='///',label='CHIRPS estimate unavailable')]
fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.52,.055),ncol=2,frameon=False,fontsize=8.5,columnspacing=1.3,handlelength=2.5)
fig.suptitle('June precipitation climatology — CHIRPS v2.0',y=.975,fontsize=12)
fig.text(.53,.915,'Mean of 30 June monthly totals • native 0.05° grid • no spatial smoothing',ha='center',fontsize=9)
fig.text(.52,.018,'CHIRPS: CHC/UCSB, public domain. Boundaries: CNTIG/OCHA COD-AB and project layers.\nWater: project source, © OpenStreetMap contributors (ODbL). Display: WGS 84 / UTM 30N.',ha='center',fontsize=7.1)
fig.savefig(R/'rainfall_June_1991_2020_reference.pdf');fig.savefig(R/'rainfall_June_1991_2020_reference.png',dpi=300);fig.savefig(R/'rainfall_June_1991_2020_reference.tif',dpi=300);plt.close(fig)
ImageOps.grayscale(Image.open(R/'rainfall_June_1991_2020_reference.png')).save(R/'rainfall_grayscale_check.png')
sources=[]
for role in ['study_boundary','local_units','water','official_country','official_admin1']:
    fp=Path(cfg[role]);parts=[]
    for ext in ['.shp','.shx','.dbf','.prj','.cpg']:
        q=fp.with_suffix(ext)
        if q.exists():parts.append({'filename':q.name,'sha256':hashlib.sha256(q.read_bytes()).hexdigest()})
    sources.append({'role':role,'path_PRIVATE':str(fp),'components':parts})
report={'rainfall_raster_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'display_projection':'EPSG:32630; native raster values retained, cell corners projected for display','interpolation':'none; pcolormesh native cell footprints, clipped to operational extent','color_scale_limits_mm':[float(vmin),float(vmax)],'valid_native_cells_intersecting_extent':int((valid&intersects).sum()),'missing_native_cells_intersecting_extent':int((~valid&intersects).sum()),'value_range_intersecting_extent_mm':[float(statsvals.min()),float(statsvals.max())],'water_not_reclassified_as_rainfall_no_data':True,'boundary_semantics':['solid black: supplied operational SDUGA layer, not an asserted exact JICA perimeter','dashed black: official autonomous district','thin grey: local project units; exact release metadata unresolved'],'municipalities_labeled':labels,'sources':sources,'checks':{'all_30_Junes_required':True,'no_spatial_smoothing':True,'source_data_not_modified':True,'colorvision_friendly_perceptual_colormap':'cividis_r','line_styles_and_water_fill_independent_of_rainfall_colour':True,'grayscale_rendered':True}}
(R/'rainfall_map_provenance_PRIVATE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='sources'},ensure_ascii=False,indent=2))
