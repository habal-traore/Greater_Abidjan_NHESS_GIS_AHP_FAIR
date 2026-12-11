"""Keep spatial observations, reported episodes and documentary dependencies distinct.
CLI: python build_observation_dependency_registry.py CONFIG.local.json
Date overlap and shared raw identifiers are review flags, not automatic event
merges. No raster score is used and no background/absence labels are created.
"""
from pathlib import Path
import json,csv,hashlib,datetime as dt,calendar,itertools,collections,re,sys

def interval(text):
 if not text:return None
 bits=[int(x) for x in text.split('-')]
 if len(bits)==3:return dt.date(*bits),dt.date(*bits)
 if len(bits)==2:
  y,m=bits;return dt.date(y,m,1),dt.date(y,m,calendar.monthrange(y,m)[1])
 y=bits[0];return dt.date(y,1,1),dt.date(y,12,31)

def urls(attributes):
 return {token.split('|',1)[0].rstrip('}]).,;\"\'') for token in re.findall(r'https?://[^\s<>]+',' '.join(str(v or '') for v in attributes.values()))}

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 source=local(cfg['records']);raw=json.loads(source.read_text(encoding='utf-8'));records={r['record_uid']:r for r in raw}
 hazard=json.loads(local(cfg['hazard_decisions']).read_text(encoding='utf-8'));assert hashlib.sha256(source.read_bytes()).hexdigest()==hazard['expected_input_sha256']
 categories={r['record_uid']:r for r in hazard['decisions']}
 chronology={r['record_uid']:r for r in json.loads(local(cfg['chronology_ledger']).read_text(encoding='utf-8'))}
 # Only support state is used from the grid audit, never the saved score/class.
 support={r['record_uid']:r['domain_state'] for r in json.loads(local(cfg['support_ledger']).read_text(encoding='utf-8'))}
 linkage=json.loads(local(cfg['linkage_decisions']).read_text(encoding='utf-8'))
 overrides={r['record_uid']:r for r in linkage.get('record_date_overrides',[])}
 exclusions={r['record_uid']:r['basis'] for r in linkage.get('automatic_date_link_exclusions',[])}
 reviewed_dates={uid:r['reported_event_date'] for r in linkage['reported_episode_groups'] for uid in r['record_uids']}
 spatial_groups=hazard.get('observation_groups',[]);spatial_lookup={uid:g['group_id'] for g in spatial_groups for uid in g['record_uids']}
 episode_lookup={uid:g['episode_id'] for g in linkage['reported_episode_groups'] for uid in g['record_uids']}
 audit=[];dates={};flood={};assets={}
 for uid,r in records.items():
  raw_start=r.get('event_date',{}).get('normalised');raw_end=r.get('event_end_date',{}).get('normalised')
  date_origin='unresolved';date_range=None
  if uid in overrides:
   override=overrides[uid];a=interval(override['start']);b=interval(override.get('end') or override['start']);assert b[1]>=a[0]
   date_range=(a[0],b[1]);date_origin='separately_reviewed_source_record_date'
  elif uid in reviewed_dates:
   date_range=interval(reviewed_dates[uid]);date_origin='separately_reviewed_source_episode_date'
  elif uid in chronology and len(chronology[uid]['description_date_candidates'])==1:
   date_range=interval(chronology[uid]['description_date_candidates'][0]);date_origin='explicit_description_date_candidate'
  elif raw_start and not r.get('end_before_start'):
   a=interval(raw_start);b=interval(raw_end) if raw_end else a
   if a and b and b[1]>=a[0]:date_range=(a[0],b[1]);date_origin='raw_date_support_not_independently_verified'
  category=categories.get(uid,{}).get('category','')
  if r['source']=='CATNAT':flood[uid]=r.get('hazard_status')=='runoff_flood_candidate'
  elif r['source']=='EMDAT':flood[uid]=r.get('hazard_status')=='flood_candidate' and 'landslide' not in str(r['raw_attributes'].get('Disaster_Subtype') or '').lower()
  else:flood[uid]=category in ['explicit_inundation_label_in_supplied_text','author_confirmed_flooded_road_segment_positions','external_source_documented_flood_episode']
  if uid in exclusions:flood[uid]=False
  dates[uid]=date_range;assets[uid]=urls(r.get('raw_attributes',{}))
  audit.append({'record_uid':uid,'source':r['source'],'primary_domain_state':support.get(uid,'not_audited'),'flood_candidate_for_date_link_review':flood[uid],'date_support_origin':date_origin,'effective_date_start':str(date_range[0]) if date_range else '', 'effective_date_end':str(date_range[1]) if date_range else '', 'declared_spatial_observation_group':spatial_lookup.get(uid,''),'reviewed_reported_episode_group':episode_lookup.get(uid,''),'automatic_link_exclusion_basis':exclusions.get(uid,''),'independent_event_adopted':False,'verified_flood_absence':False})
 edges=[]
 for a,b in itertools.combinations(raw,2):
  ua,ub=a['record_uid'],b['record_uid'];da,db=dates[ua],dates[ub];overlap=bool(da and db and max(da[0],db[0])<=min(da[1],db[1]))
  if spatial_lookup.get(ua) and spatial_lookup.get(ua)==spatial_lookup.get(ub):edges.append({'record_a':ua,'record_b':ub,'link_type':'author_confirmed_same_spatial_observation','meaning':'One road-segment observation, not independent point events'})
  if episode_lookup.get(ua) and episode_lookup.get(ua)==episode_lookup.get(ub):edges.append({'record_a':ua,'record_b':ub,'link_type':'reviewed_same_reported_episode','meaning':'Same source-reported regional episode; not proof of same physical point'})
  common=assets[ua]&assets[ub]
  if common:edges.append({'record_a':ua,'record_b':ub,'link_type':'shared_documentary_asset','meaning':'Shared source/URL; no automatic event merge'})
  ida,idb=a.get('source_event_id'),b.get('source_event_id')
  if a['source']==b['source'] and ida and ida==idb:edges.append({'record_a':ua,'record_b':ub,'link_type':'shared_raw_source_event_id','meaning':'Local raw identifier reused; date conflict' if da and db and not overlap else 'Shared local raw identifier; not automatically an independent event grouping'})
  if a['source']!=b['source'] and flood[ua] and flood[ub] and support.get(ua)==support.get(ub)=='included' and overlap and not (episode_lookup.get(ua) and episode_lookup.get(ua)==episode_lookup.get(ub)):
   edges.append({'record_a':ua,'record_b':ub,'link_type':'candidate_cross_source_date_overlap','meaning':'Compatible date intervals and flood labels in domain; not a confirmed episode link'})
 public=local(cfg['public_output']);private=local(cfg['private_output']);public.mkdir(parents=True,exist_ok=False);private.mkdir(parents=True,exist_ok=False)
 (private/'observation_dependency_edges_PRIVATE.json').write_text(json.dumps(edges,indent=2),encoding='utf-8')
 with (public/'observation_support_registry.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(audit[0]));w.writeheader();w.writerows(audit)
 with (public/'candidate_date_link_review.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['record_a','record_b','link_type','meaning']);w.writeheader();w.writerows(e for e in edges if e['link_type']=='candidate_cross_source_date_overlap')
 spatial_parent_links={tuple(sorted((spatial_lookup.get(e['record_a'],e['record_a']),spatial_lookup.get(e['record_b'],e['record_b'])))) for e in edges if e['link_type']=='candidate_cross_source_date_overlap'}
 report={'source_records':len(raw),'declared_spatial_observation_groups':len(spatial_groups),'positions_in_declared_spatial_groups':len(spatial_lookup),'reviewed_reported_episode_groups':len(linkage['reported_episode_groups']),'records_in_reviewed_reported_episodes':len(episode_lookup),'dependency_link_counts':dict(collections.Counter(e['link_type'] for e in edges)),'candidate_date_links_after_declared_spatial_group_reduction':len(spatial_parent_links),'independent_event_count_established':None,'raw_records_merged':0,'raw_dates_or_identifiers_rewritten':0,'negative_flood_labels_created':0,'model_scores_used':False,'meaning':'Hierarchical bookkeeping: spatial observation, reported episode, documentary asset and unresolved date compatibility are distinct. No connected-component count is presented as independent events.'}
 (public/'observation_dependency_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
