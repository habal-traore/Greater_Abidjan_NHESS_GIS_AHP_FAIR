"""Display-only Figure 1 revision. Source geometries and analytical rasters are read only."""
from pathlib import Path
import json,sys,unicodedata,hashlib
import numpy as np
from osgeo import ogr,osr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch,Patch,Rectangle
from matplotlib.path import Path as MP
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter,MaxNLocator
import matplotlib.patheffects as pe
ogr.UseExceptions()
if len(sys.argv)!=3:raise SystemExit('Usage: render_study_area_editorial.py INPUTS.local.json OUTPUT_DIRECTORY')
CFG=Path(sys.argv[1]).resolve();O=Path(sys.argv[2])
O.mkdir(parents=True,exist_ok=True);cfg=json.loads(CFG.read_text(encoding='utf-8'))
for role in ['study_boundary','local_units','water','official_country','official_admin1','official_capitals']:
 p=Path(cfg[role]);cfg[role]=str(p if p.is_absolute() else (CFG.parent/p).resolve())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'pdf.fonttype':42})
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def fold(s):return ''.join(c for c in unicodedata.normalize('NFKD',str(s).lower()) if c.isalnum())
def sr(e):
 s=osr.SpatialReference();s.ImportFromEPSG(e);s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);return s
target=sr(32630);geo=sr(4326)
def load(role,fields=(),to=target):
 ds=ogr.Open(cfg[role]);ly=ds.GetLayer();ss=ly.GetSpatialRef().Clone();ss.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);tr=osr.CoordinateTransformation(ss,to);out=[]
 for f in ly:
  g=f.GetGeometryRef().Clone();g.Transform(tr);out.append((dict(zip(fields,[f.GetField(k) for k in fields])),g))
 return out
def paths(g):
 if g.IsEmpty():return
 if g.GetGeometryName() in ['POLYGON','LINEARRING','LINESTRING']:
  if g.GetGeometryName()=='POLYGON':
   for i in range(g.GetGeometryCount()):yield np.asarray(g.GetGeometryRef(i).GetPoints())[:,:2]
  else:yield np.asarray(g.GetPoints())[:,:2]
 else:
  for i in range(g.GetGeometryCount()):yield from paths(g.GetGeometryRef(i))
def draw(ax,g,face='none',edge='none',lw=.5,ls='-',z=1):
 verts=[];codes=[]
 for p in paths(g):
  if len(p)<3:continue
  if not np.array_equal(p[0],p[-1]):p=np.vstack([p,p[0]])
  verts.extend(p);codes.extend([MP.MOVETO]+[MP.LINETO]*(len(p)-2)+[MP.CLOSEPOLY])
 if verts:ax.add_patch(PathPatch(MP(verts,codes),facecolor=face,edgecolor=edge,lw=lw,ls=ls,zorder=z))
def outline(ax,g,**kw):
 for p in paths(g):ax.plot(*p.T,**kw)
inventory={}
for role in ['study_boundary','local_units','water','official_country','official_admin1','official_capitals']:
 p=Path(cfg[role]);inventory[role]={x.name:sha(x) for x in p.parent.glob(p.stem+'.*') if x.suffix in ['.shp','.shx','.prj','.dbf','.cpg']}
study=load('study_boundary')[0][1];country=load('official_country')[0][1];national=load('official_country',to=geo)[0][1]
district=next(g for d,g in load('official_admin1',['adm1_name']) if 'abidjan' in fold(d['adm1_name']))
displayland=study.Intersection(country);districtline=district.Boundary().Intersection(displayland)
units=[(d['SHAPENAME'],g.Intersection(study)) for d,g in load('local_units',['SHAPENAME'])]
water=[(d,g.Intersection(study)) for d,g in load('water',['NATURE','NOM','SOURCE','DATE_MAJ']) if d['NATURE'] in ['Lac, étang','Fleuve, rivière']]
water=[(d,g) for d,g in water if not g.IsEmpty()]
waterunion=water[0][1].Clone()
for _,g in water[1:]:waterunion=waterunion.Union(g)
def labelpoint(g):
 land=g.Intersection(country).Difference(waterunion)
 return (land if not land.IsEmpty() else g).PointOnSurface()
urbanlist=['Abobo','Adjamé','Attécoubé','Cocody','Koumassi','Marcory','Plateau','Port-Bouët','Treichville','Yopougon'];ids={fold(n):i+1 for i,n in enumerate(urbanlist)}
urban=[(n,g) for n,g in units if fold(n) in ids];assert len(urban)==10
def bounds(g,pad=1800):
 x0,x1,y0,y1=g.GetEnvelope();return [x0-pad,x1+pad,y0-pad,y1+pad]
