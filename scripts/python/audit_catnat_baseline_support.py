"""Audit the documentary support of the historical nine-notice diagnostic."""
from pathlib import Path
import json,csv,hashlib,collections,sys

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 registry_path=local(cfg['historical_registry']);decision_path=local(cfg['decisions']);receipt_path=local(cfg['receipts'])
 registry=list(csv.DictReader(registry_path.open(encoding='utf-8',newline='')))
 baseline={r['record_uid'] for r in registry if r['source']=='CATNAT' and r['primary_domain_state']=='included' and r['flood_candidate_for_date_link_review']=='True'}
 rows=json.loads(decision_path.read_text(encoding='utf-8'))['decisions'];receipts={r['source_id']:r for r in json.loads(receipt_path.read_text(encoding='utf-8'))}
 assert len(rows)==len(baseline)==9 and {r['record_uid'] for r in rows}==baseline
 for r in rows:
  assert not r['final_independent_validation_admitted'] and not r['baseline_curve_or_original_point_changed']
  if r['new_corroborating_source_id']:assert receipts[r['new_corroborating_source_id']].get('status')==200
 out=local(cfg['public_output']);out.mkdir(parents=True,exist_ok=False)
 with (out/'catnat_baseline_support_review.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 report={'historical_diagnostic_notices_reviewed':len(rows),'review_status_counts':dict(collections.Counter(r['review_status'] for r in rows)),'new_sources_archived':len(receipts),'new_final_independent_validation_points':0,'raw_points_or_dates_rewritten':0,'historical_curve_recomputed_or_replaced':False,'verified_flood_absences_created':0,'scope':'Regional documentary corroboration and point-scale spatial validation are distinct. These nine notices remain historical diagnostic inputs, not an independently validated cohort.','input_sha256':{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in [('historical_registry',registry_path),('decisions',decision_path),('receipts',receipt_path)]}}
 (out/'catnat_baseline_support_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2));return report

if __name__=='__main__':run(sys.argv[1])
