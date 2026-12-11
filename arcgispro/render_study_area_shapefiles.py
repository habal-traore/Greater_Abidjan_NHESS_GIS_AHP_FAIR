# %% Imports
from pathlib import Path
import os, sys, json, csv, hashlib, unicodedata, collections
import arcpy
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch, Patch, Rectangle
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

# %% Configuration locale, séparée du notebook public
CONFIG_PATH = Path(os.environ.get('NHESS_STUDY_AREA_INPUTS', 'study_area_inputs.local.json'))
if '__file__' in globals() and len(sys.argv)>1:
    CONFIG_PATH = Path(sys.argv[1])
if not CONFIG_PATH.is_file():
    candidates=[Path('config/local/study_area_inputs.local.json'),Path('../config/local/study_area_inputs.local.json'),Path('../study_area_inputs.local.json')]
    CONFIG_PATH=next((p for p in candidates if p.is_file()),CONFIG_PATH)
CONFIG_PATH = CONFIG_PATH.resolve()
cfg = json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
def configured_path(key):
    path = Path(cfg[key])
    return path if path.is_absolute() else (CONFIG_PATH.parent/path).resolve()
output = configured_path('output_directory')
output.mkdir(parents=True, exist_ok=True)
paths = {key: configured_path(key) for key in ['study_boundary','local_units','water','official_country','official_admin1','official_capitals']}
assert all(p.is_file() and p.suffix.lower()=='.shp' for p in paths.values())
sr_local = arcpy.SpatialReference(32630)
sr_geo = arcpy.SpatialReference(4326)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,'ps.fonttype':42})
print('Inputs:', ', '.join(p.name for p in paths.values()))

# %% Inventaire et empreintes des shapefiles
inventory=[]
for role,path in paths.items():
    desc=arcpy.Describe(str(path))
    assert desc.spatialReference.factoryCode in [4326,3857,32630], 'Unknown or unsupported input CRS'
    components=[]
    for suffix in ['.shp','.shx','.dbf','.prj','.cpg']:
        part=path.with_suffix(suffix)
        if part.exists():
            h=hashlib.sha256()
            with part.open('rb') as stream:
                for block in iter(lambda:stream.read(8*1024*1024),b''): h.update(block)
            components.append({'filename':part.name,'bytes':part.stat().st_size,'sha256':h.hexdigest()})
    inventory.append({'role':role,'filename':path.name,'source_epsg':desc.spatialReference.factoryCode,'geometry_type':desc.shapeType,'feature_count':int(arcpy.management.GetCount(str(path))[0]),'components':components})
print([(r['role'],r['feature_count'],r['source_epsg']) for r in inventory])

# %% Préparation des géométries, sans modifier les sources
study_geoms=[r[0] for r in arcpy.da.SearchCursor(str(paths['study_boundary']),['SHAPE@'])]
assert len(study_geoms)==1
study=study_geoms[0].projectAs(sr_local)
assert study.pointCount>0 and study.area>0
country_geoms=[r[0] for r in arcpy.da.SearchCursor(str(paths['official_country']),['SHAPE@'])]
assert len(country_geoms)==1
country=country_geoms[0].projectAs(sr_geo)
country_local=country.projectAs(sr_local)
def folded(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if c.isalnum())
admin1=[]
for name,version,valid,g in arcpy.da.SearchCursor(str(paths['official_admin1']),['adm1_name','version','valid_on','SHAPE@']):
    admin1.append({'name':name,'version':version,'valid_on':valid.isoformat() if valid else None,'geometry':g.projectAs(sr_geo)})
district=[r for r in admin1 if 'abidjan' in folded(r['name'])]
assert len(district)==1
district=district[0]['geometry'].projectAs(sr_local)
aliases={'adjame':'Adjamé','attecoube':'Attécoubé','portbouet':'Port-Bouët'}
units=[]
for name,level,g in arcpy.da.SearchCursor(str(paths['local_units']),['SHAPENAME','LEVEL','SHAPE@']):
    clipped=g.projectAs(sr_local).intersect(study,4)
    if clipped and clipped.pointCount and clipped.area>0:
        units.append({'source_name':name,'display_name':aliases.get(folded(name),name),'source_level':level,'geometry':clipped,'area_km2_clipped':clipped.area/1e6})
