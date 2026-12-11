from nhess_runtime import local_path, workspace_dir
from pathlib import Path
import json,csv,hashlib
BASE=Path(local_path('path_9d7e5e8ec0cf'))
ROOT=BASE/'inventory_access_plan_20261207'
receipt=json.loads((ROOT/'thesis_download_receipt.json').read_text(encoding='utf-8'))
assert hashlib.sha256((ROOT/'Gnagne_thesis_2025_PRIVATE.pdf').read_bytes()).hexdigest()==receipt['sha256']
rows = json.loads(Path(local_path('records_4f03e76d22')).read_text(encoding='utf-8'))
with (ROOT/'thesis_inventory_review.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
report={'date':'2026-12-07','public_full_thesis_obtained':True,'cached_access_status_superseded':True,'download':receipt,'native_vector_inventory_obtained':False,'new_geometries_created':0,'new_independent_validation_points':0,'model_values_sampled':False,'figures_visually_checked':[30,31],'annex_final_page_visually_checked':True,'no_points_digitised_from_publication_symbols':True,'next_data_needed':'Native main-scarp/initiation polygons or documented centroids with source CRS, IDs, age/date support, coverage and reuse conditions; whole-slide/deposit polygons separately.','messages_sent':0}
(ROOT/'thesis_review_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
catalog=BASE/'source_catalog_updated.csv'
with catalog.open(encoding='utf-8-sig',newline='') as f:
    reader=csv.DictReader(f);fields=reader.fieldnames;items=list(reader)
for row in items:
    if row['source_id']=='external_gnagne_thesis':
        row['temporal_support']='Thesis2025; live access rechecked2026-12-07; archive1981–2023 and field2015–2023 described'
        row['rights_status']='Full244-page thesis obtained via live public ORBi link; SHA256 '+receipt['sha256']+'. Native vector inventory not acquired; no coordinate rights inferred from PDF access.'
with catalog.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(items)
print(json.dumps({k:v for k,v in report.items() if k!='download'},ensure_ascii=True))
