from nhess_runtime import workspace_dir, local_path
"""Candidate replay of saved raster function and Clip history; originals are read-only."""
from pathlib import Path
import json,xml.etree.ElementTree as ET,hashlib
import numpy as np
import arcpy
from osgeo import gdal
R=workspace_dir('NHESS_DEM_provenance_20261210');WORK=R/'replay_candidates';WORK.mkdir(exist_ok=True)
inv=json.loads((R/'dem_raster_inventory_PRIVATE.json').read_text(encoding='utf-8'));hits=json.loads((R/'raster_function_hits_PRIVATE.json').read_text(encoding='utf-8'))
active=next(r for r in inv if r.get('sha256')=='022696b56f92fed39c7ce0e33d07ecbb86e22c8949336f40dc92c750e4c4e0a6');activepath=Path(active['path_PRIVATE'])
hit=next(h for h in hits if 'F51760F6' in h['path']);original=Path(hit['path']);tree=ET.parse(original)
names=[el.text for el in tree.getroot().iter('Name') if el.text and el.text.endswith('.dem.tif')]
assert len(names)==3 and len(set(names))==3
sources=[next(Path(r['path_PRIVATE']) for r in inv if r.get('filename')==name) for name in names]
text=original.read_text(encoding='utf-8-sig')
for path in sources:
    # Recorded F: root is replaced only in a local replay copy of the template.
    old=local_path('path_973167ae03bb')+path.parent.name+'\\'
    assert old in text;text=text.replace(old,str(path.parent)+'\\')
template=WORK/'mosaic_sources_remapped.rft.xml';template.write_text(text,encoding='utf-8')
arcpy.env.overwriteOutput=True
report={'source_order':names,'saved_function_sha256':hashlib.sha256(original.read_bytes()).hexdigest(),'saved_overlap_operator_code':6,'active_dem_sha256':active['sha256'],'replay_status':'starting','candidates':[],'historical_resampling_kernel_proven':False,'originals_modified':False}
(R/'clip_replay_report_PRIVATE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Applying saved three-source mosaic template',flush=True)
try:
    mosaic=arcpy.ia.Apply([str(p) for p in sources],str(template))
    print('Mosaic ready: '+str(mosaic.width)+' x '+str(mosaic.height),flush=True)
    report['mosaic_grid']={'width':mosaic.width,'height':mosaic.height,'cell_x':mosaic.meanCellWidth,'cell_y':mosaic.meanCellHeight,'extent':[mosaic.extent.XMin,mosaic.extent.YMin,mosaic.extent.XMax,mosaic.extent.YMax]}
    cfg=json.loads((R.parent/'NHESS_study_area_notebook/study_area_inputs.local.json').read_text(encoding='utf-8'))
    extent='336063.554376716 570998.632084889 447236.373114539 629167.345180355'
    for kernel in ['NEAREST','BILINEAR','CUBIC']:
        out=WORK/f'dem_clip_{kernel.lower()}.tif';print('Candidate Clip '+kernel,flush=True)
        with arcpy.EnvManager(resamplingMethod=kernel,compression='LZW'):
            arcpy.management.Clip(mosaic,extent,str(out),cfg['study_boundary'],'-42','ClippingGeometry','MAINTAIN_EXTENT')
        ds=gdal.Open(str(activepath));cand=gdal.Open(str(out));result={'kernel':kernel,'size':[cand.RasterXSize,cand.RasterYSize],'geotransform':cand.GetGeoTransform(),'grid_matches':(cand.RasterXSize,cand.RasterYSize)==(ds.RasterXSize,ds.RasterYSize) and np.allclose(cand.GetGeoTransform(),ds.GetGeoTransform(),rtol=0,atol=1e-7)}
        if result['grid_matches']:
            n=0;sq=0.;absum=0.;maximum=0.;same=0;valid_mismatch=0
            for row in range(0,ds.RasterYSize,256):
                height=min(256,ds.RasterYSize-row);a=ds.ReadAsArray(0,row,ds.RasterXSize,height);b=cand.ReadAsArray(0,row,ds.RasterXSize,height)
                va=a!=ds.GetRasterBand(1).GetNoDataValue();vb=b!=cand.GetRasterBand(1).GetNoDataValue();valid_mismatch+=int(np.sum(va!=vb));v=va&vb;delta=b[v].astype('float64')-a[v].astype('float64');n+=len(delta);same+=int(np.sum(delta==0));absum+=float(np.abs(delta).sum());sq+=float(np.square(delta).sum());maximum=max(maximum,float(np.max(np.abs(delta))) if len(delta) else 0)
            result.update(valid_compared=n,identical_values=same,identical_fraction=same/n,validity_mask_mismatch=valid_mismatch,mean_absolute_difference=absum/n,rmse=float(np.sqrt(sq/n)),max_absolute_difference=maximum,all_valid_values_and_masks_identical=(same==n and valid_mismatch==0))
        report['candidates'].append(result);(R/'clip_replay_report_PRIVATE.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
    report['replay_status']='completed';report['historical_resampling_kernel_proven']=False;report['interpretation']='Modern candidate replays test compatibility with stored values; an exact match is not a recorded historical kernel unless tied to saved history.'
except Exception as e:
    report['replay_status']='failed';report['error']=str(e);print(str(e),flush=True)
(R/'clip_replay_report_PRIVATE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
