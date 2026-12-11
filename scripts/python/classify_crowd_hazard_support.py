"""Apply explicit blinded documentary classifications to an immutable inventory snapshot.
CLI: python classify_crowd_hazard_support.py CONFIG.local.json
Textual labels, source-confirmed episode dates and verified evaluation points are
different fields. Unknowns and other impacts are never treated as flood absences.
"""
from pathlib import Path
import json,csv,hashlib,collections,sys

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 source=local(cfg['records']);rules=json.loads(local(cfg['decisions']).read_text(encoding='utf-8'))
 assert hashlib.sha256(source.read_bytes()).hexdigest()==rules['expected_input_sha256'],'Source snapshot changed; recheck OID-to-record decisions'
 records=[r for r in json.loads(source.read_text(encoding='utf-8')) if r['source']=='CROWDSOURCING'];index={r['record_uid']:r for r in records}
 decisions=rules['decisions'];assert len({r['record_uid'] for r in decisions})==len(decisions) and {r['record_uid'] for r in decisions}==set(index)
 dates=json.loads(local(cfg['chronology_ledger']).read_text(encoding='utf-8'));dates={r['record_uid']:r for r in dates}
 out=local(cfg['public_output']);out.mkdir(parents=True,exist_ok=False)
 rows=[]
 for decision in decisions:
  uid=decision['record_uid'];chronology=dates[uid]
  rows.append({'record_uid':uid,'evidence_category':decision['category'],'basis':decision['basis'],'description_date_candidates':';'.join(chronology['description_date_candidates']),'raw_date_status':chronology['raw_date_status'],'reviewed_source_episode_date':decision.get('reviewed_source_episode_date',''),'source_date_evidence_url':decision.get('source_date_evidence_url',''),'review_flags':decision.get('flags',''),'positive_evaluation_point_admitted':False,'verified_flood_absence':False})
 with (out/'crowd_hazard_support_review.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 counts=dict(collections.Counter(r['evidence_category'] for r in rows))
 report={'records':len(rows),'evidence_category_counts':counts,'explicit_inundation_labels_with_one_description_date':sum(r['evidence_category']=='explicit_inundation_label_in_supplied_text' and len(dates[r['record_uid']]['description_date_candidates'])==1 for r in rows),'records_with_separately_reviewed_source_episode_date':sum(bool(r['reviewed_source_episode_date']) for r in rows),'new_positive_evaluation_points':0,'verified_absences_created':0,'raw_attributes_changed':0,'source_snapshot_sha256':rules['expected_input_sha256'],'model_scores_used':False,'status':'Documentary evidence classification, not a validated event inventory. Crue/rising water is not automatically inundation outside the channel. Reported road water is not automatically an extent.','limitations':['A literal flood label does not verify its location, date, independence or physical mechanism.','A common photo or source may cover multiple positions; do not assume event independence.','Structural collapse, threatened collapse and unknown labels are not negative flood observations.','A source-confirmed episode date does not verify the point coordinates.']}
 groups=rules.get('observation_groups',[])
 assert all(set(g['record_uids']).issubset(index) for g in groups)
 report['author_confirmed_observation_groups']=len(groups)
 report['position_records_in_author_confirmed_groups']=len({uid for g in groups for uid in g['record_uids']})
 report['observation_unit_note']='Eight Rue Princesse positions represent one author-confirmed flooded road segment; no claim of eight independent events or pixel-scale positional accuracy.'
 (out/'crowd_hazard_support_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