urban_names=['Abobo','Adjame','Attecoube','Cocody','Koumassi','Marcory','Plateau','Port-bouët','Treichville','Yopougon']
urban_ids={folded(name):i+1 for i,name in enumerate(urban_names)}
urban=[r for r in units if folded(r['source_name']) in urban_ids]
assert len(urban)==10
for r in urban:r['map_number']=urban_ids[folded(r['source_name'])]
water=[];water_natures=collections.Counter();water_sources=collections.Counter();water_dates=[];water_labels=[]
for nature,name,source,date,g in arcpy.da.SearchCursor(str(paths['water']),['NATURE','NOM','SOURCE','DATE_MAJ','SHAPE@']):
    water_natures[nature]+=1;water_sources[source]+=1
    if date:water_dates.append(str(date))
    # Wetlands and constructed basins are not re-labelled as open water.
    if nature not in ['Lac, étang','Fleuve, rivière']:continue
    gg=g.projectAs(sr_local)
    if gg and gg.pointCount:
        water.append(gg)
        if name and name!='NC' and 'lagune' in folded(name):water_labels.append((name,gg))
def land_label_point(geom):
    land=geom.intersect(country_local,4)
    for surface in water:
        if land and land.pointCount and not land.disjoint(surface):land=land.difference(surface)
    return land.labelPoint if land and land.pointCount else geom.labelPoint
for r in units:r['label_point']=land_label_point(r['geometry'])
capitals=[]
for name,g in arcpy.da.SearchCursor(str(paths['official_capitals']),['name','SHAPE@']):
    if folded(name) in ['abidjan','yamoussoukro']:capitals.append((name,g.projectAs(sr_geo)))
assert any(folded(name)=='abidjan' for name,g in capitals)
print('Local units retained:',len(units),'; numbered urban units:',len(urban))
print('Water categories:',dict(water_natures),'; selected open-water features:',len(water))

# %% Fonctions de dessin, coordonnées et étiquettes
def polygon_patch(ax,geom,face,edge='none',lw=0.5,zorder=1,alpha=1):
    data=json.loads(geom.JSON);vertices=[];codes=[]
    for ring in data.get('rings',[]):
        if len(ring)<3:continue
        points=[(p[0],p[1]) for p in ring]
        if points[0]!=points[-1]:points.append(points[0])
        vertices.extend(points);codes.extend([MplPath.MOVETO]+[MplPath.LINETO]*(len(points)-2)+[MplPath.CLOSEPOLY])
    if vertices:
        patch=PathPatch(MplPath(vertices,codes),facecolor=face,edgecolor=edge,linewidth=lw,zorder=zorder,alpha=alpha)
        ax.add_patch(patch)
def outline(ax,geom,color,lw,style='-',zorder=4):
    for part in geom:
        xy=[]
        for point in part:
            if point is None:
                if xy:ax.plot(*np.asarray(xy).T,color=color,lw=lw,ls=style,zorder=zorder);xy=[]
            else:xy.append([point.X,point.Y])
        if xy:ax.plot(*np.asarray(xy).T,color=color,lw=lw,ls=style,zorder=zorder)
halo=[pe.withStroke(linewidth=2.2,foreground='white')]
def local_base(ax,bounds):
    ax.set_facecolor('#b4d2e1')
    polygon_patch(ax,country_local,'#eeeeeb',zorder=1)
    polygon_patch(ax,study.intersect(country_local,4),'#f4ead7',zorder=2)
    for g in water:polygon_patch(ax,g,'#b4d2e1',zorder=3)
    for r in units:outline(ax,r['geometry'],'#777777',.45,zorder=4)
    outline(ax,district,'#215577',1.0,'--',zorder=5)
    outline(ax,study,'black',1.2,zorder=6)
    ax.set_xlim(bounds[0],bounds[1]);ax.set_ylim(bounds[2],bounds[3]);ax.set_aspect('equal')
    for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda value,pos:f'{value/1000:.0f}'))
    ax.tick_params(labelsize=8);ax.set_xlabel('Easting (km)',fontsize=9);ax.set_ylabel('Northing (km)',fontsize=9)
def scale_north(ax,distance_km):
    x0,x1=ax.get_xlim();y0,y1=ax.get_ylim();x=x0+.04*(x1-x0);y=y0+.045*(y1-y0);length=distance_km*1000
    ax.plot([x,x+length],[y,y],color='black',lw=2,zorder=9)
    ax.text(x+length/2,y+.025*(y1-y0),f'{distance_km:g} km',ha='center',fontsize=8,zorder=10,bbox=dict(facecolor='white',edgecolor='none',pad=1.5))
    ax.annotate('N',xy=(.95,.94),xytext=(.95,.75),xycoords='axes fraction',ha='center',fontsize=9,arrowprops=dict(arrowstyle='->',lw=1),zorder=10)