ug=urban[0][1].Clone()
for _,g in urban[1:]:ug=ug.Union(g)
ub=bounds(ug);sb=bounds(study,2300)
WATER='#d5e8ef';LAND='#f1e7d2';halo=[pe.withStroke(linewidth=1.5,foreground='white')]
fig=plt.figure(figsize=(180/25.4,215/25.4));a=fig.add_axes([.09,.70,.30,.255]);b=fig.add_axes([.50,.70,.46,.255]);c=fig.add_axes([.09,.285,.87,.345])
def north(ax):ax.annotate('N',xy=(.95,.94),xytext=(.95,.78),xycoords='axes fraction',ha='center',fontsize=8,arrowprops={'arrowstyle':'->','lw':.8},zorder=30)
def scale(ax,length):
 x0,x1=ax.get_xlim();y0,y1=ax.get_ylim();x=x0+.04*(x1-x0);y=y0+.045*(y1-y0);ax.plot([x,x+length*1000],[y,y],color='black',lw=1.7,zorder=20);ax.text(x+length*500,y+.03*(y1-y0),f'{length} km',ha='center',fontsize=7,bbox={'facecolor':'white','edgecolor':'none','pad':1},zorder=20)
def base(ax,extent):
 ax.set_facecolor(WATER);draw(ax,country,face='#e7e7e7');draw(ax,displayland,face=LAND,z=2)
 for _,g in water:draw(ax,g,face=WATER,z=3)
 for _,g in units:outline(ax,g,color='#8b8b8b',lw=.4,zorder=4)
 outline(ax,districtline,color='#245b78',lw=.75,ls='--',zorder=5);outline(ax,study,color='black',lw=1.05,zorder=6)
 # An opaque neutral mask only covers land outside SDUGA, without changing its perimeter.
 draw(ax,country.Difference(study),face='#e7e7e7',z=7)
 ax.set_xlim(extent[:2]);ax.set_ylim(extent[2:]);ax.set_aspect('equal')
 for axis in [ax.xaxis,ax.yaxis]:axis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x/1000:.0f}'));axis.set_major_locator(MaxNLocator(6))
 ax.tick_params(labelsize=7);ax.set_xlabel('Easting (km, UTM 30N)',fontsize=8);ax.set_ylabel('Northing (km)',fontsize=8);north(ax)
draw(a,national,face='#e7e7e7',edge='#777',lw=.6)
dg=district.Clone();dg.Transform(osr.CoordinateTransformation(target,geo));draw(a,dg,face='#b5cfde',edge='#245b78',lw=.7,z=3)
sg=study.Clone();sg.Transform(osr.CoordinateTransformation(target,geo));outline(a,sg,color='black',lw=.8,zorder=4)
x0,x1,y0,y1=national.GetEnvelope();a.set_xlim(x0-.3,x1+.3);a.set_ylim(y0-.6,y1+.2);a.set_aspect('equal')
a.xaxis.set_major_formatter(FuncFormatter(lambda x,p:f'{abs(x):g}°'+('W' if x<0 else 'E')));a.yaxis.set_major_formatter(FuncFormatter(lambda y,p:f'{abs(y):g}°N'));a.tick_params(labelsize=7);a.xaxis.set_major_locator(MaxNLocator(4));a.yaxis.set_major_locator(MaxNLocator(5))
for d,g in load('official_capitals',['name'],to=geo):
 if fold(d['name']) in ['abidjan','yamoussoukro']:
  x,y=g.GetX(),g.GetY();a.plot(x,y,'o',ms=2,color='black');dx,dy=(-1.8,-.25) if fold(d['name'])=='abidjan' else(-1,.3);a.annotate(d['name'],(x,y),(x+dx,y+dy),fontsize=6.5,path_effects=halo,arrowprops={'arrowstyle':'-','lw':.4})
a.text(-5.4,y0-.4,'Atlantic Ocean',color='#1f4e78',style='italic',ha='center',fontsize=7);north(a);a.set_title("(a) Côte d'Ivoire",loc='left',fontsize=9)
base(b,ub);positions=[]
for n,g in urban:
 i=ids[fold(n)];p=labelpoint(g);x,y=p.GetX(),p.GetY();dx,dy={3:(-500,700),7:(1000,0),9:(-1300,-1000)}.get(i,(0,0))
 if i in [7,9]:b.annotate('',(x,y),(x+dx,y+dy),arrowprops={'arrowstyle':'-','lw':.5},zorder=11)
 elif i==3:
  pt=ogr.CreateGeometryFromWkt(f'POINT ({x+dx} {y+dy})')
  if not g.Contains(pt):dx=dy=0
 b.scatter([x+dx],[y+dy],s=85,facecolors='white',edgecolors='#444',linewidths=.45,zorder=12);b.text(x+dx,y+dy,str(i),ha='center',va='center',fontsize=7,fontweight='bold',zorder=13);positions.append({'unit':n,'number':i,'x':x+dx,'y':y+dy,'uniform_marker_area_pt2':85})
