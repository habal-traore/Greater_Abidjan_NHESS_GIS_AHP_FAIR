"""Draw the revised workflow and source-specific observation maps.

External local inputs only. No KDE, event-rate inference or model tuning.
Survey damage cells are aggregated into 2 km display bins for this map only.
"""
from pathlib import Path
import json,csv,hashlib,collections,math,argparse
import numpy as np
from osgeo import ogr,osr,gdal
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,FancyBboxPatch,FancyArrowPatch
from matplotlib.lines import Line2D
ogr.UseExceptions()
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,'ps.fonttype':42})

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def project_geometry(layer_path,target):
 d=ogr.Open(str(layer_path));lyr=d.GetLayer();sr=lyr.GetSpatialRef().Clone();sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);tr=osr.CoordinateTransformation(sr,target);out=[]
 for f in lyr:g=f.GetGeometryRef().Clone();g.Transform(tr);out.append(g)
 return out
def parts(g):
 if g.GetGeometryName()=='POLYGON':yield np.asarray(g.GetGeometryRef(0).GetPoints())[:,:2]
 else:
  for i in range(g.GetGeometryCount()):yield from parts(g.GetGeometryRef(i))
def display_bins(xy,size=2000):
 groups=collections.Counter((math.floor(x/size),math.floor(y/size)) for x,y in xy)
 return [((x+.5)*size,(y+.5)*size,n) for (x,y),n in sorted(groups.items())]

def workflow(out):
 from hierarchical_workflow import draw
 return draw(out)


