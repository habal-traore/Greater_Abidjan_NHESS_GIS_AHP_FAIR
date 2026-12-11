"""Build blinded documentary dependency groups; groups are not unique events.

CLI: python build_reconciliation.py CONFIG.local.json
Uses source records and the private support ledger. Does not read model scores.
Shared identifiers, shared reports and overlapping cross-source date intervals
flag dependence for review. No automatic event merge or evaluation admission.
"""
from pathlib import Path
import json,csv,re,calendar,datetime as dt,itertools,collections,sys,hashlib

def interval(record):
 def bounds(value):
  if not value:return None
  bits=[int(x) for x in value.split('-')]
  y=bits[0]
  if len(bits)==1:return dt.date(y,1,1),dt.date(y,12,31)
  m=bits[1]
  if len(bits)==2:return dt.date(y,m,1),dt.date(y,m,calendar.monthrange(y,m)[1])
  return dt.date(*bits),dt.date(*bits)
 if record.get('end_before_start'):return None
 a=bounds(record.get('event_date',{}).get('normalised'))
 if not a:return None
 b=bounds(record.get('event_end_date',{}).get('normalised'))
 return (a[0],b[1] if b else a[1])

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def path(key):
  p=Path(cfg[key]);return p if p.is_absolute() else (cp.parent/p).resolve()
 records=json.loads(path('records').read_text(encoding='utf-8'))
 # Extract selection/support only: deliberately discard index and class fields.
 ledger=json.loads(path('support_ledger').read_text(encoding='utf-8'))
 ids={x['record_uid'] for x in ledger if x['flood_candidate_after_subtype_screen'] and x['domain_state']=='included'}
 rows=sorted((r for r in records if r['record_uid'] in ids),key=lambda r:r['record_uid'])
 source_checks=json.loads(path('source_checks').read_text(encoding='utf-8'))
 checked={uid:check for check in source_checks['checks'] for uid in check['records']}
 out=path('public_output');private=path('private_output')
 out.mkdir(parents=True,exist_ok=False);private.mkdir(parents=True,exist_ok=False)
 def urls(r):return set(re.findall(r'https?://[^\s<>]+',str(r['raw_attributes'].get('article') or '')))
 parent={r['record_uid']:r['record_uid'] for r in rows}
 def find(x):
  while parent[x]!=x:x=parent[x]
  return x
 edges=[]
 for a,b in itertools.combinations(rows,2):
  reasons=[];ai=a.get('source_event_id');bi=b.get('source_event_id')
  if a['source']==b['source'] and ai and ai==bi:reasons.append('same_raw_source_event_id')
  if urls(a)&urls(b):reasons.append('same_report_url')
  da,db=interval(a),interval(b)
  if a['source']!=b['source'] and da and db and max(da[0],db[0])<=min(da[1],db[1]):reasons.append('overlapping_cross_source_date_intervals')
  if reasons:
   parent[find(b['record_uid'])]=find(a['record_uid'])
   edges.append({'record_a':a['record_uid'],'record_b':b['record_uid'],'reasons':reasons})
 groups=collections.defaultdict(list)
 for r in rows:groups[find(r['record_uid'])].append(r)
 table=[];group_summary=[]
 for i,members in enumerate(sorted(groups.values(),key=lambda g:min(x['record_uid'] for x in g)),1):
  gid=f'DEP{i:02d}';eids={x['source_event_id'] for x in members if x.get('source_event_id')}
  spans=[interval(x) for x in members if interval(x)]
  group_summary.append({'dependency_group':gid,'records':len(members),'sources':';'.join(sorted({x['source'] for x in members})),'raw_event_ids':len(eids),'earliest_raw_date':str(min(x[0] for x in spans)) if spans else '', 'latest_raw_date':str(max(x[1] for x in spans)) if spans else '', 'meaning':'Dependence review group, not a confirmed single event'})
  for r in members:
   check=checked.get(r['record_uid'],{})
   table.append({'record_uid':r['record_uid'],'dependency_group':gid,'source':r['source'],'raw_event_id':r.get('source_event_id'),'raw_start':r['event_date'].get('normalised'),'raw_end':r['event_end_date'].get('normalised'),'source_check':check.get('check_id','not_reviewed_this_pass'),'source_review_state':check.get('action','source_review_pending'),'site_match':'author_verified_location; record-to-specific-site linkage not independently established','evaluation_approved':False})
 (private/'reconciliation_ledger_PRIVATE.json').write_text(json.dumps(table,indent=2),encoding='utf-8')
 (private/'dependency_edges_PRIVATE.json').write_text(json.dumps(edges,indent=2),encoding='utf-8')
 with (out/'dependency_group_summary.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(group_summary[0]));w.writeheader();w.writerows(group_summary)
 report={'candidate_records_in_domain':len(rows),'dependency_review_groups':len(groups),'groups_are_unique_events':False,'dependency_edges':len(edges),'records_with_explicit_source_checks':sum(x['record_uid'] in checked for x in rows),'source_action_counts':dict(collections.Counter(x['source_review_state'] for x in table)),'approved_for_ROC':0,'model_scores_used_for_reconciliation':False,'automatic_event_merges':0,'input_records_sha256':hashlib.sha256(path('records').read_bytes()).hexdigest(),'limitations':['Group linkage is transitive and deliberately conservative; an identifier spanning disjoint dates is not repaired automatically.','Shared dates do not prove one event; shared coordinates do not prove duplicate observations.','Sources checked here do not establish quantitative point positioning uncertainty.','No performance metric is computed from unresolved records.']}
 (out/'reconciliation_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
