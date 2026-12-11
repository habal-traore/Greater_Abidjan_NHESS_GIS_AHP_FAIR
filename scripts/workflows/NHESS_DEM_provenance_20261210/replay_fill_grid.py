from nhess_runtime import workspace_dir, local_path
from pathlib import Path
import json,arcpy,numpy as np
from osgeo import gdal
R=workspace_dir('NHESS_DEM_provenance_20261210');gdal.UseExceptions()
inv=json.loads((R/'dem_raster_inventory_PRIVATE.json').read_text(encoding='utf-8'));active=Path(next(x['path_PRIVATE'] for x in inv if x.get('sha256')=='022696b56f92fed39c7ce0e33d07ecbb86e22c8949336f40dc92c750e4c4e0a6'))
expected=active.parent.parent/'TWI/TWI_New/1-Remplissage.tif';out=R/'replay_candidates/fill_default_replay.tif'
report={'historical_input_sha256':'022696b56f92fed39c7ce0e33d07ecbb86e22c8949336f40dc92c750e4c4e0a6','originals_modified':False,'claim':'Implementation replay, not independent elevation accuracy','status':'starting'}
try:
    arcpy.CheckOutExtension('Spatial');print('Replaying Fill with current default analysis grid settings',flush=True)
    with arcpy.EnvManager(overwriteOutput=True,compression='LZW'):
        arcpy.sa.Fill(str(active)).save(str(out))
    ds=gdal.Open(str(expected));candidate=gdal.Open(str(out));report.update(status='completed',actual_geotransform=candidate.GetGeoTransform(),expected_geotransform=ds.GetGeoTransform(),actual_size=[candidate.RasterXSize,candidate.RasterYSize],expected_size=[ds.RasterXSize,ds.RasterYSize])
    report['grids_equal']=report['actual_size']==report['expected_size'] and np.allclose(candidate.GetGeoTransform(),ds.GetGeoTransform(),rtol=0,atol=1e-7)
    if report['grids_equal']:
        count=identical=maskdiff=0;maximum=absum=0.
        for row in range(0,ds.RasterYSize,256):
            height=min(256,ds.RasterYSize-row);a=ds.ReadAsArray(0,row,ds.RasterXSize,height);b=candidate.ReadAsArray(0,row,ds.RasterXSize,height);va=a!=ds.GetRasterBand(1).GetNoDataValue();vb=b!=candidate.GetRasterBand(1).GetNoDataValue();maskdiff+=int(np.sum(va!=vb));valid=va&vb;delta=b[valid].astype(float)-a[valid].astype(float);count+=len(delta);identical+=int(np.sum(delta==0));absum+=float(np.abs(delta).sum());maximum=max(maximum,float(np.max(np.abs(delta))) if len(delta) else 0)
        report.update(valid_cells_compared=count,identical_values=identical,identical_fraction=identical/count,validity_mask_mismatch=maskdiff,max_absolute_difference=maximum,mean_absolute_difference=absum/count,all_values_and_masks_identical=(count==identical and maskdiff==0))
except Exception as e:report.update(status='failed',error=str(e))
(R/'fill_grid_replay_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2),flush=True)
