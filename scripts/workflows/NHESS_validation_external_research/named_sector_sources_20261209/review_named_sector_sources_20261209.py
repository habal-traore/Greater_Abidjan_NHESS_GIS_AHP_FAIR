from nhess_runtime import local_path, workspace_dir
"""Record targeted sector evidence without merging periods or moving points."""
from pathlib import Path
import json,csv,hashlib,datetime,urllib.request

BASE=Path(local_path('path_9d7e5e8ec0cf'))
OUT=BASE/'named_sector_sources_20261209'
RAW=BASE/'named_sector_sources_20261209_PRIVATE'
PRIOR=Path(local_path('path_7e1298a3f201'))
rows = json.loads(Path(local_path('records_86619b942a')).read_text(encoding='utf-8'))

def run(fetch=False):
    OUT.mkdir(exist_ok=True);RAW.mkdir(exist_ok=True)
    old=json.loads(PRIOR.read_text(encoding='utf-8-sig'))
    for row in rows:
        row['same_url_in_prior_records']=' | '.join(p['record_uid'] for p in old if row['url'] in json.dumps(p,ensure_ascii=False))
        row['final_independent_validation_admitted']=False
    with (OUT/'named_sector_source_review.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    if fetch:
        receipts=[]
        for row in rows:
            item={'source_id':row['source_id'],'url':row['url'],'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
            try:
                data=urllib.request.urlopen(row['url'],timeout=35).read()
                filename=row['source_id']+('.pdf' if data.startswith(b'%PDF') else '.html')
                (RAW/filename).write_bytes(data)
                item.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),local_snapshot=filename,downloaded=True)
            except Exception as exc:item.update(downloaded=False,error=str(exc))
            receipts.append(item)
        (OUT/'access_receipts.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2),encoding='utf-8')
    current=BASE/'priority_site_evidence_matrix_20261209.csv'
    with current.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f);fields=reader.fieldnames;matrix=list(reader)
    for row in matrix:
        if row['record_uid']=='EMDAT:27':
            row['new_source_ids']='PDNA2019;FRATMAT_206168'
            row['source_locator']='PDNA pp.69–70; Fratmat article body, published27June2020'
            row['new_support']='Author names Niangon Nord/Pharmacie Sainte Rita. Fratmat describes road flooding near Sainte Rita church in June2020; sector support only, not the pharmacy point in June2018.'
        if row['record_uid']=='EMDAT:23':
            row['new_source_ids']='PDNA2019;ABIDJAN_401790'
            row['new_support']='Indenie named in a June2011 flood report and May2018 historical table. June2011 falls within the author recurrence interval; no exact supplied-point match established.'
        if row['record_uid']=='EMDAT:35':
            row['new_source_ids']='PDNA2019;SODEXAM20180511;ABIDJAN_401790'
            row['new_support']='Abobo Anador named in a June2011 inundation report, temporally distinct from author2018–2019. Cocody ANADOR school is a rejected homonym, not supporting evidence.'
    with (OUT/'priority_site_evidence_matrix_v02_20261209.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(matrix)
    report={'date':'2026-12-09','targeted_source_reviews':len(rows),'sector_or_damage_context_sources':3,'rejected_homonym_sources':1,'new_exact_source_to_supplied_point_matches':0,'new_validation_points':0,'raw_geometry_and_dates_changed':False,'author_periods_changed':False,'model_or_curves_changed':False,'no_article_found_is_not_proof_of_no_flood':True,'prior_documentary_snapshot_sha256':hashlib.sha256(PRIOR.read_bytes()).hexdigest(),'remaining':'Point-to-source spatial support, episode reconciliation and eligible comparison design; independent landslide geometries still needed.'}
    (OUT/'named_sector_review_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))
    return report

if __name__=='__main__':run(fetch=True)
