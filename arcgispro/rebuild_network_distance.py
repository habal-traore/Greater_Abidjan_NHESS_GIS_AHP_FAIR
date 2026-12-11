"""Recalculate geodesic distance from line features on an explicit reference grid.

No mask, barriers, costs or maximum distance. The output covers the reference
rectangle and is NOT yet the terrestrial study-domain result. Sources are not edited.
"""
import argparse
import json
import math
from pathlib import Path


def rebuild(source, reference, output, report):
    import arcpy
    import numpy as np
    output, report = Path(output), Path(report)
    if output.exists() or report.exists():
        raise FileExistsError('Use fresh output paths; overwrite prohibited')
    desc=arcpy.Describe(source)
    if getattr(desc,'shapeType',None)!='Polyline':
        raise ValueError('Input must be the source line network, not a distance raster')
    ref=arcpy.Raster(reference)
    if ref.spatialReference.factoryCode!=32630:
        raise ValueError('Reference must use EPSG:32630')
    if not math.isclose(ref.meanCellWidth,ref.meanCellHeight,abs_tol=1e-8):
        raise ValueError('Reference must have square cells')
    if arcpy.CheckExtension('Spatial')!='Available':
        raise RuntimeError('Spatial Analyst unavailable')
    output.parent.mkdir(parents=True,exist_ok=True)
    arcpy.CheckOutExtension('Spatial')
    try:
        print('Calculating GEODESIC distance from line features',flush=True)
        with arcpy.EnvManager(overwriteOutput=False,outputCoordinateSystem=ref.spatialReference,
              cellSize=ref.meanCellWidth,snapRaster=reference,extent=ref.extent,
              mask=None,compression='LZW',parallelProcessingFactor='25%'):
            result=arcpy.sa.EucDistance(source,cell_size=ref.meanCellWidth,
                                        distance_method='GEODESIC')
            result.save(str(output.resolve()))
        print('Checking stored grid and values',flush=True)
        r=arcpy.Raster(str(output))
        def grid(v):
            return {'width':v.width,'height':v.height,'cell_width':v.meanCellWidth,
                    'cell_height':v.meanCellHeight,'crs':v.spatialReference.factoryCode,
                    'extent':[v.extent.XMin,v.extent.YMin,v.extent.XMax,v.extent.YMax]}
        g,h=grid(ref),grid(r)
        same=(g['width']==h['width'] and g['height']==h['height'] and g['crs']==h['crs']
              and all(math.isclose(g[k],h[k],abs_tol=1e-7,rel_tol=0) for k in ['cell_width','cell_height'])
              and all(math.isclose(a,b,abs_tol=1e-7,rel_tol=0) for a,b in zip(g['extent'],h['extent'])))
        a=arcpy.RasterToNumPyArray(r,nodata_to_value=-9999)
        valid=np.isfinite(a)&(a>=0)
        geometries=[shape.projectAs(ref.spatialReference) for shape, in
                    arcpy.da.SearchCursor(source,['SHAPE@']) if shape]
        # Sample across the rectangle. UTM vector distance is a scale/geometric
        # sanity check, not an independent geodesic validation or flood validation.
        samples=[]
        for row,col in zip(np.linspace(0,r.height-1,16,dtype=int),
                           np.linspace(0,r.width-1,16,dtype=int)):
            if not valid[row,col]:continue
            p=arcpy.PointGeometry(arcpy.Point(r.extent.XMin+(int(col)+.5)*r.meanCellWidth,
                         r.extent.YMax-(int(row)+.5)*r.meanCellHeight),ref.spatialReference)
            nearest=min(p.distanceTo(line) for line in geometries)
            samples.append({'row':int(row),'column':int(col),
                            'raster_distance_m':float(a[row,col]),'nearest_line_utm_m':nearest,
                            'absolute_difference_m':abs(float(a[row,col])-nearest)})
        checks={'grid_matches':same,'all_rectangle_cells_valid_nonnegative':bool(valid.all()),
                'source_cells_present':bool(np.any(a==0))}
        payload={'checks':checks,'reference_grid':g,'output_grid':h,
                 'method':'ArcPy Spatial Analyst EucDistance, GEODESIC',
                 'software':arcpy.GetInstallInfo(),'line_feature_count':int(arcpy.management.GetCount(source)[0]),
                 'distance_unit':'metres','minimum':float(a[valid].min()),
                 'maximum':float(a[valid].max()),'valid_cells':int(valid.sum()),
                 'zero_cells':int((a==0).sum()),'sanity_samples':samples,
                 'maximum_sample_difference_m':max(s['absolute_difference_m'] for s in samples),
                 'limitations':['Rectangle not final terrestrial domain; no study-area mask applied',
                                'Distance is to rasterised network; subcell source geometry is approximated',
                                'Source networks may be clipped; external missing lines can affect edges',
                                'UTM sample comparison is a sanity check, not predictive validation']}
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(payload,indent=2),encoding='utf-8')
        print(json.dumps({k:payload[k] for k in ['checks','minimum','maximum','maximum_sample_difference_m']}),flush=True)
        if not all(checks.values()):raise RuntimeError('Distance reconstruction checks failed')
    finally:
        arcpy.CheckInExtension('Spatial')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['source','reference','output','report']:p.add_argument(arg)
    a=p.parse_args();rebuild(a.source,a.reference,a.output,a.report)
