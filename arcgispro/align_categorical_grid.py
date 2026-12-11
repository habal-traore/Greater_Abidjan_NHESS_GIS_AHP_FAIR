"""Nearest-neighbour categorical alignment to a reference grid in the same CRS.

Output centre coordinates select the containing source cell, equivalent to
nearest source centre. No reprojection, score assignment, or gap filling.
"""
import argparse
import json
import math
from pathlib import Path


def align(source, reference, output, report, allowed_codes=None):
    import arcpy
    import numpy as np
    output,report=Path(output),Path(report)
    if output.exists() or report.exists():
        raise FileExistsError('Outputs must be new')
    src,ref=arcpy.Raster(source),arcpy.Raster(reference)
    if src.spatialReference.factoryCode!=32630 or ref.spatialReference.factoryCode!=32630:
        raise ValueError('This workflow requires both inputs in EPSG:32630')
    raw=arcpy.RasterToNumPyArray(src,nodata_to_value=255)
    codes=set(np.unique(raw).tolist())
    allowed = set(allowed_codes) if allowed_codes is not None else {0,11,21,31,41,51,255}
    if not codes <= allowed:
        raise ValueError(f'Unexpected source codes: {codes}')
    xs=ref.extent.XMin+(np.arange(ref.width)+.5)*ref.meanCellWidth
    ys=ref.extent.YMax-(np.arange(ref.height)+.5)*ref.meanCellHeight
    cols=np.floor((xs-src.extent.XMin)/src.meanCellWidth).astype(int)
    rows=np.floor((src.extent.YMax-ys)/src.meanCellHeight).astype(int)
    validx=(cols>=0)&(cols<src.width)
    validy=(rows>=0)&(rows<src.height)
    sampled=raw[np.ix_(np.clip(rows,0,src.height-1),np.clip(cols,0,src.width-1))].astype(np.uint8)
    sampled[~validy,:]=255;sampled[:,~validx]=255
    output.parent.mkdir(parents=True,exist_ok=True)
    with arcpy.EnvManager(overwriteOutput=False):
        result=arcpy.NumPyArrayToRaster(sampled,
              arcpy.Point(ref.extent.XMin,ref.extent.YMin),
              ref.meanCellWidth,ref.meanCellHeight,255)
        result.save(str(output.resolve()))
    arcpy.management.DefineProjection(str(output),ref.spatialReference)
    arcpy.management.BuildRasterAttributeTable(str(output),'Overwrite')
    actual=arcpy.Raster(str(output))
    def grid(r):
        return {'width':r.width,'height':r.height,'cell_width':r.meanCellWidth,
                'cell_height':r.meanCellHeight,'crs':r.spatialReference.factoryCode,
                'extent':[r.extent.XMin,r.extent.YMin,r.extent.XMax,r.extent.YMax]}
    g,h=grid(ref),grid(actual)
    equal=(g['width']==h['width'] and g['height']==h['height'] and g['crs']==h['crs']
           and all(math.isclose(g[k],h[k],abs_tol=1e-7,rel_tol=0) for k in ['cell_width','cell_height'])
           and all(math.isclose(a,b,abs_tol=1e-7,rel_tol=0) for a,b in zip(g['extent'],h['extent'])))
    stored=arcpy.RasterToNumPyArray(actual,nodata_to_value=255)
    checks={'reference_grid_matches':equal,'nearest_neighbour_pixels_match':bool(np.array_equal(sampled,stored)),
            'no_new_codes':set(np.unique(stored).tolist())<=codes|{255}}
    vals,counts=np.unique(stored,return_counts=True)
    payload={'checks':checks,'reference_grid':g,'output_grid':h,
             'output_code_counts':dict(zip(map(str,vals.tolist()),counts.tolist())),
             'method':'Nearest source-cell centre in EPSG:32630, explicit target centres',
             'allowed_source_codes':sorted(allowed),
             'limitations':['Working analysis grid, not final validated model',
                            'Code 0 remains unknown; 51 is water with permanence unverified',
                            'NoData 255 preserved; no interpolation or gap filling',
                            'Source category areas need not be preserved by nearest-neighbour sampling']}
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(payload,indent=2),encoding='utf-8')
    print(json.dumps({'checks':checks,'counts':payload['output_code_counts']}))
    if not all(checks.values()):raise RuntimeError('Alignment verification failed')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['source','reference','output','report']:p.add_argument(arg)
    p.add_argument('--allowed-codes',type=int,nargs='+',default=None)
    a=p.parse_args();align(a.source,a.reference,a.output,a.report,a.allowed_codes)