def main(config,output):
 cfg=json.loads(Path(config).read_text(encoding='utf-8'));out=Path(output);out.mkdir(parents=True,exist_ok=True);target=osr.SpatialReference();target.ImportFromEPSG(32630);target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);wgs=osr.SpatialReference();wgs.ImportFromEPSG(4326);wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);tr=osr.CoordinateTransformation(wgs,target)
 boundary=project_geometry(cfg['study_boundary'],target);units=project_geometry(cfg['local_units'],target);water=project_geometry(cfg['water'],target)
 records=json.loads(Path(cfg['documentary_records']).read_text(encoding='utf-8'));dec=json.loads(Path(cfg['hazard_decisions']).read_text(encoding='utf-8'));assert sha(cfg['documentary_records'])==dec['expected_input_sha256'];decision={r['record_uid']:r['category'] for r in dec['decisions']};plan=json.loads(Path(cfg['author_plan']).read_text(encoding='utf-8'));selected=set(plan['site_record_uids'])|{k for k,v in decision.items() if v=='author_confirmed_flooded_road_segment_positions'};assert len(selected)==13
 floodcats={'author_confirmed_flooded_road_segment_positions','explicit_inundation_label_in_supplied_text','external_source_documented_flood_episode'};ledger=[];classified=[];excluded=collections.Counter()
 for r in records:
  uid=r['record_uid'];status=r['hazard_status'];cat=decision.get(uid,'');hazard=('flood' if status in ['flood_candidate','runoff_flood_candidate','coastal_flood_candidate'] or cat in floodcats or uid in selected else 'landslide' if status=='landslide_not_flood' or cat=='reported_mass_movement_impact' else None)
  if hazard is None:excluded[cat or status]+=1;continue
  if not r['geometry_valid'] or r.get('longitude') is None or r.get('latitude') is None:excluded['no_valid_geometry']+=1;continue
  x,y,_=tr.TransformPoint(float(r['longitude']),float(r['latitude']));pt=ogr.Geometry(ogr.wkbPoint);pt.AddPoint_2D(x,y);inside=any(g.Intersects(pt) for g in boundary);entry={'record_uid_PRIVATE':uid,'source':r['source'],'hazard':hazard,'in_study_boundary':inside,'exploratory_subset':uid in selected,'x_PRIVATE':x,'y_PRIVATE':y};ledger.append(entry)
  if inside:classified.append(entry)
 data=list(csv.DictReader(Path(cfg['survey_crossing']).open(encoding='utf-8-sig')));survey={};auditcohorts={};grid=gdal.Open(cfg['domain']);gt=grid.GetGeoTransform()
 for h,group,expected in [('flood','flood_all',74),('landslide','landslide_all',22)]:
  cohort=[r for r in data if r['group']==group];unique=list({(r['raster_row_PRIVATE'],r['raster_column_PRIVATE']):r for r in cohort}.values());assert len(unique)==expected
  xy=[(gt[0]+(int(r['raster_column_PRIVATE'])+.5)*gt[1],gt[3]+(int(r['raster_row_PRIVATE'])+.5)*gt[5]) for r in unique];bins=display_bins(xy);assert sum(v[2] for v in bins)==expected;survey[h]=bins;auditcohorts[h]={'respondents':len(cohort),'distinct_evaluation_cells':len(unique),'display_bins_2km':len(bins),'sum_cells_in_display_bins':sum(v[2] for v in bins)}
 fig,axes=plt.subplots(1,2,figsize=(7.1,4.8));fig.subplots_adjust(left=.08,right=.98,top=.77,bottom=.30,wspace=.25)
 ex=[g.GetEnvelope() for g in boundary];xmin=min(e[0] for e in ex);xmax=max(e[1] for e in ex);ymin=min(e[2] for e in ex);ymax=max(e[3] for e in ex);col={'CATNAT':'#0072B2','EMDAT':'#D55E00','CROWDSOURCING':'#8B4F9F'};markers={'CATNAT':'o','EMDAT':'s','CROWDSOURCING':'^'}
 for ax,h,title in zip(axes,['flood','landslide'],['(a) Flood-related observations','(b) Landslide-related observations']):
  for g in water:
   for p in parts(g):ax.add_patch(Polygon(p/1000,fc='#dceef2',ec='none',zorder=0))
  for g in units:
   for p in parts(g):ax.plot(p[:,0]/1000,p[:,1]/1000,color='.65',lw=.4,zorder=1)
  for g in boundary:
   for p in parts(g):ax.plot(p[:,0]/1000,p[:,1]/1000,color='.2',lw=.8,zorder=2)
  for source in col:
   for sel in [False,True]:
    rows=[r for r in classified if r['hazard']==h and r['source']==source and r['exploratory_subset']==sel]
    if rows:ax.scatter([r['x_PRIVATE']/1000 for r in rows],[r['y_PRIVATE']/1000 for r in rows],marker=markers[source],s=24 if sel else 19,facecolors=col[source] if sel else 'none',edgecolors=col[source],linewidths=.8,zorder=4 if sel else 3)
  bins=survey[h];ax.scatter([x/1000 for x,y,n in bins],[y/1000 for x,y,n in bins],s=[15+5*n for x,y,n in bins],marker='+',color='#00703C',linewidths=1.2,zorder=5)
  for label,lon,lat in [('Abidjan',-4.03,5.32),('Anyama',-4.05,5.49),('Grand-Bassam',-3.74,5.21)]:
   x,y,_=tr.TransformPoint(lon,lat);ax.annotate(label,(x/1000,y/1000),xytext=((-35,4) if label=='Grand-Bassam' else (4,4)),textcoords='offset points',fontsize=8,bbox={'fc':'white','alpha':.7,'ec':'none','pad':.4})
  count=collections.Counter(r['source'] for r in classified if r['hazard']==h);ax.set_title(title+'\n'+f"CATNAT: {count['CATNAT']} | EM-DAT: {count['EMDAT']}\nCrowd: {count['CROWDSOURCING']} | Survey: {auditcohorts[h]['distinct_evaluation_cells']} cells",fontsize=9);ax.set_xlim(xmin/1000-2,xmax/1000+2);ax.set_ylim(ymin/1000-2,ymax/1000+2);ax.set_aspect('equal');ax.set_ylabel('Northing (km)');ax.set_xlabel('Easting (km)');ax.grid(alpha=.12);ax.annotate('N',(.97,.92),xycoords='axes fraction',ha='center',fontsize=9);ax.annotate('',(.97,.90),(.97,.79),xycoords='axes fraction',arrowprops={'arrowstyle':'-|>','color':'black'});ax.plot([xmin/1000+5,xmin/1000+25],[ymin/1000+3]*2,'k-',lw=2);ax.text(xmin/1000+15,ymin/1000+4,'20 km',ha='center',fontsize=7)
 handles=[Line2D([],[],marker=markers[s],color=col[s],markerfacecolor='none',ls='',label={'CATNAT':'CATNAT-labelled layer','EMDAT':'EM-DAT-labelled layer','CROWDSOURCING':'Crowdsourcing'}[s]) for s in col];handles +=[Line2D([],[],marker='o',color='.2',ls='',label='Filled: exploratory flood subset'),Line2D([],[],marker='+',color='#00703C',ls='',label='Survey: 2 km display bins')];fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.09),ncol=2,fontsize=8,frameon=False)
 fig.suptitle('Observation locations by phenomenon and source',fontsize=12,y=.99);fig.text(.5,.008,'WGS 84 / UTM 30N. No kernel density or hazard-intensity classes.\nSurvey symbols aggregate evaluated cells for display; their size increases with the number of cells.\nSource geometry: project SDUGA units and lagoon layer; current administrative equivalence unverified.',ha='center',fontsize=7)
 for ext in ['pdf','png']:fig.savefig(out/f'observations_by_source.{ext}',dpi=300)
 plt.close(fig);workflow(out)
 with (out/'documentary_map_ledger_PRIVATE.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(ledger[0]));w.writeheader();w.writerows(ledger)
 audit={'date':'2026-12-11','documentary_input_records':len(records),'documentary_input_sources':dict(collections.Counter(r['source'] for r in records)),'documentary_plotted_counts':{h:dict(collections.Counter(r['source'] for r in classified if r['hazard']==h)) for h in ['flood','landslide']},'excluded_unclassified_or_invalid':dict(excluded),'classified_outside_study_boundary':sum(not r['in_study_boundary'] for r in ledger),'exploratory_flood_subset_record_uids_count':len(selected),'exploratory_flood_subset_plotted':sum(r['exploratory_subset'] for r in classified),'exploratory_supports':6,'road_positions_per_support':8,'survey':auditcohorts,'survey_display_bin_size_m':2000,'survey_original_coordinates_exported_in_figure':False,'model_and_cohort_membership_changed':False,'new_event_or_validation_points_added':0,'map_not_event_rate_or_hazard_intensity':True,'hazard_classification_rule':'Reuse existing reviewed status and crowdsourcing categories; rising water, threatened collapse and insufficient text are not assigned to a phenomenon by guesswork.','coordinate_role_caution':'Local database labels do not establish that catalogues supplied these site coordinates; documentary position/date support remains uncertain.','author_approval_and_source_rights_pending':True,'inputs_sha256':{k:sha(cfg[k]) for k in ['documentary_records','hazard_decisions','author_plan','survey_crossing']}}
 assert sum(sum(c.values()) for c in audit['documentary_plotted_counts'].values())+audit['classified_outside_study_boundary']+sum(excluded.values())==len(records)
 (out/'figure_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(audit,ensure_ascii=False,indent=2),flush=True);return audit

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--output',required=True);a=p.parse_args();main(a.config,a.output)



