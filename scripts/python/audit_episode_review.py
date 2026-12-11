"""Audit explicit documentary triage; never turn shared identifiers into events."""
from pathlib import Path
import json,csv,hashlib,collections,sys

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 raw_path=local(cfg['records']);data=raw_path.read_bytes();raw={r['record_uid']:r for r in json.loads(data)}
 decision=json.loads(local(cfg['decisions']).read_text(encoding='utf-8'))
 assert hashlib.sha256(data).hexdigest()==decision['expected_input_sha256']
 receipts={r['source_id']:r for r in json.loads(local(cfg['receipts']).read_text(encoding='utf-8'))}
 rows=decision['decisions'];assert len({r['record_uid'] for r in rows})==len(rows)
 for r in rows:
  assert r['record_uid'] in raw
  assert not r['admitted_to_final_validation'] and not r['raw_fields_overwritten']
  if r['checked_source_id']:assert receipts[r['checked_source_id']].get('status')==200
 groups=collections.defaultdict(list)
 for r in rows:
  if r['documentary_bundle']:groups[r['documentary_bundle']].append(r['record_uid'])
 ids=collections.defaultdict(list)
 for r in rows:
  rec=raw[r['record_uid']]
  if rec.get('source_event_id'):ids[rec['source_event_id']].append((rec['event_date'].get('normalised'),rec['event_end_date'].get('normalised')))
 conflicts={key:sorted(set(value)) for key,value in ids.items() if len(set(value))>1}
 report={'records_reviewed':len(rows),'review_status_counts':dict(collections.Counter(r['review_status'] for r in rows)),'documentary_bundle_record_counts':{k:len(v) for k,v in groups.items()},'local_shared_identifiers_with_multiple_date_intervals':conflicts,'new_independent_events_established':0,'final_validation_records_admitted':0,'baseline_curve_or_model_changed':False,'coordinates_or_source_dates_changed':False,'source_receipts_checked':sorted({r['checked_source_id'] for r in rows if r['checked_source_id']})}
 out=local(cfg['public_output']);out.mkdir(parents=True,exist_ok=False)
 with (out/'episode_record_review.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 (out/'episode_review_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps(report,indent=2));return report

if __name__=='__main__':run(sys.argv[1])