# %% Composition de la planche cartographique
fig=plt.figure(figsize=(180/25.4,200/25.4))
ax_country=fig.add_axes([.075,.70,.32,.26])
ax_urban=fig.add_axes([.49,.70,.47,.26])
ax_main=fig.add_axes([.08,.23,.88,.36])
# (a) National institutional source; no generic locator polygon substituted.
polygon_patch(ax_country,country,'#eeeeeb',edge='#777777',lw=.65)
for r in admin1:outline(ax_country,r['geometry'],'#bbbbbb',.3,zorder=2)
polygon_patch(ax_country,district.projectAs(sr_geo),'#cfdee8',edge='#215577',lw=.8,zorder=3)
outline(ax_country,study.projectAs(sr_geo),'black',1.15,zorder=5)
e=country.extent;ax_country.set_xlim(e.XMin-.4,e.XMax+.4);ax_country.set_ylim(e.YMin-.5,e.YMax+.3);ax_country.set_aspect('equal')
ax_country.set_xlabel('Longitude (°)',fontsize=9);ax_country.set_ylabel('Latitude (°)',fontsize=9);ax_country.tick_params(labelsize=8)
for name,g in capitals:
    p=g.firstPoint;ax_country.plot(p.X,p.Y,'o',color='black',ms=2.5,zorder=7)
    dx,dy=(.1,.22) if folded(name)=='yamoussoukro' else (-2.0,-.55)
    ax_country.annotate(name,xy=(p.X,p.Y),xytext=(p.X+dx,p.Y+dy),fontsize=8,ha='left',path_effects=halo,arrowprops=dict(arrowstyle='-',lw=.5),zorder=8)
ax_country.set_title("(a) Côte d'Ivoire",loc='left',fontsize=10)
# (b) Urban detail: numbers prevent long labels overlapping small polygons.
xmin=min(r['geometry'].extent.XMin for r in urban);xmax=max(r['geometry'].extent.XMax for r in urban)
ymin=min(r['geometry'].extent.YMin for r in urban);ymax=max(r['geometry'].extent.YMax for r in urban)
urban_bounds=[xmin-1800,xmax+1800,ymin-1600,ymax+1600]
local_base(ax_urban,urban_bounds)
for r in urban:
    p=r['label_point']
    dx,dy={3:(-500,-200),7:(300,200)}.get(r['map_number'],(0,0))
    ax_urban.text(p.X+dx,p.Y+dy,str(r['map_number']),ha='center',va='center',fontsize=9,fontweight='bold',zorder=11,bbox=dict(boxstyle='circle,pad=.12',facecolor='white',edgecolor='#555555',linewidth=.4))
scale_north(ax_urban,5);ax_urban.set_title('(b) Abidjan urban core',loc='left',fontsize=10)
# (c) Full planning study extent and the wider peripheral area.
e=study.extent;bounds=[e.XMin-1800,e.XMax+1800,e.YMin-2200,e.YMax+2200]
local_base(ax_main,bounds)
main_labels=[]
for r in units:
    if folded(r['source_name']) in urban_ids:continue
    if r['area_km2_clipped']<1:continue
    p=r['label_point']
    offsets={'attoutou':(-6500,1000),'jacqueville':(3500,0),'bongo':(1000,1500),'oghlwapo':(1500,6500)}
    dx,dy=offsets.get(folded(r['source_name']),(0,0))
    label=ax_main.annotate(r['display_name'],xy=(p.X,p.Y),xytext=(p.X+dx,p.Y+dy),ha='center',va='center',fontsize=8.5,path_effects=halo,zorder=8,arrowprops=dict(arrowstyle='-',lw=.5,color='#555555') if dx or dy else None)
    main_labels.append(label)
for name,g in water_labels:
    if folded(name)!='laguneebrie':continue
    p=g.labelPoint
    label=ax_main.text(p.X,p.Y,'Ébrié Lagoon',ha='center',va='center',fontsize=9,fontstyle='italic',path_effects=halo,zorder=8)
    main_labels.append(label)
ax_main.add_patch(Rectangle((urban_bounds[0],urban_bounds[2]),urban_bounds[1]-urban_bounds[0],urban_bounds[3]-urban_bounds[2],fill=False,lw=.8,ls=':',edgecolor='black',zorder=8))
ax_main.text(urban_bounds[0]+1000,urban_bounds[3]-1500,'Detail (b)',fontsize=8,ha='left',va='top',path_effects=halo,zorder=10)
scale_north(ax_main,20);ax_main.set_title('(c) Greater Abidjan: SDUGA study area',loc='left',fontsize=10)
# Names and symbology are inside the exported figure, not separate UI legends.
fig.text(.08,.174,'Urban municipalities in panel (b)',fontsize=9,fontweight='bold')
for index,r in enumerate(sorted(urban,key=lambda r:r['map_number'])):
    col=index%5;row=index//5
    fig.text(.08+col*.18,.153-row*.022,f"{r['map_number']}  {r['display_name']}",fontsize=9)
