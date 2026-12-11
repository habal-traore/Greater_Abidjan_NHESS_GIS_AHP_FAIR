"""Compile reviewed external site mentions, without generating coordinates.

CLI: python compile_external_candidates.py INPUT_DIRECTORY OUTPUT_DIRECTORY
The source directory contains NASA/Zenodo snapshots and the separately reviewed
JICA PDF. This is documentary enrichment, not an approved evaluation sample.
"""
from pathlib import Path
import json,csv,datetime as dt,collections,sys

def run(input_dir,output_dir):
 root=Path(input_dir);out=Path(output_dir);out.mkdir(parents=True,exist_ok=False)
 sites=[]
 def add(date,place,page,group,time='',flag=''):
  sites.append({'candidate_id':f'JICA_SITE_{len(sites)+1:03d}','source_id':'JICA_SDUGA2040_2024','source_url':'https://openjicareport.jica.go.jp/pdf/12386686.pdf','pdf_page':page,'date_start':date,'date_end':date,'reported_time':time,'site_label_normalised':place,'hazard_reported':'flood','source_row_group':group,'review_flags':flag,'geocoding_status':'pending; no invented coordinate','evaluation_approved':False})
 entries=[('Yopougon, route Abobo-Doume','02:12'),('Riviera Faya, direction decharge','02:43'),('Riviera 3 SIDECI, repere 18','02:58'),('Palmeraie, ecole John Wesley','04:08'),('Riviera 3 Allabra, Cap Nord','05:19'),('Riviera 3, apres barrage','07:15'),('Palmeraie, carrefour pilote','07:20'),('Palmeraie, Cap Nord','07:40'),('Palmeraie, repere 35, programme 2','11:43')]
 for i,(place,time) in enumerate(entries):add('2018-06-19',place,52,f'JICA_P52_20180619_{i+1}',time,'Shared storm episode; landmarks/translation require verification; possible existing CATNAT/EMDAT overlap')
 add('2019-10-05','Yopougon, apres marche Bagnon',53,'JICA_P52_53_BAGNON','13:20','Repeated across page break: one mention retained; day/month must be cross-checked')
 add('2020-06-13','Angre, cite Fandasso, pharmacie Les Allees',53,'JICA_P53_FANDASSO_20200613','','Potential same site/day as timed 10:44 entry; not automatically independent')
 add('2020-06-13','Abobo Belleville, magasin CDCI',53,'JICA_P53_BELLEVILLE_20200613','07:20','Separate flood report from wall-collapse impacts; shared episode with existing inventory possible')
 add('2020-06-13','Angre, cite Fandasso, pharmacie Les Allees',53,'JICA_P53_FANDASSO_20200613','10:44','Potential same site/day as untimed entry; not automatically independent')
 add('2020-06-14','Port-Bouet Akwaba, station Shell / campus',53,'JICA_P53_AKWABA_20200614','09:57','Ambiguous landmark combination; exact site support pending')
 add('2020-06-14','Riviera Palmeraie, repere 35',53,'JICA_P53_PALMERAIE_20200614','13:34','Landmark type/translation unresolved')
 add('2021-08-24','Carrefour Indenie',53,'JICA_P53_INDENIE_20210824')
 for place in ['Cocody, rue Ministre','Riviera Palmeraie','Treichville CNPS']:add('2021-08-26',place,53,'JICA_P53_20210826','', 'Multiple site mentions from one source row, not independent episodes')
 for place in ['Cocody Riviera Saint-Viateur','Yopougon Mamie Adjoua','Adjame Nangui-Abrogoua / Kimi','Koumassi, quartier Divo']:add('2021-11-08',place,53,'JICA_P53_20211108','','Multiple site mentions from one source row; place spelling/landmark support pending')
 add('2021-11-09','Yopougon Mamie Adjoua',53,'JICA_P53_20211109','','May be continuation of previous-day episode')
 for place in ['Bingerville, Angorankoi','Bingerville, cite CIE']:
  sites.append({'candidate_id':f'GOV2022_SITE_{len(sites)-23:03d}','source_id':'GOV_CIV_20220621','source_url':'https://gouv.ci/actualite/retour-sur-lessentiel-de-lactualite-gouvernementale-du-20-au-24-juin-2022-2453','pdf_page':'','date_start':'2022-06-20','date_end':'2022-06-21','reported_time':'','site_label_normalised':place,'hazard_reported':'flood','source_row_group':'GOV2022_BINGERVILLE','review_flags':'Shared episode with existing EMDAT:44 likely; not an independent extra event merely because the source differs','geocoding_status':'pending; no invented coordinate','evaluation_approved':False})
 with (out/'external_flood_site_candidates.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(sites[0]));w.writeheader();w.writerows(sites)
 nasa=json.loads((root/'nasa_coolr_abidjan_candidates.geojson').read_text(encoding='utf-8'))
 reviewed=[]
 for feature in nasa['features']:
  a=feature['properties'];date=dt.datetime.fromtimestamp(a['event_date']/1000,dt.timezone.utc).isoformat()
  reviewed.append({'catalog':'NASA_COOLR_GLC','event_id':a['event_id'],'event_date_utc':date,'reported_location_accuracy':a['location_accuracy'],'hazard_category':a['landslide_category'],'original_source_link':a['source_link'],'decision':'Context/source linkage only; 5–10 km support incompatible with pixel-scale initiation validation; initiation versus impact unspecified'})
 with (out/'external_landslide_report_review.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(reviewed[0]));w.writeheader();w.writerows(reviewed)
 zen=json.loads((root/'flod_africa_zenodo_metadata.json').read_text(encoding='utf-8'))
 annual=json.loads((root/'annual_s1_2020_subset_provenance.json').read_text(encoding='utf-8'))
 summary={'search_date':'2026-12-05','flood_site_mentions':len(sites),'jica_site_mentions':sum(s['source_id'].startswith('JICA') for s in sites),'government_site_mentions':sum(s['source_id'].startswith('GOV') for s in sites),'new_geocoded_validated_points':0,'unresolved_duplicate_site_pair':'Two Fandasso entries on 2020-06-13; one untimed and one 10:44.','landslide_reports_retrieved':len(reviewed),'landslide_reports_admitted_for_pixel_validation':0,'flod_africa':{'version_doi':zen['doi'],'access_right':zen['metadata']['access_right'],'files_available_in_metadata':len(zen['files']),'decision':'Access-restricted, no raster acquired; no access request sent'},'annual_sentinel1_2020':{'doi':annual['source_doi'],'full_source_checksum_verified':annual['full_source_checksum_verified'],'subset_dimensions':annual['dimensions'],'value_counts':annual['value_counts'],'decision':'All pixels in broad study-region bounding box are NoData. Cannot derive flood positives or verified negatives from this extract.'},'independence':'New provider does not establish a new event or independent evidence; upstream articles and episodes must be cross-linked.','model_unchanged':True,'existing_curve_unchanged':True}
 (out/'external_search_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
 print(json.dumps(summary));return summary

if __name__=='__main__':run(sys.argv[1],sys.argv[2])
