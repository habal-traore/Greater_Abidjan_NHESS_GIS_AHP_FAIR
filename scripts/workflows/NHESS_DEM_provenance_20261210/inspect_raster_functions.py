from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import json,re,hashlib,xml.etree.ElementTree as ET,zipfile
R=workspace_dir('NHESS_DEM_provenance_20261210')
paths=[Path(p) for p in (R/'project_and_function_paths_PRIVATE.txt').read_text(encoding='utf-8-sig').splitlines()]
hits=[];aprx=[]
for p in paths:
    if p.suffix=='.aprx':
        z=zipfile.is_zipfile(p);aprx.append({'path':str(p),'zip':z})
        if z:
            with zipfile.ZipFile(p) as f:
                for name in f.namelist():
                    info=f.getinfo(name)
                    if info.file_size>50*1024*1024:continue
                    data=f.read(name);text=data.decode('utf-8',errors='ignore')
                    if re.search(r'\.dem\.tif|Mosa.quage de rasters',text,re.I):
                        save=R/'project_members_PRIVATE';save.mkdir(exist_ok=True);target=save/(p.stem+'__'+Path(name).name);target.write_bytes(data);hits.append({'path':str(p),'member':name,'saved':str(target),'sha256':hashlib.sha256(data).hexdigest(),'dem_refs':sorted(set(re.findall(r'AP_[A-Za-z0-9_]+\.dem\.tif',text)))})
        continue
    text=p.read_text(encoding='utf-8',errors='replace')
    if not re.search(r'\.dem\.tif|MNT_GA_12|Mosa.quage de rasters',text,re.I):continue
    target=R/'raster_functions_PRIVATE'/p.name;target.parent.mkdir(exist_ok=True);target.write_text(text,encoding='utf-8')
    leaves=[]
    if p.name.endswith('.xml'):
        try:
            tree=ET.fromstring(text)
            for el in tree.iter():
                value=(el.text or '').strip()
                if value and not list(el):leaves.append({'tag':el.tag.split('}')[-1],'value':value,'attributes':el.attrib})
        except:pass
    hits.append({'path':str(p),'saved':str(target),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'dem_refs':sorted(set(re.findall(r'AP_[A-Za-z0-9_]+\.dem\.tif',text))),'leaves':leaves})
(R/'raster_function_hits_PRIVATE.json').write_text(json.dumps(hits,ensure_ascii=False,indent=2),encoding='utf-8');(R/'project_containers_PRIVATE.json').write_text(json.dumps(aprx,ensure_ascii=False,indent=2),encoding='utf-8')
print('Projects',json.dumps(aprx,ensure_ascii=True))
for h in hits:print(json.dumps({k:v for k,v in h.items() if k!='leaves'},ensure_ascii=True))
