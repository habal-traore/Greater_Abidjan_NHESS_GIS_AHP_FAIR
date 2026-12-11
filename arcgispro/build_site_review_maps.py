"""Neutral author-review maps. Outputs contain supplied locations and stay private.
No susceptibility raster, hazard score, event relocation or coordinate correction.
"""
from pathlib import Path
import json,csv,hashlib,sys,textwrap,collections,re

def run(config_path):
 import arcpy
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.collections import LineCollection
 from matplotlib.lines import Line2D
 from matplotlib.backends.backend_pdf import PdfPages
 import matplotlib.ticker as ticker
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 data=local(cfg['records']).read_bytes();assert hashlib.sha256(data).hexdigest()==cfg['expected_input_sha256'];raw={r['record_uid']:r for r in json.loads(data)}
 out=local(cfg['private_output']);out.mkdir(parents=True,exist_ok=False)
 public=local(cfg['public_output']);public.mkdir(parents=True,exist_ok=False)
 wgs=arcpy.SpatialReference(4326);utm=arcpy.SpatialReference(32630);half=cfg['frame_half_width_m'];assert half==1500;cases=[]
 for spec in cfg['cases']:
  r=raw[spec['record_uid']];point=arcpy.PointGeometry(arcpy.Point(r['longitude'],r['latitude']),wgs).projectAs(utm);x,y=point.firstPoint.X,point.firstPoint.Y
  frame=arcpy.Polygon(arcpy.Array([arcpy.Point(x-half,y-half),arcpy.Point(x+half,y-half),arcpy.Point(x+half,y+half),arcpy.Point(x-half,y+half),arcpy.Point(x-half,y-half)]),utm)
  cases.append({'spec':spec,'point':point,'x':x,'y':y,'frame':frame,'wgs_extent':frame.projectAs(wgs).extent,'roads':[],'pois':[]})
 units=[]
 with arcpy.da.SearchCursor(str(local(cfg['local_units'])),['SHAPENAME','SHAPE@']) as cur:
  for name,geom in cur:units.append((name,geom.projectAs(utm)))
 def overlaps(a,b):return not(a.XMax<b.XMin or a.XMin>b.XMax or a.YMax<b.YMin or a.YMin>b.YMax)
 def paths(geom):
  result=[]
  for part in geom:
   segment=[]
   for p in part:
    if p is None:
     if len(segment)>1:result.append(segment)
     segment=[]
    else:segment.append((p.X,p.Y))
   if len(segment)>1:result.append(segment)
  return result
 counts=[];fingerprints=[]
 for kind,key in [('roads','roads'),('pois','pois')]:
  source=local(cfg[key]);assert arcpy.Describe(str(source)).spatialReference.factoryCode==4326;n=0
  with arcpy.da.SearchCursor(str(source),['name','SHAPE@']) as cur:
   for name,geom in cur:
    n+=1
    if not geom or not geom.pointCount:continue
    candidates=[c for c in cases if overlaps(geom.extent,c['wgs_extent'])]
    if not candidates:continue
    projected=geom.projectAs(utm)
    for c in candidates:
     if projected.disjoint(c['frame']):continue
     if kind=='roads':c['roads'].extend(paths(projected))
     elif name:
      p=projected.firstPoint;c['pois'].append((c['point'].distanceTo(projected),name,p.X,p.Y))
  counts.append({'context_layer':kind,'features_examined':n})
 for key in ['local_units','roads','pois']:
  source=local(cfg[key])
  for suffix in ['.shp','.shx','.dbf','.prj','.cpg']:
   p=source.with_suffix(suffix)
   if p.exists():fingerprints.append({'layer':key,'component':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
 answers=[]
 with PdfPages(out/'Dossier_localisations_a_verifier.pdf') as pdf:
  for number,c in enumerate(cases,1):
   spec=c['spec'];uid=spec['record_uid'];fig=plt.figure(figsize=(8.27,11.69));fig.patch.set_facecolor('white')
   fig.text(.09,.955,f'Cas {number} / {len(cases)} — {uid}',fontsize=18,weight='bold')
   point_units=[name for name,geom in units if not geom.disjoint(c['point'])]
   fig.text(.09,.928,'Point fourni : '+', '.join(point_units)+' — document de travail privé',fontsize=11)
   context=re.sub(r'(?<=[A-Za-zÀ-ÿ])(?=\d)|(?<=\d)(?=[A-Za-zÀ-ÿ])',' ',spec['context']).replace('RivieraPalmeraie','Riviera Palmeraie')
   fig.text(.09,.896,'\n'.join(textwrap.wrap(context,94)),fontsize=9.5,va='top',linespacing=1.5)
   ax=fig.add_axes([.12,.315,.79,.53]);x,y=c['x'],c['y'];ax.set_facecolor('#fafafa')
   ax.add_collection(LineCollection(c['roads'],colors='#929292',linewidths=.55,zorder=1))
   for name,geom in units:
    if geom.disjoint(c['frame']):continue
    ax.add_collection(LineCollection(paths(geom),colors='#A65C00',linewidths=1,linestyles='--',zorder=2))
   used=set();pois=[]
   for distance,name,px,py in sorted(c['pois']):
    if name.casefold() in used:continue
    used.add(name.casefold());pois.append((name,px,py))
    if len(pois)==6:break
   for i,(name,px,py) in enumerate(pois):
    ax.plot(px,py,'s',ms=3,color='#555555',zorder=4)
    position=[(.03,.92),(.60,.92),(.03,.80),(.60,.80),(.03,.68),(.60,.68)][i]
    ax.annotate('\n'.join(textwrap.wrap(name[:50],25)),(px,py),xytext=position,textcoords='axes fraction',ha='left',va='top',fontsize=8,bbox=dict(facecolor='white',edgecolor='#bbbbbb',alpha=.95,pad=2),arrowprops=dict(arrowstyle='-',color='#555555',lw=.6),clip_on=True,zorder=5)
   ax.plot(x,y,marker='*',markersize=16,color='#0072B2',markeredgecolor='white',markeredgewidth=1,zorder=8)
   ax.set(xlim=(x-half,x+half),ylim=(y-half,y+half),aspect='equal',xlabel='Est — UTM 30N (m)',ylabel='Nord — UTM 30N (m)')
   ax.ticklabel_format(style='plain',useOffset=False);ax.xaxis.set_major_locator(ticker.MaxNLocator(4));ax.yaxis.set_major_locator(ticker.MaxNLocator(4));ax.tick_params(labelsize=8);ax.grid(alpha=.15)
   ax.annotate('N',xy=(.95,.96),xytext=(.95,.84),xycoords='axes fraction',ha='center',fontsize=10,arrowprops=dict(arrowstyle='->',color='black'))
   ax.plot([x-half*.85,x-half*.85+500],[y-half*.85,y-half*.85],color='black',lw=2,zorder=8);ax.text(x-half*.85+250,y-half*.85+half*.04,'500 m',ha='center',fontsize=8,bbox=dict(facecolor='white',edgecolor='none',alpha=.8),zorder=8)
   handles=[Line2D([],[],marker='*',color='#0072B2',ls='',ms=10,label='Point fourni, inchangé'),Line2D([],[],color='#929292',lw=1,label='Routes OSM'),Line2D([],[],color='#A65C00',ls='--',lw=1,label='Limites locales de communes')]
   fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.257),ncol=3,fontsize=8,frameon=False)
   fig.text(.09,.238,'À préciser pour ce cas',weight='bold',fontsize=11)
   lines=['1. Nom précis du lieu visé : ..........................................................','2. Coordonnée : eau observée ici / repère des environs / autre / incertain.','3. Date du sinistre et preuve disponible : ..........................................']
   fig.text(.09,.212,'\n'.join(lines),fontsize=9.5,va='top',linespacing=1.8)
   note='Fenêtre cartographique de 3 km × 3 km : cadrage de lecture, pas une emprise inondée ni une marge d’erreur. Les repères OSM servent à s’orienter et ne sont pas des sites de sinistre validés. Aucune valeur de susceptibilité n’est affichée.'
   fig.text(.09,.117,'\n'.join(textwrap.wrap(note,105)),fontsize=8.5,va='top',linespacing=1.4)
   fig.text(.09,.05,'Sources : coordonnées du projet ; communes locales ; © contributeurs OpenStreetMap (ODbL).\nCarte technique privée — 7 décembre 2026 — EPSG:32630.',fontsize=7.5,linespacing=1.5)
   pdf.savefig(fig);fig.savefig(out/f'cas_{number:02d}_{uid.replace(":","_")}.png',dpi=150);plt.close(fig)
   answers.append({'case_number':number,'record_uid':uid,'precise_site':'','coordinate_role':'','event_date':'','evidence_reference':'','author_notes':''})
 with (out/'Fiche_reponses_localisations.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(answers[0]));w.writeheader();w.writerows(answers)
 report={'date':'2026-12-07','cases':len(cases),'private_map_pages':len(cases),'hazard_raster_or_scores_read':False,'point_coordinates_changed':False,'new_event_geometry_created':False,'final_validation_points_admitted':0,'frame_width_m':2*half,'frame_is_error_radius_or_flood_footprint':False,'map_outputs_private':True,'context_layers':counts,'source_components':fingerprints,'input_records_sha256':hashlib.sha256(data).hexdigest()}
 (public/'site_review_map_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k!='source_components'},indent=2));return report

if __name__=='__main__':run(sys.argv[1])
