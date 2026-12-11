from nhess_runtime import local_path, workspace_dir
"""Read-only comparison of local 2017 records and the referenced public service."""
import json, urllib.request, urllib.parse, hashlib, math, sys, itertools
from pathlib import Path
OUT = Path(local_path('path_0ad2a3885e36'))
OLD = Path(local_path('path_7e1298a3f201'))
SERVICE = 'https://services6.arcgis.com/t1x2fCpzwVTiotcK/arcgis/rest/services/Carte_risque_environnementaux_Grand_Abidjan/FeatureServer/6'

def distance(a,b):
    lat1,lat2 = map(math.radians,[a[1],b[1]])
    h=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(math.radians(b[0]-a[0])/2)**2
    return 12742017.6*math.asin(min(1,math.sqrt(h)))

def run(fetch=True):
    receipts = []
    for label,url in [('metadata',SERVICE+'?f=json'),('features',SERVICE+'/query?'+urllib.parse.urlencode({'f':'json','where':'1=1','outFields':'*','outSR':'4326','returnGeometry':'true'}))]:
        if not fetch: continue
        target=OUT/f'service_2017_{label}_PRIVATE.json'
        try:
            data=urllib.request.urlopen(url,timeout=40).read()
            target.write_bytes(data)
            obj=json.loads(data)
            receipts.append({'url':url,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'service_error':obj.get('error')})
        except Exception as exc:
            receipts.append({'url':url,'error':str(exc)})
    if fetch:
        (OUT/'service_2017_access_receipts.json').write_text(json.dumps(receipts,indent=2),encoding='utf-8')
    if not (OUT/'service_2017_features_PRIVATE.json').exists():
        print(json.dumps(receipts));return
    service=json.loads((OUT/'service_2017_features_PRIVATE.json').read_bytes())
    features=service.get('features',[])
    local=json.loads((OUT/'comparison_with_prior_PRIVATE.json').read_text(encoding='utf-8'))
    old=json.loads(OLD.read_text(encoding='utf-8-sig'))
    original_path=Path(local_path('path_3a8399abfd6d'))
    original=json.loads(original_path.read_text(encoding='utf-8-sig'))
    original_by_guid={r['GlobalID'].lower():r for r in original}
    prior_by_uid={r['record_uid']:r for r in old}
    results=[]
    for record in local:
        if record['layer']!='Inondation 2017':continue
        guid=record['attributes'].get('GlobalID','').lower()
        matched=[f for f in features if any(str(v).lower()==guid for k,v in f['attributes'].items() if k.lower()=='globalid')]
        row={'local_fid':record['fid'],'globalid':guid,'service_matches':len(matched)}
        historic=original_by_guid.get(guid)
        if historic:
            uid='CROWDSOURCING:'+str(historic['oid']-1)
            prior=prior_by_uid[uid]
            assert prior['raw_attributes']['name']==historic['name']
            assert prior['raw_attributes']['descriptio']==historic['descriptio']
            row['matched_prior_uid']=uid
            row['prior_coordinates']=[prior['longitude'],prior['latitude']]
            row['local_to_matched_prior_m']=distance((record['longitude'],record['latitude']),row['prior_coordinates'])
            row['original_point_xy_attributes']=[historic.get('POINT_X'),historic.get('POINT_Y')]
            row['name_and_description_identical_to_prior']=record['attributes']['name']==historic['name'] and record['attributes']['descriptio']==historic['descriptio']
        if len(matched)==1:
            f=matched[0];g=f.get('geometry')
            row['service_attributes']=f['attributes']
            if g:
                point=(g['x'],g['y']);row['service_coordinates']=point
                row['local_to_service_m']=distance((record['longitude'],record['latitude']),point)
                usable=[p for p in old if p.get('latitude') is not None and p.get('longitude') is not None]
                p=min(usable,key=lambda p:distance(point,(p['longitude'],p['latitude'])))
                row['nearest_prior_uid']=p['record_uid'];row['service_to_prior_m']=distance(point,(p['longitude'],p['latitude']))
        results.append(row)
    road=[r for r in results if 3<=r['local_fid']<=10]
    localroad=[r for r in local if r['layer']=='Inondation 2017' and 3<=r['fid']<=10]
    diameter=lambda coords:max(distance(a,b) for a,b in itertools.combinations(coords,2))
    summary={'service_access_status':'authentication_required' if service.get('error',{}).get('code')==499 else 'response_received','service_feature_count':None if service.get('error') else len(features),'compared_local_rows':len(results),'original_globalid_matches':sum('matched_prior_uid' in r for r in results),'local_road_position_count':len(localroad),'local_road_max_pairwise_distance_m':diameter([(r['longitude'],r['latitude']) for r in localroad]),'prior_road_max_pairwise_distance_m':diameter([r['prior_coordinates'] for r in road if 'prior_coordinates' in r]),'records':results,'causal_edit_history_established':False,'new_event_admissions':0,'model_values_read':False,'active_coordinates_changed':False,'original_attributes_sha256':hashlib.sha256(original_path.read_bytes()).hexdigest()}
    (OUT/'version_resolution_2017_PRIVATE.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='records'},ensure_ascii=True))
    print(json.dumps([{k:v for k,v in r.items() if k!='service_attributes'} for r in results if 2<=r['local_fid']<=10],ensure_ascii=True))
    return summary

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');run()
