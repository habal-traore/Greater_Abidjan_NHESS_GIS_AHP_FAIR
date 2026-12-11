from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import requests,json,hashlib,time
R=workspace_dir('NHESS_DEM_reference_comparison_20261210');D=R/'official_downloads';D.mkdir(exist_ok=True)
urls=[]
for w in ['005','004']:
 name=f'Copernicus_DSM_COG_10_N05_00_W{w}_00_DEM'
 urls.append((name+'.tif',f'https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif'))
urls += [('us_nga_egm08_25.tif','https://cdn.proj.org/us_nga_egm08_25.tif'),('us_nga_egm96_15.tif','https://cdn.proj.org/us_nga_egm96_15.tif'),('copernicus_aws_readme.html','https://copernicus-dem-30m.s3.amazonaws.com/readme.html'),('us_nga_README.txt','https://cdn.proj.org/us_nga_README.txt'),('Copernicus_handbook_v6_1.pdf','https://dataspace.copernicus.eu/sites/default/files/media/files/2026-10/geo1988-copernicusdem-spe-002_producthandbook_i6.1.pdf')]
old={x['file']:x for x in json.loads((R/'download_manifest.json').read_text(encoding='utf-8'))} if (R/'download_manifest.json').exists() else {}
report=[]
for name,url in urls:
 p=D/name;item=dict(old.get(name,{}));item.update(url=url,file=name,access_date='2026-12-10')
 try:
  if not p.exists():
   tmp=p.with_suffix(p.suffix+'.part')
   with requests.get(url,stream=True,timeout=(15,45)) as response:
    response.raise_for_status();item['etag']=response.headers.get('ETag');item['last_modified']=response.headers.get('Last-Modified');print('Downloading '+name,flush=True)
    with tmp.open('wb') as f:
     for block in response.iter_content(2**20):f.write(block)
   tmp.replace(p)
  h=hashlib.sha256()
  with p.open('rb') as f:
   for block in iter(lambda:f.read(2**23),b''):h.update(block)
  item.update(status='available',bytes=p.stat().st_size,sha256=h.hexdigest())
 except Exception as e:item.update(status='failed',error=str(e))
 report.append(item);(R/'download_manifest.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(item),flush=True)
