from nhess_runtime import workspace_dir, local_path
from pathlib import Path
from osgeo import gdal
import json,hashlib,xml.etree.ElementTree as ET,re
R=workspace_dir('NHESS_DEM_provenance_20261210');gdal.UseExceptions()
def sha256(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
paths=[]
for drive in ['D','E']:
    paths.extend(Path(x) for x in (R/f'terrain_file_paths_{drive}_PRIVATE.txt').read_text(encoding='utf-8-sig').splitlines())
rasters=[];xml=[]
for p in paths:
    if '/MNT/' not in p.as_posix() and not p.name.startswith('MNT_'):continue
    if p.suffix.lower()=='.tif':
        try:
            ds=gdal.Open(str(p));b=ds.GetRasterBand(1)
            size=p.stat().st_size
            fingerprint=sha256(p) if size<1024*1024*1024 and ('12-5_ALOS' in p.name or p.name.endswith('.dem.tif')) else None
            rasters.append({'path_PRIVATE':str(p),'filename':p.name,'bytes':size,'sha256':fingerprint,'fingerprint_note':'streaming complete hash' if fingerprint else 'not hashed: non-active candidate or >=1 GiB; metadata audit only','size':[ds.RasterXSize,ds.RasterYSize],'geotransform':ds.GetGeoTransform(),'projection':ds.GetProjection(),'datatype':gdal.GetDataTypeName(b.DataType),'nodata':b.GetNoDataValue(),'metadata':ds.GetMetadata(),'band_metadata':b.GetMetadata()})
            print('Inspected '+p.name+' ('+str(size)+' bytes)',flush=True)
            (R/'dem_raster_inventory_PRIVATE.json').write_text(json.dumps(rasters,ensure_ascii=False,indent=2),encoding='utf-8')
        except Exception as e:rasters.append({'path_PRIVATE':str(p),'error':str(e)})
    if p.suffix.lower()=='.xml':
        try:
            tree=ET.parse(p);steps=[];texts=[]
            for el in tree.getroot().iter():
                text=(el.text or '').strip()
                if el.tag.split('}')[-1]=='Process':steps.append({'attributes':el.attrib,'command':text})
                if text and (re.search(r'Mosaic|Resampl|ProjectRaster|Clip |DEM used|SRTM|ellipsoid|geoid|EGM|vertical|interpol|bilinear|nearest|cubic',text,re.I)):texts.append(text)
            xml.append({'path_PRIVATE':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'processes':steps,'relevant_texts':texts})
        except Exception as e:xml.append({'path_PRIVATE':str(p),'error':str(e)})
(R/'dem_raster_inventory_PRIVATE.json').write_text(json.dumps(rasters,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'dem_xml_lineage_PRIVATE.json').write_text(json.dumps(xml,ensure_ascii=False,indent=2),encoding='utf-8')
for x in rasters:print(json.dumps({k:x.get(k) for k in ['path_PRIVATE','sha256','size','geotransform','datatype','nodata','error']},ensure_ascii=True))
print('PROCESS HISTORY')
for x in xml:
    if x.get('processes'):print(json.dumps({'file':x['path_PRIVATE'],'processes':x['processes']},ensure_ascii=True))
