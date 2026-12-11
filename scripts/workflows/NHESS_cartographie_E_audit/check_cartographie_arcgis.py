from nhess_runtime import local_path, workspace_dir
"""Read-only ArcGIS fallback for the candidate inventory."""
import json, sys
from pathlib import Path
import arcpy
sys.stdout.reconfigure(encoding='utf-8')
root = Path(local_path('path_0ad2a3885e36'))
audit = json.loads((root/'layer_audit_PRIVATE.json').read_text(encoding='utf-8'))
results = []
for issue in audit['errors']:
    p = issue['path']
    entry = {'path':p,'exists_arcpy':arcpy.Exists(p),'datasets':[]}
    try:
        for directory, _, names in arcpy.da.Walk(p,datatype=['FeatureClass','Table']):
            for name in names:
                full = str(Path(directory)/name)
                entry['datasets'].append({'name':name,'count':int(arcpy.management.GetCount(full)[0])})
    except Exception as exc: entry['error'] = str(exc)
    results.append(entry)
projects = []
for path in (root/'file_inventory_PRIVATE.txt').read_text(encoding='utf-8-sig').splitlines():
    if path.lower().endswith('.aprx') and 'Localisation des risques' in path:
        entry = {'path':path,'layers':[]}
        try:
            aprx = arcpy.mp.ArcGISProject(path)
            for m in aprx.listMaps():
                for layer in m.listLayers():
                    if layer.supports('DATASOURCE'):
                        entry['layers'].append({'map':m.name,'name':layer.name,'source':layer.dataSource,'broken':layer.isBroken})
            del aprx
        except Exception as exc: entry['error']=str(exc)
        projects.append(entry)
(root/'arcgis_fallback_PRIVATE.json').write_text(json.dumps({'geodatabases':results,'projects':projects},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'geodatabases':results,'projects':[{'path':p['path'],'layers':len(p['layers']),'error':p.get('error')} for p in projects]},ensure_ascii=True))
