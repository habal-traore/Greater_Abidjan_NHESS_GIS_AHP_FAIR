"""Consolidate existing review decisions, without score-based selection.
The spatial-use category permits the already computed exploratory road audit;
it is never equivalent to admission into final independent validation.
"""
from pathlib import Path
import json,csv,hashlib,collections,sys

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(s):
  p=Path(s);return p if p.is_absolute() else (cp.parent/p).resolve()
 paths={k:local(cfg[k]) for k in ['registry','hazard_decisions','episode_decisions','bagnon_support']}
 author={}
 if cfg.get('author_point_reviews'):
  paths['author_point_reviews']=local(cfg['author_point_reviews']);review=json.loads(paths['author_point_reviews'].read_text(encoding='utf-8'))
  assert review['expected_documentary_snapshot_sha256']==json.loads(paths['hazard_decisions'].read_text(encoding='utf-8'))['expected_input_sha256']
  author={r['record_uid']:r for r in review['decisions']};assert len(author)==len(review['decisions'])
 registry=list(csv.DictReader(paths['registry'].open(encoding='utf-8',newline='')))
 hazard=json.loads(paths['hazard_decisions'].read_text(encoding='utf-8'));episodes={r['record_uid']:r for r in json.loads(paths['episode_decisions'].read_text(encoding='utf-8'))['decisions']};bagnon=json.loads(paths['bagnon_support'].read_text(encoding='utf-8'))
 categories={r['record_uid']:r['category'] for r in hazard['decisions']};groups={uid:g['group_id'] for g in hazard['observation_groups'] for uid in g['record_uids']}
 assert len(registry)==len({r['record_uid'] for r in registry})==129
 other_hazard={'threatened_structural_collapse','reported_structural_collapse_without_flood_mechanism','reported_mass_movement_impact'}
 rows=[]
 for r in registry:
  uid=r['record_uid'];episode=episodes.get(uid,{});category=categories.get(uid,'');group=groups.get(uid,'');tier='incertain';reason='Site/date/hazard or episode dependence remains unresolved';action='Review documentary site and date support before any final admission';spatial_use=False
  if uid==bagnon['record_uid']:
   tier='documentaire_seulement';reason='Author confirms market landmark represents flooded surroundings, not water verified at the coordinate';action='Retain contextual locality evidence; exact footprint needed for finer support'
  elif r['primary_domain_state']!='included':
   tier='documentaire_seulement';reason='Not sampled as an included cell of the fixed primary terrestrial domain';action='Retain source record; do not move point or score excluded cells'
  elif group:
   tier='usage_spatial_exploratoire_limite';reason='Author-confirmed flooded road segment with eight supplied positions, one declared observation';action='Use only existing grouped exploratory diagnostic; episode independence and spatial support remain open';spatial_use=True
  elif uid in author and author[uid].get('flood_at_supplied_location_confirmed_by_author') and author[uid].get('verification_evidence_types'):
   tier='usage_spatial_exploratoire_limite';reason='Author confirms inundation at supplied location using documented evidence types; temporal precision and source-episode linkage remain separate';action='Permit limited site-level exploratory concordance only; do not generate annual events or claim final independent validation';spatial_use=True;group='AUTHOR_SITE:'+uid
  elif episode.get('review_status') in ['hold_risk_inventory_not_dated_occurrence','hold_landslide_report_date_conflict']:
   tier='documentaire_seulement';reason=episode['basis'];action='No flood-positive admission from this reference alone'
  elif category in other_hazard:
   tier='documentaire_seulement';reason='Supplied text describes another impact or threat, not an established flood occurrence';action='Retain documentary record; do not create flood absences or landslide initiation positives'
  elif r['source']!='CROWDSOURCING' and r['flood_candidate_for_date_link_review']!='True' and not episode:
   tier='documentaire_seulement';reason='Not screened as a flood candidate in the existing hazard registry';action='Retain for hazard-specific documentary review; not a flood absence'
  elif episode:reason=episode['basis']
  rows.append({'record_uid':uid,'source':r['source'],'category':tier,'basis':reason,'next_action':action,'primary_domain_state':r['primary_domain_state'],'declared_observation_unit':group,'limited_exploratory_spatial_use':spatial_use,'final_independent_validation_admitted':False,'verified_flood_absence':False})
 counts=dict(collections.Counter(r['category'] for r in rows));units={r['declared_observation_unit'] for r in rows if r['limited_exploratory_spatial_use']}
 report={'review_date':cfg.get('review_date','2026-12-05'),'records_total':len(rows),'category_record_counts':counts,'limited_exploratory_spatial_positions':sum(r['limited_exploratory_spatial_use'] for r in rows),'limited_exploratory_declared_observation_units':len(units),'independent_event_count_established':None,'final_independent_validation_records_admitted':0,'verified_flood_absences':0,'model_or_existing_curve_changed':False,'scope':'Three operational usage categories for the current flood evaluation, not global judgements of data quality. The spatial category is exploratory only. This table does not override historical diagnostic inputs.','input_sha256':{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in paths.items()}}
 assert sum(counts.values())==129
 assert all(not r['final_independent_validation_admitted'] and not r['verified_flood_absence'] for r in rows)
 assert 'CROWD_RUE_PRINCESSE_REPORTED_20170611' in units
 assert units-{'CROWD_RUE_PRINCESSE_REPORTED_20170611'}=={'AUTHOR_SITE:'+r['record_uid'] for r in rows if r['limited_exploratory_spatial_use'] and r['record_uid'] in author and not groups.get(r['record_uid'])}
 out=local(cfg['public_output']);out.mkdir(parents=True,exist_ok=False)
 with (out/'evaluation_usage_register.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 (out/'evaluation_usage_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k!='input_sha256'},indent=2));return report

if __name__=='__main__':run(sys.argv[1])
