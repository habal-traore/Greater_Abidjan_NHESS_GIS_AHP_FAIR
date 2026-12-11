"""Compare predeclared candidate-evidence weighting schemes with a fixed area background.
CLI: python compare_observation_weighting.py CONFIG.local.json
Exploratory presence-area integrals are not presence-absence predictive accuracy.
One declared road observation gets total weight1; its8positions each get1/8.
"""
from pathlib import Path
import json,csv,hashlib,sys

def run(config_path):
 import arcpy
 import numpy as np
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 ledger=json.loads(local(cfg['support_ledger']).read_text(encoding='utf-8'));byid={r['record_uid']:r for r in ledger}
 baseline=[r for r in ledger if r['source']=='CATNAT' and r['flood_candidate_after_subtype_screen'] and r['domain_state']=='included']
 decisions=json.loads(local(cfg['hazard_decisions']).read_text(encoding='utf-8'))
 group=next(g for g in decisions['observation_groups'] if g['group_id']==cfg['group_id']);road=[byid[uid] for uid in group['record_uids']]
 assert len(baseline)==9 and len(road)==8 and all(r['domain_state']=='included' for r in road)
 assert group['positions_are_independent_events'] is False
 domain=arcpy.Raster(str(local(cfg['domain'])));index=arcpy.Raster(str(local(cfg['flood_index'])))
 assert domain.spatialReference.factoryCode==index.spatialReference.factoryCode==32630
 assert (domain.width,domain.height)==(index.width,index.height)
 assert all(abs(a-b)<1e-8 for a,b in [(domain.extent.XMin,index.extent.XMin),(domain.extent.YMax,index.extent.YMax),(domain.meanCellWidth,index.meanCellWidth),(domain.meanCellHeight,index.meanCellHeight)])
 mask=arcpy.RasterToNumPyArray(domain)==1;image=arcpy.RasterToNumPyArray(index,nodata_to_value=-9999);values=image[mask]
 assert np.isfinite(values).all() and (values>=0).all() and (values<=1).all()
 distinct,counts=np.unique(values,return_counts=True);thresholds=distinct[::-1];x=np.r_[0,np.cumsum(counts[::-1])/len(values)]
 def scores(rows):
  result=np.array([image[r['row'],r['column']] for r in rows]);assert np.all(result==[r['flood_index'] for r in rows]);return result
 cat=scores(baseline);segment=scores(road);mixed=np.r_[cat,segment]
 def curve(s,w):return np.r_[0,np.array([np.sum(w[s>=t])/w.sum() for t in thresholds])]
 def rank(s):
  pos=np.searchsorted(distinct,s);assert np.all(distinct[pos]==s)
  return (np.r_[0,np.cumsum(counts)][pos]+0.5*counts[pos])/len(values)
 schemes=[('CATNAT_only',cat,np.ones(9),'CATNAT: 9 candidate notices','#0072B2','-'),('unit_balanced',mixed,np.r_[np.ones(9),np.full(8,1/8)],'9 notices + 1 road observation','#D55E00','-'),('naive_position_counting',mixed,np.ones(17),'Naive 17-position weighting (illustration)','#777777',':')]
 public=local(cfg['public_output']);public.mkdir(parents=True,exist_ok=False);table=[];curves={}
 for name,s,w,label,color,style in schemes:
  y=curve(s,w);integral=float(np.trapezoid(y,x));assert abs(integral-float(np.average(rank(s),weights=w)))<1e-10
  curves[name]=y;table.append({'scheme':name,'positions':len(s),'declared_source_record_or_spatial_units':9 if name=='CATNAT_only' else 10,'total_evidence_weight':float(w.sum()),'presence_area_integral':integral,'interpretation':'Exploratory candidate-evidence weighting comparison; not independent event count or predictive accuracy'})
 # Sensitivity to representing the road by any one of its supplied positions.
 lower=curve(np.r_[cat,segment.min()],np.ones(10));upper=curve(np.r_[cat,segment.max()],np.ones(10))
 bounds={'lower_integral':float(np.trapezoid(lower,x)),'upper_integral':float(np.trapezoid(upper,x)),'meaning':'Deterministic representation bounds from min/max of the8supplied positions; not confidence limits, uncertainty radii or complete road-footprint bounds.'}
 assert np.all(lower<=curves['unit_balanced']+1e-12) and np.all(curves['unit_balanced']<=upper+1e-12)
 with (public/'observation_weighting_comparison.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
 with (public/'observation_weighting_curves.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.writer(f);w.writerow(['fraction_domain_area','CATNAT_only','unit_balanced','naive_position_counting','road_representation_lower','road_representation_upper']);w.writerows(zip(x,curves['CATNAT_only'],curves['unit_balanced'],curves['naive_position_counting'],lower,upper))
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
 fig,ax=plt.subplots(figsize=(7,5.6));ax.fill_between(x,lower,upper,color='#D55E00',alpha=.12,label='Road-position representation bounds')
 for name,s,w,label,color,style in schemes:ax.plot(x,curves[name],color=color,ls=style,lw=2 if name!='naive_position_counting' else 1.5,label=label)
 ax.plot([0,1],[0,1],color='#999999',ls='--',lw=1)
 ax.set(xlim=(0,1),ylim=(0,1),xlabel='Fraction of terrestrial domain at or above threshold',ylabel='Weighted fraction of candidate evidence at or above threshold',title='Exploratory effect of observation-unit weighting')
 ax.legend(loc='lower right',fontsize=8);ax.grid(alpha=.2)
 fig.text(.5,.015,'Candidate records; no verified absences; representation band is not a confidence interval.',ha='center',fontsize=8)
 fig.tight_layout(rect=(0,.035,1,1));fig.savefig(public/'observation_weighting.png',dpi=180);fig.savefig(public/'observation_weighting.pdf');plt.close(fig)
 report={'domain_cells':int(len(values)),'baseline_source_notice_units':9,'author_confirmed_road_observations':1,'road_positions':8,'road_total_weight_in_balanced_scheme':1,'road_position_weight_in_balanced_scheme':0.125,'schemes':table,'road_representation_bounds':bounds,'baseline_or_model_parameters_changed':False,'confidence_intervals_computed':False,'final_reviewer_validation_request_fulfilled':False,'limits':['Source notices are not yet a fully reconciled set of independent events.','Equal1/8weights over supplied road positions do not assert equal length or area representation.','Background includes all terrestrial cells, not verified dry observations.','Reporting/location bias and temporal mismatch remain; no temporal forecast skill claimed.','Naive weighting is an illustrative diagnostic, not an adopted evaluation.'],'input_hashes':{k:hashlib.sha256(local(cfg[k]).read_bytes()).hexdigest() for k in ['support_ledger','hazard_decisions','domain','flood_index']}}
 (public/'observation_weighting_provenance.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
