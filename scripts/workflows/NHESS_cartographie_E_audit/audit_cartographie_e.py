from nhess_runtime import local_path, workspace_dir
"""Read-only inventory of candidate observations; private outputs, no model sampling."""
import json, hashlib, re, math, sys
from pathlib import Path
from osgeo import ogr, osr
ogr.UseExceptions()

OUT = Path(local_path('path_0ad2a3885e36'))

def run():
    paths = OUT.joinpath('file_inventory_PRIVATE.txt').read_text(encoding='utf-8-sig').splitlines()
    shapes = [p for p in paths if p.lower().endswith('.shp') and 'Localisation des risques' in p and 'Inondations' in p]
    gdbs = sorted({p[:m.end()] for p in paths if (m := re.search(r'\.gdb(?=\\)', p, re.I))})
    rows, records, errors, catalog = [], [], [], []
    candidates = [(p, False) for p in shapes] + [(p, True) for p in gdbs]
    for path, is_gdb in candidates:
        try:
            ds = ogr.Open(path, 0)
            if ds is None:
                errors.append({'path':path,'error':'OGR open failed'}); continue
            for li in range(ds.GetLayerCount()):
                layer = ds.GetLayerByIndex(li)
                name = layer.GetName()
                catalog.append({'path':path,'layer':name,'count':layer.GetFeatureCount()})
                relevant = not is_gdb or bool(re.search(r'catnat|emdat|em_dat|crowd|inond|gliss|landslide|disaster|enqu|sinistr|observ|validation', name, re.I))
                if not relevant: continue
                fields = [f.GetName() for f in layer.schema]
                count = layer.GetFeatureCount()
                srs = layer.GetSpatialRef()
                entry = {'path':path,'layer':name,'count':count,'geometry':ogr.GeometryTypeToName(layer.GetGeomType()),'fields':fields,'srs':srs.ExportToWkt() if srs else None}
                if count <= 3000:
                    for feat in layer:
                        geom = feat.GetGeometryRef()
                        records.append({'path':path,'layer':name,'fid':feat.GetFID(),'attributes':{f:feat.GetField(f) for f in fields},'geometry_wkt':geom.ExportToWkt() if geom else None})
                rows.append(entry)
            ds = None
        except Exception as exc:
            errors.append({'path':path,'error':str(exc)})
    result = {'source_root':local_path('path_a8c9d3b4a893'),'mode':'read_only','model_values_read':False,'geodatabases_discovered':len(gdbs),'catalog':catalog,'layers':rows,'errors':errors}
    OUT.joinpath('layer_audit_PRIVATE.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    OUT.joinpath('candidate_records_PRIVATE.json').write_text(json.dumps(records,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print(json.dumps({'gdbs':len(gdbs),'layers':[{'name':r['layer'],'n':r['count'],'geometry':r['geometry']} for r in rows],'errors_count':len(errors)},ensure_ascii=True))
    return result

def compare():
    previous_path = Path(local_path('path_7e1298a3f201'))
    previous = json.loads(previous_path.read_text(encoding='utf-8-sig'))
    previous = [p for p in previous if isinstance(p.get('longitude'),(int,float)) and isinstance(p.get('latitude'),(int,float))]
    audit = json.loads(OUT.joinpath('layer_audit_PRIVATE.json').read_text(encoding='utf-8'))
    records = json.loads(OUT.joinpath('candidate_records_PRIVATE.json').read_text(encoding='utf-8'))
    sr_by_path = {r['path']:r['srs'] for r in audit['layers']}
    wgs = osr.SpatialReference(); wgs.ImportFromEPSG(4326); wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    comparisons = []
    for r in records:
        if not r['geometry_wkt']:
            continue
        source = osr.SpatialReference(); source.ImportFromWkt(sr_by_path[r['path']]); source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        geom = ogr.CreateGeometryFromWkt(r['geometry_wkt']); geom.Transform(osr.CoordinateTransformation(source,wgs))
        lon,lat = geom.GetX(),geom.GetY()
        def distance(p):
            a,b = math.radians(lat),math.radians(p['latitude'])
            dl = math.radians(p['longitude']-lon); da = b-a
            h = math.sin(da/2)**2+math.cos(a)*math.cos(b)*math.sin(dl/2)**2
            return 6371008.8*2*math.asin(min(1,math.sqrt(h)))
        near = min(previous,key=distance)
        comparisons.append({'layer':r['layer'],'fid':r['fid'],'longitude':lon,'latitude':lat,'nearest_prior_uid':near['record_uid'],'distance_m':distance(near),'attributes':r['attributes']})
    OUT.joinpath('comparison_with_prior_PRIVATE.json').write_text(json.dumps(comparisons,ensure_ascii=False,indent=2),encoding='utf-8')
    summary = {'records_examined':len(records),'records_without_geometry':[{'layer':r['layer'],'fid':r['fid']} for r in records if not r['geometry_wkt']],'positions_examined':len(comparisons),'within_1m_of_prior':sum(r['distance_m']<=1 for r in comparisons),'more_than_1m_from_prior':[{'layer':r['layer'],'fid':r['fid'],'nearest_prior_uid':r['nearest_prior_uid'],'distance_m':r['distance_m']} for r in comparisons if r['distance_m']>1],'prior_snapshot_sha256':hashlib.sha256(previous_path.read_bytes()).hexdigest(),'coordinate_match_is_not_event_identity':True,'new_points_admitted':0,'model_values_read':False}
    OUT.joinpath('comparison_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=True))
    return summary

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    run(); compare()