handles=[Line2D([0],[0],color='black',lw=1.2,label='SDUGA study boundary'),Line2D([0],[0],color='#215577',lw=1,ls='--',label='Abidjan autonomous district'),Line2D([0],[0],color='#777777',lw=.6,label='Local boundaries'),Patch(facecolor='#f4ead7',edgecolor='#777777',linewidth=.4,label='Land in study area'),Patch(facecolor='#b4d2e1',edgecolor='#777777',linewidth=.4,label='Water / sea'),Line2D([0],[0],color='black',lw=.8,ls=':',label='Urban inset extent')]
fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.064),ncol=3,fontsize=9,frameon=False)
fig.text(.5,.008,'National and district boundaries: CNTIG / OCHA COD-AB v01 (2018), CC BY 3.0 IGO.\nSDUGA and local units: project shapefiles. Water: © OpenStreetMap contributors, ODbL.\nwww.openstreetmap.org/copyright · Local panels: WGS 84 / UTM 30N; national panel: WGS 84.',ha='center',fontsize=8.5)
fig.canvas.draw()
from matplotlib.text import Text
renderer=fig.canvas.get_renderer()
label_overlaps=[]
for i,first in enumerate(main_labels):
    box=Text.get_window_extent(first,renderer=renderer)
    for second in main_labels[i+1:]:
        if box.overlaps(Text.get_window_extent(second,renderer=renderer)):label_overlaps.append([first.get_text(),second.get_text()])
assert not label_overlaps, 'Regional text labels overlap: '+str(label_overlaps)
fig.savefig(output/'study_area_shapefiles.png',dpi=300)
fig.savefig(output/'study_area_shapefiles.pdf')
plt.close(fig)
print('Exported study_area_shapefiles.png and .pdf')

# %% Traçabilité, dictionnaire des étiquettes et limites
labels=[{'source_name':r['source_name'],'display_name':r['display_name'],'source_level':r['source_level'],'urban_number':urban_ids.get(folded(r['source_name'])),'clipped_area_km2':r['area_km2_clipped']} for r in units]
with (output/'study_area_label_dictionary.csv').open('w',encoding='utf-8',newline='') as stream:
    writer=csv.DictWriter(stream,fieldnames=labels[0]);writer.writeheader();writer.writerows(labels)
official_metadata=json.loads(configured_path('official_metadata').read_text(encoding='utf-8'))
provenance={'purpose':'Study-area presentation; does not change susceptibility, exposure or calculation domain','inputs':inventory,'official_source':official_metadata,'local_panel_epsg':32630,'national_panel_epsg':4326,'study_boundary_projected_area_km2':study.area/1e6,'local_unit_count':len(units),'numbered_urban_unit_count':len(urban),'water_categories_all':dict(water_natures),'water_source_values':dict(water_sources),'water_feature_date_attribute_range':[min(water_dates),max(water_dates)],'water_selection':['Lac, étang','Fleuve, rivière'],'not_water_selected':['Zone humide','Bassin'],'label_aliases':aliases,'regional_label_text_overlaps':label_overlaps,'checks':['Known input CRS','Single SDUGA and national polygons','Exactly one official Abidjan autonomous-district feature','Exactly 10 selected urban units','Local units clipped for display only','Polygon ring structure retained in drawing'],'limitations':['SDUGA and local-unit source dates/redistribution terms still require institutional verification','Project local units are not asserted as identical to current official administrative levels','Water attribute dates are not a measured acquisition or snapshot date','Coastal land mask from national layer and local inland-water geometries can have different positional detail','Presentation map only; no analytical domain or source geometry altered']}
public=json.dumps(provenance,indent=2,ensure_ascii=True)
import re
assert not re.search(r'(?<![A-Za-z])[A-Za-z]:[\\/]',public),'Personal path in public provenance'
(output/'study_area_provenance.json').write_text(public,encoding='utf-8')
assert (output/'study_area_shapefiles.pdf').stat().st_size<5_000_000
print('Study boundary area (projected):',round(study.area/1e6,3),'km²; provenance exported.')
