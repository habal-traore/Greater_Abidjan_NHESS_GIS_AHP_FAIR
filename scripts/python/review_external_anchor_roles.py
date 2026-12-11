"""Apply explicit documentary landmark-role decisions, without reading hazard scores.
CLI: python review_external_anchor_roles.py CONFIG.local.json
Retained anchor candidates are not admitted flood-event points.
"""
from pathlib import Path
import json,csv,re,unicodedata,math,itertools,collections,sys

def key(value):
 return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFKD',str(value or '').lower()) if not unicodedata.combining(c))).strip()

def review(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 matches=json.loads(local(cfg['matches']).read_text(encoding='utf-8'))
 rules=json.loads(local(cfg['decisions']).read_text(encoding='utf-8'))['decisions']
 public=local(cfg['public_output']);private=local(cfg['private_output'])
 public.mkdir(parents=True,exist_ok=False);private.mkdir(parents=True,exist_ok=False)
 kept=[];rows=[]
 for rule in rules:
  source=[x for x in matches if x['candidate_id']==rule['candidate_id']];retained=[]
  for obj in source:
   valid=not rule['reject_all'] and obj['source_fclass'] in rule['allowed_classes'] and key(obj['source_name']) in [key(x) for x in rule['exact_names']]
   if valid:retained.append(obj)
  kept.extend(retained)
  # Separation between mapped reference features; never used as positional error.
  separation=[]
  for a,b in itertools.combinations(retained,2):
   ga,gb=a['esri_geometry_wgs84'],b['esri_geometry_wgs84']
   if not all('x' in g and 'y' in g for g in [ga,gb]):continue
   lat1,lat2=map(math.radians,[ga['y'],gb['y']]);dlat=lat2-lat1;dlon=math.radians(gb['x']-ga['x']);h=math.sin(dlat/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
   separation.append(6371008.8*2*math.asin(math.sqrt(min(1,h))))
  rows.append({'candidate_id':rule['candidate_id'],'raw_matches':len(source),'reference_candidates_retained':len(retained),'role_incompatible_or_unconfirmed_matches_removed':len(source)-len(retained),'max_separation_of_retained_features_m':max(separation) if separation else '', 'decision':rule['decision'],'remaining_spatial_support':rule['remaining'],'flood_event_point_admitted':False})
 (private/'retained_reference_candidates_PRIVATE.json').write_text(json.dumps(kept,indent=2,ensure_ascii=False),encoding='utf-8')
 with (public/'anchor_role_review.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 counts=collections.Counter(obj['osm_id'] for obj in kept)
 report={'reviewed_site_mentions':len(rules),'raw_match_occurrences_reviewed':sum(r['raw_matches'] for r in rows),'retained_reference_occurrences':len(kept),'distinct_retained_osm_ids':len(counts),'removed_match_occurrences':sum(r['role_incompatible_or_unconfirmed_matches_removed'] for r in rows),'new_validated_flood_points':0,'shared_reference_across_mentions':any(n>1 for n in counts.values()),'meaning':'Feature-role and name review only. A retained pharmacy or stop remains a geographic reference, not the flooded site. Feature separation is not an uncertainty radius.','date':'2026-12-05'}
 (public/'anchor_role_review_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));return report

if __name__=='__main__':review(sys.argv[1])
