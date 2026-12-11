from nhess_runtime import workspace_dir, local_path
"""Read-only private audit. Never converts survey answers into verified hazard sites."""
from pathlib import Path
from collections import Counter
from datetime import datetime
import json,csv,hashlib,math,sys
from openpyxl import load_workbook
from osgeo import gdal,osr
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
R=workspace_dir('NHESS_inventory_search_20261210_PRIVATE')
SOURCE=Path(local_path('path_5919b960e450'))
DOMAIN=Path(local_path('path_dbdf0656acc9'))
gdal.UseExceptions()
ds=gdal.Open(str(DOMAIN));band=ds.GetRasterBand(1);nodata=band.GetNoDataValue();inv=gdal.InvGeoTransform(ds.GetGeoTransform())
src=osr.SpatialReference();src.ImportFromEPSG(4326);src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
dst=osr.SpatialReference(wkt=ds.GetProjection());dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);tr=osr.CoordinateTransformation(src,dst)
def domain(x,y):
    a,b,_=tr.TransformPoint(x,y);c,r=gdal.ApplyGeoTransform(inv,a,b);c=int(math.floor(c));r=int(math.floor(r))
    if not (0<=c<ds.RasterXSize and 0<=r<ds.RasterYSize):return False
    v=band.ReadAsArray(c,r,1,1)[0,0];return bool(v!=nodata and v>0)
wb=load_workbook(SOURCE,read_only=True,data_only=True);rows=list(wb['survey_0'].values);h=list(rows[0]);rows=rows[1:]
def idx(s):return next(i for i,v in enumerate(h) if v and s in v)
F=idx('dommages liés aux inondations');L=idx('dommages liés aux glissements');D=idx('date remonte approximativement');I=h.index('Date du jour');C=h.index('CreationDate');E=h.index('EditDate');G=idx('impactés par des aléas');W=idx('Quelle pourrait-être approximativement la hauteur');A=idx('Depuis combien de temps');P=idx('décrire précisément');xidx=h.index('x');yidx=h.index('y')
records=[]
for n,row in enumerate(rows,2):
    interview=row[I];creation=row[C];edit=row[E];recall=row[D]
    date_status='missing' if recall is None else 'unparseable' if not isinstance(recall,datetime) else 'future_year' if recall.year>interview.year else 'same_year_month_after_interview_month' if (recall.year,recall.month)>(interview.year,interview.month) else 'compatible_at_year_precision'
    x=float(row[xidx]);y=float(row[yidx]);inside=domain(x,y)
    fyes=row[F]=='Oui';lyes=row[L]=='Oui'
    ids=str(row[h.index('GlobalID')]);key=hashlib.sha256(ids.encode()).hexdigest()[:16]
    records.append({'audit_id':key,'excel_row_PRIVATE':n,'objectid_PRIVATE':row[h.index('ObjectID')],'interview_date_PRIVATE':str(interview),'creation_date_PRIVATE':str(creation),'edit_date_PRIVATE':str(edit),'recall_raw_PRIVATE':str(recall) if recall else '', 'recall_year':recall.year if isinstance(recall,datetime) else None,'date_status':date_status,'creation_same_calendar_date_as_interview':creation.date()==interview.date(),'general_impact':row[G],'flood_damage':row[F],'landslide_damage':row[L],'inside_domain':inside,'longitude_PRIVATE':x,'latitude_PRIVATE':y,'residence_duration_response':row[A],'hazard_description':row[P],'water_height_present':row[W] is not None,'flood_descriptive_retained':fyes and inside,'flood_with_compatible_recall_year':fyes and inside and date_status=='compatible_at_year_precision','flood_undated_sensitivity':fyes and inside and date_status=='missing','flood_date_flagged_sensitivity':fyes and inside and date_status not in ['missing','compatible_at_year_precision'],'landslide_descriptive_retained':lyes and inside,'independent_validation_admitted':False})
with (R/'survey_row_decisions_PRIVATE.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
def ct(values):return dict(Counter(values))
def subset(flag):
    rr=[r for r in records if r[flag]]
    return {'responses':len(rr),'unique_coordinate_pairs':len(set((r['longitude_PRIVATE'],r['latitude_PRIVATE']) for r in rr)),'flood_recall_date_status_counts_NOT_landslide_dates':ct(r['date_status'] for r in rr)}
summary={'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'records':len(records),'interviews_start':str(min(row[I] for row in rows)),'interviews_end':str(max(row[I] for row in rows)),'creation_calendar_date_mismatches':sum(not r['creation_same_calendar_date_as_interview'] for r in records),'date_status_all':ct(r['date_status'] for r in records),'general_impact_by_damage_presence':ct(str((r['general_impact'],r['flood_damage'] is not None,r['landslide_damage'] is not None)) for r in records),'residence_duration_categories':ct(str(row[A]) for row in rows),'retained':{flag:subset(flag) for flag in ['flood_descriptive_retained','flood_with_compatible_recall_year','flood_undated_sensitivity','flood_date_flagged_sensitivity','landslide_descriptive_retained']},'both_hazards_yes_inside':sum(r['flood_descriptive_retained'] and r['landslide_descriptive_retained'] for r in records),'flood_yes_height_present_inside':sum(r['flood_descriptive_retained'] and r['water_height_present'] for r in records),'flood_yes_height_missing_inside':sum(r['flood_descriptive_retained'] and not r['water_height_present'] for r in records),'routing_verified_from_xlsform':False,'date_precision_used':'year; draft Word asks approximate year, deployed form not recovered','geolocation_meaning':'interview/residence; damaged property and occurrence position unverified','independent_validation_admitted':0,'curves_modified':False}
summary['creation_minus_interview_calendar_days']=ct((row[C].date()-row[I].date()).days for row in rows)
summary['landslide_event_date_field_available']=False
summary['date_2025_record_damage_answer']=next(r['flood_damage'] for r in records if r['date_status']=='future_year')
summary['date_2025_record_affects_retained_flood_positive_set']=any(r['date_status']=='future_year' and r['flood_descriptive_retained'] for r in records)
(R/'survey_eligibility_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
print('FLAGGED_ANONYMOUS',json.dumps([{k:r[k] for k in ['audit_id','date_status','flood_damage','inside_domain','recall_year','hazard_description']} for r in records if r['date_status'] not in ['missing','compatible_at_year_precision']],ensure_ascii=False))
wb.close()
