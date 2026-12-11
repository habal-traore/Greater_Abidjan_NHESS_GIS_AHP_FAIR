"""Exploratory spatial concordance; not final independent event validation.
Membership is fixed from author confirmations before reading model scores.
The road is one declared observation with total weight1 over8positions.
"""
from pathlib import Path
import json,csv,hashlib,math,sys,collections

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 plan=json.loads(local(cfg['plan']).read_text(encoding='utf-8'));author=json.loads(local(cfg['author_reviews']).read_text(encoding='utf-8'));hazard=json.loads(local(cfg['hazard_decisions']).read_text(encoding='utf-8'))
 sites=sorted(author['decisions'],key=lambda r:r['private_dossier_case_number']);assert [r['record_uid'] for r in sites]==plan['site_record_uids']
 assert all(r['flood_at_supplied_location_confirmed_by_author'] and r['verification_evidence_types'] for r in sites)
 group=next(r for r in hazard['observation_groups'] if r['group_id']==plan['road_group_id']);assert not group['positions_are_independent_events'];road_uids=group['record_uids'];assert len(road_uids)==8
 assert not set(road_uids)&set(plan['site_record_uids'])
 # Cohort membership above is independent of all model scores below.
 prior=json.loads(local(cfg['background_provenance']).read_text(encoding='utf-8'))
 for key in ['support_ledger','domain','flood_index']:assert hashlib.sha256(local(cfg[key]).read_bytes()).hexdigest()==prior['sha256'][key]
 assert hashlib.sha256(local(cfg['background_curve']).read_bytes()).hexdigest()==plan['expected_background_curve_sha256']
 ledger={r['record_uid']:r for r in json.loads(local(cfg['support_ledger']).read_text(encoding='utf-8'))}
 point_rows=[ledger[uid] for uid in plan['site_record_uids']];road_rows=[ledger[uid] for uid in road_uids]
 assert all(r['domain_state']=='included' for r in point_rows+road_rows)
 raw=list(csv.DictReader(local(cfg['background_curve']).open(encoding='utf-8',newline='')));assert raw[0]['threshold_inclusive']=='above_maximum'
 x=[float(r['fraction_domain_area_at_or_above']) for r in raw];thresholds=[float(r['threshold_inclusive']) for r in raw[1:]];index={t:i+1 for i,t in enumerate(thresholds)}
 assert x[0]==0 and x[-1]==1 and all(a<=b for a,b in zip(x,x[1:]))
 def curve(rows,weights):return [0.0]+[math.fsum(w for r,w in zip(rows,weights) if r['flood_index']>=t)/math.fsum(weights) for t in thresholds]
 def integral(y):return math.fsum((b-a)*(p+q)/2 for a,b,p,q in zip(x,x[1:],y,y[1:]))
 def rank(r):
  i=index[r['flood_index']];return 1-(x[i]+x[i-1])/2
 schemes=[('five_confirmed_sites',point_rows,[1.0]*5,5),('five_sites_one_road',point_rows+road_rows,[1.0]*5+[1/8]*8,6)]
 table=[];curves={};hist=[]
 for name,rows,weights,units in schemes:
  y=curve(rows,weights);value=integral(y);assert abs(value-math.fsum(rank(r)*w for r,w in zip(rows,weights))/math.fsum(weights))<1e-12
  assert math.fsum(weights)==units;curves[name]=y;table.append({'scheme':name,'supplied_positions':len(rows),'declared_spatial_support_units':units,'total_evidence_weight':math.fsum(weights),'presence_area_integral':value,'final_independent_validation':False})
  byclass=collections.Counter()
  for r,w in zip(rows,weights):byclass[r['flood_class']]+=w
  for cls in range(1,6):hist.append({'scheme':name,'diagnostic_class':cls,'evidence_weight':byclass[cls],'fraction_total_evidence_weight':byclass[cls]/units})
 out=local(cfg['public_output']);out.mkdir(parents=True,exist_ok=False)
 for filename,rows in [('author_site_concordance.csv',table),('author_site_class_summary.csv',hist)]:
  with (out/filename).open('w',encoding='utf-8',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 with (out/'author_site_concordance_curves.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.writer(f);w.writerow(['fraction_terrestrial_area']+list(curves));w.writerows(zip(x,*curves.values()))
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
 fig,ax=plt.subplots(figsize=(7,5.6));ax.plot(x,curves['five_confirmed_sites'],color='#0072B2',lw=2,label='Five author-confirmed point locations')
 ax.plot(x,curves['five_sites_one_road'],color='#D55E00',lw=2,ls='--',label='Five locations + one grouped road observation')
 ax.plot([0,1],[0,1],color='#999999',lw=1,ls=':',label='Area-proportional reference')
 ax.set(xlim=(0,1),ylim=(0,1),xlabel='Fraction of terrestrial domain at or above threshold',ylabel='Weighted fraction of location evidence at or above threshold',title='Exploratory concordance of author-confirmed locations');ax.grid(alpha=.2);ax.legend(loc='lower right',fontsize=8)
 fig.text(.5,.015,'Declared spatial units, not independent events; no verified absences or confidence interval.',ha='center',fontsize=8)
 fig.tight_layout(rect=(0,.04,1,1));fig.savefig(out/'author_site_concordance.png',dpi=180);fig.savefig(out/'author_site_concordance.pdf');plt.close(fig)
 report={'date':'2026-12-07','domain_cells':prior['domain_cells'],'schemes':table,'road_total_evidence_weight':1,'road_position_weight':1/8,'distinct_sampled_grid_cells':len({(r['row'],r['column']) for r in point_rows+road_rows}),'independent_event_count_established':False,'confidence_intervals_computed':False,'cohort_construction_uses_scores':False,'historical_curve_or_model_changed':False,'final_reviewer_validation_request_fulfilled':False,'limits':['Author-reported site evidence, not an externally audited event inventory.','Monthly/seasonal recurrence periods do not establish dated independent events.','Background includes all primary terrestrial cells, not verified dry observations.','Temporal mismatch with model inputs, reporting bias and unknown positional error remain.','Road1/8weights do not assert equal length or area coverage.'],'input_sha256':{k:hashlib.sha256(local(cfg[k]).read_bytes()).hexdigest() for k in ['plan','author_reviews','hazard_decisions','support_ledger','background_curve','background_provenance','domain','flood_index']}}
 (out/'author_site_concordance_provenance.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2));return report

if __name__=='__main__':run(sys.argv[1])
