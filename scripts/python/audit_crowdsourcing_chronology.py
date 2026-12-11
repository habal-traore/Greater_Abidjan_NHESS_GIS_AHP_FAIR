"""Recover explicit date candidates from supplied descriptions without rewriting raw dates.
CLI: python audit_crowdsourcing_chronology.py CONFIG.local.json
URL paths, upload timestamps and platform post dates are not interpreted as event
dates. Shared assets flag dependence only; records are never automatically merged.
"""
from pathlib import Path
import json,csv,re,unicodedata,datetime as dt,collections,hashlib,sys

def fold(value):
 return ''.join(c for c in unicodedata.normalize('NFKD',str(value or '').lower()) if not unicodedata.combining(c))

def clean_urls(text):
 values=[]
 for token in re.findall(r'https?://[^\s<>]+',text):
  token=token.split('|',1)[0].rstrip('}]).,;\"\'')
  if token and token not in values:values.append(token)
 return values

def date_candidates(text):
 text=re.sub(r'https?://[^\s<>]+',' ',fold(text));candidates=[];invalid=[]
 months={m:i for i,m in enumerate(['janvier','fevrier','mars','avril','mai','juin','juillet','aout','septembre','octobre','novembre','decembre'],1)}
 tokens=[]
 for m in re.finditer(r'(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)',text):tokens.append((m.group(0),int(m[3]),int(m[2]),int(m[1])))
 pattern=r'\b(\d{1,2})\s+('+'|'.join(months)+r')\s+(\d{4})\b'
 for m in re.finditer(pattern,text):tokens.append((m.group(0),int(m[3]),months[m[2]],int(m[1])))
 for token,y,m,d in tokens:
  try:
   value=dt.date(y,m,d)
   if not 1970<=y<=2023:raise ValueError('outside declared period')
   candidates.append({'date':value.isoformat(),'explicit_token':token})
  except ValueError as exc:invalid.append({'token':token,'reason':str(exc)})
 unique=sorted({x['date'] for x in candidates})
 return unique,candidates,invalid

def run(config_path):
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def local(value):
  p=Path(value);return p if p.is_absolute() else (cp.parent/p).resolve()
 source=local(cfg['records']);all_rows=json.loads(source.read_text(encoding='utf-8'));rows=[r for r in all_rows if r['source']=='CROWDSOURCING']
 public=local(cfg['public_output']);private=local(cfg['private_output']);public.mkdir(parents=True,exist_ok=False);private.mkdir(parents=True,exist_ok=False)
 ledger=[];asset_groups=collections.defaultdict(list);description_groups=collections.defaultdict(list);description_kind={}
 for r in rows:
  attributes=r.get('raw_attributes',{});description=str(attributes.get('descriptio') or '')
  candidates,evidence,invalid=date_candidates(description)
  urls=clean_urls(' '.join(str(v or '') for v in attributes.values()))
  raw=r.get('event_date',{});raw_date=raw.get('normalised');status='one_explicit_description_date_candidate' if len(candidates)==1 else 'multiple_explicit_dates_require_review' if candidates else 'no_valid_explicit_description_date'
  for url in urls:asset_groups[hashlib.sha256(url.encode()).hexdigest()].append(r['record_uid'])
  desc_key=fold(description).strip()
  if desc_key:
   digest=hashlib.sha256(desc_key.encode()).hexdigest();description_groups[digest].append(r['record_uid'])
   description_kind[digest]='generic_short_label' if len(desc_key)<40 or len(desc_key.split())<6 else 'longer_repeated_description_for_review'
  ledger.append({'record_uid':r['record_uid'],'raw_date':raw.get('raw'),'raw_date_status':raw.get('status'),'raw_normalised_date':raw_date,'description_date_candidates':candidates,'explicit_tokens':evidence,'invalid_tokens':invalid,'source_urls':urls,'status':status,'date_conflict_with_valid_raw':bool(raw_date and candidates and raw_date not in candidates),'adopted_event_date':None,'evaluation_approved':False})
 (private/'crowd_chronology_ledger_PRIVATE.json').write_text(json.dumps(ledger,indent=2,ensure_ascii=False),encoding='utf-8')
 shared_assets=[{'source_asset_hash':h,'record_uids':sorted(set(ids)),'records':len(set(ids)),'meaning':'Same source asset, not automatically a duplicated event or a set of independent events'} for h,ids in asset_groups.items() if len(set(ids))>1]
 shared_descriptions=[{'description_hash':h,'record_uids':sorted(set(ids)),'records':len(set(ids)),'text_kind':description_kind[h],'meaning':'Identical text is not proof of shared source or event; generic labels are especially uninformative'} for h,ids in description_groups.items() if len(set(ids))>1]
 (private/'shared_crowd_assets_PRIVATE.json').write_text(json.dumps({'shared_assets':shared_assets,'shared_descriptions':shared_descriptions},indent=2),encoding='utf-8')
 with (public/'crowd_description_date_review.csv').open('w',encoding='utf-8',newline='') as f:
  fields=['record_uid','raw_date_status','description_date_candidates','status','invalid_explicit_date_tokens','date_conflict_with_valid_raw','event_date_adopted','evaluation_approved'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for r in ledger:w.writerow({'record_uid':r['record_uid'],'raw_date_status':r['raw_date_status'],'description_date_candidates':';'.join(r['description_date_candidates']),'status':r['status'],'invalid_explicit_date_tokens':';'.join(x['token'] for x in r['invalid_tokens']),'date_conflict_with_valid_raw':r['date_conflict_with_valid_raw'],'event_date_adopted':False,'evaluation_approved':False})
 report={'records':len(rows),'records_with_one_explicit_description_date':sum(len(r['description_date_candidates'])==1 for r in ledger),'records_with_multiple_explicit_dates':sum(len(r['description_date_candidates'])>1 for r in ledger),'invalid_raw_date_records_with_one_description_date':sum(len(r['description_date_candidates'])==1 and not r['raw_normalised_date'] for r in ledger),'records_with_invalid_explicit_tokens':sum(bool(r['invalid_tokens']) for r in ledger),'candidate_date_counts':dict(collections.Counter(d for r in ledger for d in r['description_date_candidates'])),'shared_asset_groups':len(shared_assets),'largest_shared_asset_group':max((g['records'] for g in shared_assets),default=0),'shared_description_groups':len(shared_descriptions),'largest_shared_description_group':max((g['records'] for g in shared_descriptions),default=0),'raw_input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'raw_dates_changed':0,'event_dates_automatically_adopted':0,'new_evaluation_points':0,'limitations':['Explicit text dates are candidates from supplied metadata, not independently verified event dates.','Dates in URL paths, upload times and platform publication times are not adopted.','Out-of-period tokens such as year1017 are flagged, never silently changed to2017.','Shared assets or text can describe multiple localisations; no automatic event merge.','Hazard identification and geometry/site precision still require review.']}
 (public/'crowd_chronology_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
