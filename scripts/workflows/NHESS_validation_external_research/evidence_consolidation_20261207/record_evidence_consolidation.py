from nhess_runtime import local_path, workspace_dir
"""Record reviewed source support without creating observations or changing models."""
from pathlib import Path
import json, csv, shutil
BASE=Path(local_path('path_9d7e5e8ec0cf'))
OUT=BASE/'evidence_consolidation_20261207'
sources = json.loads(Path(local_path('records_cb60238e0c')).read_text(encoding='utf-8'))
rows = json.loads(Path(local_path('records_7f694ddb3b')).read_text(encoding='utf-8'))
def run():
    OUT.mkdir(exist_ok=True)
    for filename,data in [('source_support_catalog.csv',sources),('priority_site_evidence_matrix.csv',rows)]:
        with (OUT/filename).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=data[0].keys());writer.writeheader();writer.writerows(data)
    receipts=json.loads((BASE/'evidence_consolidation_20261207_PRIVATE/source_access_receipts.json').read_text(encoding='utf-8'))
    (OUT/'source_access_receipts.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2),encoding='utf-8')
    summary={'date':'2026-12-07','reviewed_source_entries':len(sources),'support_units_reviewed':len(rows),'new_coordinate_geometries':0,'new_independent_validation_admissions':0,'model_or_existing_curve_modified':False,'author_clarification_pending':'Names/landmarks and article references for four supplied sites requested; no answer assumed.','new_findings':['PDNA flood-well evidence is not an individual-well coordinate inventory.','PDNA Fig. 8 protection perimeters are not flood extents.','PDNA historical table corroborates Indenie in May 2018, not the declared 2009–2017 period.','Warning maps are not event or dry observations.','Reviewed SAR PDF is illustrative, without a supplied event-classified mask.','Anyama event and railway-support mechanism documented, initiation geometry still missing.'],'reproducibility_scope':'Evidence classification only, not a new hazard evaluation.','remaining':['Site-specific evidence and spatial support','Version/episode dependence','Defensible background/absence and uncertainty design','Landslide initiation inventory'],'source_pdfs_redistributed':False}
    summary['cases_reviewed']=summary.pop('support_units_reviewed')
    (OUT/'consolidation_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ['new_findings','remaining']},ensure_ascii=True))
    return summary
if __name__=='__main__':run()
