"""Summarise fixed susceptibility classes by supplied local-unit polygons.

No AHP fitting, input resampling, risk combination or population estimation.
Run with --config an external local JSON manifest, --output an external folder.
"""
from pathlib import Path
import argparse,json,hashlib,csv,math,unicodedata
import numpy as np
from osgeo import gdal,ogr,osr
gdal.UseExceptions();ogr.UseExceptions()

def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

def main(config,output):
 cfg=json.loads(Path(config).read_text(encoding='utf-8'));out=Path(output);out.mkdir(parents=True,exist_ok=True)
 ds=gdal.Open(cfg['domain']);gt=ds.GetGeoTransform();crs=ds.GetProjection();ny,nx=ds.RasterYSize,ds.RasterXSize;domain=ds.ReadAsArray()==1;assert not gt[2] and not gt[4];area=abs(gt[1]*gt[5])/1e6
 target=osr.SpatialReference();target.ImportFromWkt(crs);target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
 source=ogr.Open(cfg['local_units']);layer=source.GetLayer();sr=layer.GetSpatialRef().Clone();sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);transform=osr.CoordinateTransformation(sr,target)
 claims=np.zeros((ny,nx),dtype=np.uint8);zones=np.zeros((ny,nx),dtype=np.uint16);units=[];invalid=[]
 for feat in layer:
  geom=feat.GetGeometryRef().Clone();geom.Transform(transform);uid=len(units)+1;name=feat.GetField(cfg.get('name_field','SHAPENAME'))
  if not geom.IsValid():invalid.append(name)
  xmin,xmax,ymin,ymax=geom.GetEnvelope();x0=max(0,int(math.floor((xmin-gt[0])/gt[1]))-1);x1=min(nx,int(math.ceil((xmax-gt[0])/gt[1]))+1);y0=max(0,int(math.floor((ymax-gt[3])/gt[5]))-1);y1=min(ny,int(math.ceil((ymin-gt[3])/gt[5]))+1)
  units.append({'unit_id':uid,'source_fid':feat.GetFID(),'source_name':name,'display_name':{'Adjame':'Adjamé','Attecoube':'Attécoubé','Port-bouët':'Port-Bouët'}.get(name,name)})
  if x0>=x1 or y0>=y1:continue
  mem=ogr.GetDriverByName('Memory').CreateDataSource('');lyr=mem.CreateLayer('unit',target,ogr.wkbUnknown);f=ogr.Feature(lyr.GetLayerDefn());f.SetGeometry(geom);lyr.CreateFeature(f)
  tile=gdal.GetDriverByName('MEM').Create('',x1-x0,y1-y0,1,gdal.GDT_Byte);tile.SetGeoTransform((gt[0]+x0*gt[1],gt[1],0,gt[3]+y0*gt[5],0,gt[5]));tile.SetProjection(crs);tile.GetRasterBand(1).Fill(0);gdal.RasterizeLayer(tile,[1],lyr,burn_values=[1],options=['ALL_TOUCHED=FALSE']);mask=tile.ReadAsArray()==1
  claims[y0:y1,x0:x1]+=mask;view=zones[y0:y1,x0:x1];view[mask]=uid
 assert not invalid,('Invalid source geometries; no silent repair',invalid)
 unique=domain&(claims==1);unassigned=domain&(claims==0);ambiguous=domain&(claims>1);n=int(domain.sum());assert n==cfg.get('expected_domain_cells',22496001),n
 # Membership is assessed independently per polygon, so overlaps are not silently
 # resolved by feature order. Ambiguous cells are excluded and reported separately.
 summary=[];checks={};models={}
 for hazard in ['flood','landslide']:
  r=gdal.Open(cfg[hazard]);assert r.GetGeoTransform()==gt and r.RasterXSize==nx and r.RasterYSize==ny;rs=osr.SpatialReference();rs.ImportFromWkt(r.GetProjection());assert rs.IsSame(target);a=r.ReadAsArray();assert np.isin(a[domain],[1,2,3,4,5]).all()
  totals=np.bincount(a[domain],minlength=6)[1:6].astype(np.int64);reconciled=np.zeros(5,dtype=np.int64)
  for u in units:
   m=unique&(zones==u['unit_id']);counts=np.bincount(a[m],minlength=6)[1:6].astype(np.int64);den=int(counts.sum());reconciled+=counts;record=dict(u,hazard=hazard,included_cells=den,included_km2=den*area,upper_cells=int(counts[3:].sum()),upper_km2=float(counts[3:].sum()*area),upper_percent=float(counts[3:].sum()/den*100) if den else None)
   for k,v in enumerate(counts,1):record.update({f'class_{k}_cells':int(v),f'class_{k}_km2':float(v*area),f'class_{k}_percent':float(v/den*100) if den else None})
   if den:assert abs(sum(record[f'class_{k}_percent'] for k in range(1,6))-100)<1e-10
   summary.append(record)
  residual={key:np.bincount(a[mask],minlength=6)[1:6].astype(np.int64) for key,mask in [('unassigned',unassigned),('ambiguous',ambiguous)]};combined=reconciled+sum(residual.values());assert np.array_equal(combined,totals)
  checks[hazard]={'global_class_cells':totals.tolist(),'unique_assignment_class_cells':reconciled.tolist(),'unassigned_class_cells':residual['unassigned'].tolist(),'ambiguous_class_cells':residual['ambiguous'].tolist(),'classwise_conservation_passed':True,'global_upper_area_km2':float(totals[3:].sum()*area)};models[hazard]=sha(cfg[hazard])
 fields=list(summary[0])
 with (out/'communal_class_summary.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(summary)
 audit={'date':'2026-12-11','unit_count':len(units),'unit_source':'Supplied Communes_SDUGA.shp; local project units, not certified current municipal boundaries','name_field':cfg.get('name_field','SHAPENAME'),'name_display_changes':{'Adjame':'Adjamé','Attecoube':'Attécoubé','Port-bouët':'Port-Bouët'},'grid_shape':[ny,nx],'grid_transform':gt,'cell_area_km2':area,'domain_cells':n,'domain_area_km2':n*area,'uniquely_assigned_cells':int(unique.sum()),'unassigned_cells':int(unassigned.sum()),'overlap_ambiguous_cells':int(ambiguous.sum()),'denominator':'For each unit, only primary-domain cell centres contained in exactly one supplied polygon; excluded water/missing criteria are not low scores. Unassigned and overlapping cells excluded from unit bars and separately reconciled.','rasterization':'GDAL polygon interior/cell-centre convention, ALL_TOUCHED=FALSE; projected to original EPSG:32630; fixed grid and class rasters not resampled','source_hashes':{'domain':sha(cfg['domain']),'models':models,'vector_components':{p.suffix:sha(p) for p in Path(cfg['local_units']).parent.glob(Path(cfg['local_units']).stem+'.*') if p.suffix.lower() in ['.shp','.shx','.dbf','.prj','.cpg']}},'checks':checks,'interpretation':'Area composition, not risk, affected people, administrative performance, event probability or model validation. The two hazards are not summed.','restricted_geometry_redistributed':False,'author_scientific_approval_pending':True}
 (out/'communal_comparison_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8');(out/'unit_name_correspondence.json').write_text(json.dumps(units,ensure_ascii=False,indent=2),encoding='utf-8')
 plot(summary,out)
 print(json.dumps({k:audit[k] for k in ['unit_count','domain_area_km2','uniquely_assigned_cells','unassigned_cells','overlap_ambiguous_cells','checks']},indent=2),flush=True)
 return audit

def plot(rows,out,palette_colors=None):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.ticker import MultipleLocator
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42,'ps.fonttype':42})
 colours=palette_colors or [plt.get_cmap('cividis_r')(x) for x in [.05,.275,.5,.725,.95]];hatches=['','///','...','\\\\','xx'];labels=['[0, 0.2)','[0.2, 0.4)','[0.4, 0.6)','[0.6, 0.8)','[0.8, 1]']
 for hazard,title in [('flood','Flood susceptibility'),('landslide','Landslide susceptibility')]:
  data=sorted([r for r in rows if r['hazard']==hazard],key=lambda r:''.join(c for c in unicodedata.normalize('NFKD',r['display_name']).lower() if not unicodedata.combining(c)));fig,ax=plt.subplots(figsize=(7.1,7.0));fig.subplots_adjust(left=.20,right=.79,top=.88,bottom=.25);y=np.arange(len(data));left=np.zeros(len(data))
  for k in range(1,6):
   values=np.array([r[f'class_{k}_percent'] or 0 for r in data]);ax.barh(y,values,left=left,height=.76,label=labels[k-1],color=colours[k-1],edgecolor='#333333',linewidth=.25,hatch=hatches[k-1]);left+=values
  ax.set_yticks(y,[r['display_name'] for r in data]);ax.invert_yaxis();ax.set_xlim(0,100);ax.xaxis.set_major_locator(MultipleLocator(20));ax.set_xlabel('Share of included terrestrial area within each unit (%)');ax.set_axisbelow(True);ax.grid(axis='x',alpha=.2);ax.tick_params(axis='y',length=0,labelsize=9);ax.spines[['top','right']].set_visible(False)
  ax.text(1.02,1.015,'Index '+r'$\geq 0.6$'+'\nkm²     (%)',transform=ax.transAxes,ha='left',va='bottom',fontsize=8)
  for i,r in enumerate(data):
   pct=r['upper_percent'];s=f"{r['upper_km2']:.3f} ({pct:.3f})" if pct is not None else 'No included cells';ax.text(102,i,s,ha='left',va='center',fontsize=7.6,clip_on=False)
  fig.suptitle(title+' by supplied local unit',fontsize=12,y=.98);fig.text(.5,.94,'Common alphabetical order • fixed reference index intervals',ha='center',fontsize=8.5)
  fig.legend(*ax.get_legend_handles_labels(),loc='lower center',bbox_to_anchor=(.5,.085),ncol=3,fontsize=8,title='Relative index intervals (not event probabilities)',title_fontsize=8,frameon=False)
  fig.text(.5,.016,'Source units: Communes_SDUGA.shp; boundaries not certified as current municipalities.\nDenominator: included terrestrial cells uniquely assigned to each polygon; water and missing data excluded.\nArea composition only; neither a population-exposure nor a combined-risk ranking.',ha='center',fontsize=7)
  for ext in ['pdf','png']:fig.savefig(out/f'communal_{hazard}_susceptibility.{ext}',dpi=300)
  plt.close(fig)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',required=True);p.add_argument('--output',required=True);a=p.parse_args();main(a.config,a.output)

