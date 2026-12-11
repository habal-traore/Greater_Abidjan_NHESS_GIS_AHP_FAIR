from nhess_runtime import workspace_dir, local_path
from pathlib import Path
from osgeo import gdal,ogr
import json,sys,re,importlib.util
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
gdal.UseExceptions()
R=workspace_dir('NHESS_rainfall_revision_20261210')
paths=[Path(x) for x in (R/'rainfall_source_paths_PRIVATE.txt').read_text(encoding='utf-8-sig').splitlines()]
report=[]
for p in paths:
    if not (re.search(r'CHRIPS_06|chirps-v2|Precip_GA\.tif$|Contours_pluvio\.shp$',str(p),re.I)):continue
    x={'path':str(p),'bytes':p.stat().st_size}
    try:
        if p.suffix=='.shp':
            ds=ogr.Open(str(p));lyr=ds.GetLayer();x.update(count=lyr.GetFeatureCount(),fields=[f.GetName() for f in lyr.schema],srs=lyr.GetSpatialRef().ExportToWkt());x['first_features']=[f.items() for i,f in zip(range(3),lyr)]
        else:
            ds=gdal.Open(str(p));x.update(size=[ds.RasterXSize,ds.RasterYSize],bands=ds.RasterCount,geotransform=ds.GetGeoTransform(),projection=ds.GetProjection(),metadata=ds.GetMetadata(),subdatasets=ds.GetSubDatasets())
            if ds.RasterCount:
                b=ds.GetRasterBand(1);x.update(band_metadata=b.GetMetadata(),nodata=b.GetNoDataValue());
                if ds.RasterXSize*ds.RasterYSize<1000000:
                    a=b.ReadAsArray();v=a[a!=b.GetNoDataValue()];x.update(min=float(v.min()),max=float(v.max()),mean=float(v.mean()))
        xml=p.with_suffix(p.suffix+'.xml')
        if xml.exists():x['sidecar_xml']=xml.read_text(encoding='utf-8',errors='replace')
    except Exception as e:x['error']=str(e)
    report.append(x)
(R/'local_source_audit_PRIVATE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
for x in report:print(json.dumps({k:v for k,v in x.items() if k not in ['projection','sidecar_xml']},ensure_ascii=False))
print('LIBRARIES',[(s,importlib.util.find_spec(s) is not None) for s in ['geopandas','shapely','netCDF4','requests','nbclient','scipy']])