scale(b,5);b.set_title('(b) Abidjan urban core',loc='left',fontsize=9)
b.text(.70,.025,'Atlantic Ocean',transform=b.transAxes,color='#1f4e78',style='italic',ha='center',fontsize=7,zorder=21)
base(c,sb);labels=[]
for n,g in units:
 if fold(n) in ids or g.GetArea()<1e6:continue
 p=labelpoint(g);x,y=p.GetX(),p.GetY()
 # Oghlwapo uses an interior anchor without a detached leader segment.
 dx,dy={'attoutou':(-5800,1400),'jacqueville':(3500,-1500)}.get(fold(n),(0,0))
 obj=c.annotate(n,(x,y),(x+dx,y+dy),ha='center',va='center',fontsize=7.4,path_effects=halo,zorder=10,arrowprops={'arrowstyle':'-','lw':.45,'color':'#555'} if dx or dy else None);labels.append(obj)
c.text(370000,585000,'Ébrié Lagoon',color='#1f4e78',style='italic',ha='center',fontsize=8,path_effects=halo,zorder=10)
c.add_patch(Rectangle((ub[0],ub[2]),ub[1]-ub[0],ub[3]-ub[2],fill=False,lw=.7,ls=':',zorder=15));c.text(ub[0],ub[3]+3500,'Detail (b)',fontsize=7,va='bottom',bbox={'facecolor':'white','alpha':.85,'edgecolor':'none','pad':1},zorder=16)
scale(c,20);c.set_title('(c) Greater Abidjan: SDUGA study area',loc='left',fontsize=9);c.text(.70,.025,'Atlantic Ocean',transform=c.transAxes,color='#1f4e78',style='italic',ha='center',fontsize=8,zorder=21)
handles=[Line2D([],[],color='black',lw=1,label='SDUGA study boundary'),Line2D([],[],color='#245b78',ls='--',lw=.8,label='Autonomous District of Abidjan'),Line2D([],[],color='#888',lw=.5,label='Local project boundaries'),Patch(facecolor=LAND,label='Land in study extent'),Patch(facecolor=WATER,label='Water / sea'),Patch(facecolor='#e7e7e7',label='Land outside study extent')]
fig.legend(handles=handles,loc='upper left',bbox_to_anchor=(.075,.23),fontsize=7.7,frameon=False,handlelength=2.2,labelspacing=.7)
fig.text(.53,.216,'Urban municipalities in panel (b)',fontsize=8,fontweight='bold')
for i,n in enumerate(urbanlist):fig.text(.53+(i//5)*.24,.193-(i%5)*.022,f'{i+1}  {n}',fontsize=7.8)
fig.text(.5,.025,'CNTIG / OCHA, CC BY 3.0 IGO. Water: © OpenStreetMap contributors, ODbL.\nLocal panels: WGS 84 / UTM 30N. National panel: WGS 84.',ha='center',fontsize=6.8)
fig.savefig(O/'study_area_shapefiles.pdf');fig.savefig(O/'study_area_shapefiles.png',dpi=300);plt.close(fig)
# Audit small water features southwest of Bingerville without asserting external verification.
bing=next(g for n,g in units if fold(n)=='bingerville');bx,by=labelpoint(bing).GetX(),labelpoint(bing).GetY();small=[]
for d,g in water:
 p=g.PointOnSurface();x,y=p.GetX(),p.GetY()
 if bx-15000<x<bx+3000 and by-17000<y<by+2000 and g.GetArea()<1e6:small.append({**d,'area_m2':g.GetArea(),'easting':x,'northing':y})
for role,items in inventory.items():
 for name,h in items.items():assert sha(Path(cfg[role]).parent/name)==h
audit={'purpose':'Display only, no source geometry or analytical domain altered','source_component_sha256':inventory,'study_area_km2_unchanged':study.GetArea()/1e6,'urban_number_positions':positions,'small_water_features_southwest_of_bingerville':small,'water_note':'Retained from mapped source, not ground-verified or removed as an artifact','oghlwapo_note':'Detached label leader removed, no unit dissolved','coast_note':'Neutral mask on land outside study extent, district boundary display clipped to study land. Study perimeter not moved to a different coast.'}
(O/'figure1_display_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'output':str(O),'small_water_features':len(small),'study_area_km2':study.GetArea()/1e6}))

