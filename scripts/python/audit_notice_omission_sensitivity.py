"""Deterministic leave-one-notice-out sensitivity, not inferential jackknife.
Uses the frozen background curve and historical nine-notice membership. No
record is selected for final evaluation based on its influence or model rank.
"""
from pathlib import Path
import json,csv,hashlib,math,sys

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 ledger_path=local(cfg['support_ledger']);curve_path=local(cfg['historical_curve']);review_path=local(cfg['notice_review'])
 ledger=json.loads(ledger_path.read_text(encoding='utf-8'));baseline=[r for r in ledger if r['source']=='CATNAT' and r['flood_candidate_after_subtype_screen'] and r['domain_state']=='included'];baseline.sort(key=lambda r:int(r['record_uid'].split(':')[1]))
 review=json.loads(review_path.read_text(encoding='utf-8'))['decisions'];assert {r['record_uid'] for r in baseline}=={r['record_uid'] for r in review} and len(baseline)==9
 raw=list(csv.DictReader(curve_path.open(encoding='utf-8',newline='')));assert raw[0]['threshold_inclusive']=='above_maximum'
 x=[float(r['fraction_domain_area_at_or_above']) for r in raw];thresholds=[float(r['threshold_inclusive']) for r in raw[1:]]
 assert x[0]==0 and x[-1]==1 and all(a<=b for a,b in zip(x,x[1:])) and all(a>b for a,b in zip(thresholds,thresholds[1:]))
 scores=[r['flood_index'] for r in baseline];indicators=[[0]+[int(score>=t) for t in thresholds] for score in scores]
 counts=[sum(values) for values in zip(*indicators)];y=[n/9 for n in counts]
 assert all(abs(a-float(r['fraction_candidate_records_at_or_above']))<1e-12 for a,r in zip(y,raw))
 def integral(v):return math.fsum((b-a)*(p+q)/2 for a,b,p,q in zip(x,x[1:],v,v[1:]))
 initial=integral(y);assert abs(initial-0.6967545649063978)<1e-10
 rows=[];curves=[]
 for r,indicator in zip(baseline,indicators):
  omitted=[(n-i)/8 for n,i in zip(counts,indicator)];value=integral(omitted);single=integral(indicator)
  assert abs(value-(9*initial-single)/8)<1e-12
  curves.append(omitted);rows.append({'omitted_record_uid':r['record_uid'],'notices_remaining':8,'presence_area_integral':value,'change_from_historical_baseline':value-initial,'selection_for_final_evaluation_changed':False})
 assert abs(math.fsum(r['presence_area_integral'] for r in rows)/9-initial)<1e-12
 out=local(cfg['public_output']);out.mkdir(parents=True,exist_ok=False)
 with (out/'notice_omission_sensitivity.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 with (out/'notice_omission_curves.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.writer(f);w.writerow(['fraction_domain_area','historical_baseline']+['omit_'+r['record_uid'] for r in baseline]);w.writerows(zip(x,y,*curves))
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
 fig,ax=plt.subplots(figsize=(7,5.1));positions=list(range(9))
 ax.scatter([r['presence_area_integral'] for r in rows],positions,color='#0072B2',s=45,zorder=3)
 ax.axvline(initial,color='#D55E00',ls='--',lw=1.5,label=f'Historical baseline: {initial:.4f}')
 ax.set_yticks(positions,[r['omitted_record_uid'] for r in rows]);ax.invert_yaxis();ax.set(xlabel='Presence–area integral after omitting the named notice',ylabel='Omitted candidate notice',title='Exploratory sensitivity to individual CATNAT notices')
 ax.grid(axis='x',alpha=.25);ax.legend(loc='lower right',fontsize=8)
 fig.text(.5,.015,'Deterministic sensitivity; no confidence interval, accuracy claim or point selection.',ha='center',fontsize=8)
 fig.tight_layout(rect=(0,.035,1,1));fig.savefig(out/'notice_omission_sensitivity.png',dpi=180);fig.savefig(out/'notice_omission_sensitivity.pdf');plt.close(fig)
 report={'historical_baseline_integral':initial,'historical_candidate_notices':9,'omission_variants':9,'notices_per_variant':8,'minimum_omission_integral':min(r['presence_area_integral'] for r in rows),'maximum_omission_integral':max(r['presence_area_integral'] for r in rows),'maximum_absolute_change':max(abs(r['change_from_historical_baseline']) for r in rows),'confidence_interval_or_sampling_uncertainty_computed':False,'independent_event_count_established':False,'historical_curve_or_model_changed':False,'final_evaluation_points_selected_from_scores':False,'scope':'Every historical candidate notice is omitted once, preserving fixed terrestrial area background. Notice-level sensitivity is not event-level inference or independent validation. No variant is adopted as a better model.','input_sha256':{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in [('support_ledger',ledger_path),('historical_curve',curve_path),('notice_review',review_path)]}}
 (out/'notice_omission_provenance.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2));return report

if __name__=='__main__':run(sys.argv[1])
