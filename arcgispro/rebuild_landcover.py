"""Rebuild thematic groups in a NEW raster with ArcPy and NumPy.

Unknown code 0 and water code 51 remain explicit categories. This step does not
assign susceptibility scores or establish water permanence. Never overwrite.
"""
import argparse
import json
import math
from pathlib import Path

GROUPS = {0:0,11:11,12:11,13:11,14:11,21:21,22:21,23:21,24:21,
          31:31,32:31,33:31,41:41,51:51}
LABELS = {0:'Unknown',11:'Artificial surfaces',21:'Agricultural areas',
          31:'Forest and seminatural areas',41:'Wetlands',51:'Water bodies'}


def rebuild(source, output, report):
    import arcpy
    import numpy as np
    output, report = Path(output), Path(report)
    if output.exists() or arcpy.Exists(str(output)) or report.exists():
        raise FileExistsError('Use fresh output and report paths; overwrite prohibited')
    counts = {int(v):int(n) for v,n in arcpy.da.SearchCursor(source,['Value','Count'])}
    unknown = set(counts)-set(GROUPS)
    if unknown:
        raise ValueError(f'Unexpected source codes: {sorted(unknown)}')
    output.parent.mkdir(parents=True,exist_ok=True)
    try:
        original = arcpy.Raster(source)
        # Reclassify enforces square cells and changes this source's rectangular
        # grid. Array mapping retains both original cell dimensions explicitly.
        sentinel = -2147483648
        pixels = arcpy.RasterToNumPyArray(original, nodata_to_value=sentinel)
        unknown_pixels = set(np.unique(pixels).tolist())-set(GROUPS)-{sentinel}
        if unknown_pixels:
            raise ValueError(f'Unmapped pixel codes: {sorted(unknown_pixels)}')
        mapped = np.full(pixels.shape,255,dtype=np.uint8)
        for value,group in GROUPS.items():
            mapped[pixels==value] = group
        with arcpy.EnvManager(overwriteOutput=False):
            result = arcpy.NumPyArrayToRaster(mapped,
                arcpy.Point(original.extent.XMin,original.extent.YMin),
                original.meanCellWidth,original.meanCellHeight,255)
            result.save(str(output.resolve()))
        arcpy.management.DefineProjection(str(output),original.spatialReference)
        arcpy.management.BuildRasterAttributeTable(str(output),'Overwrite')
        arcpy.management.AddField(str(output),'ClassLabel','TEXT',field_length=64)
        with arcpy.da.UpdateCursor(str(output),['Value','ClassLabel']) as cursor:
            for row in cursor:
                row[1]=LABELS[row[0]]
                cursor.updateRow(row)
        actual={int(v):int(n) for v,n in arcpy.da.SearchCursor(str(output),['Value','Count'])}
        expected={k:sum(n for v,n in counts.items() if GROUPS[v]==k) for k in LABELS}
        derived=arcpy.Raster(str(output))
        def grid(r):
            return dict(width=r.width,height=r.height,cell_width=r.meanCellWidth,
                        cell_height=r.meanCellHeight,
                        extent=[r.extent.XMin,r.extent.YMin,r.extent.XMax,r.extent.YMax],
                        crs=r.spatialReference.exportToString())
        before,after=grid(original),grid(derived)
        same_grid = (before['width']==after['width'] and before['height']==after['height']
                     and before['crs']==after['crs']
                     and all(math.isclose(before[k],after[k],rel_tol=0,abs_tol=1e-7)
                             for k in ['cell_width','cell_height'])
                     and all(math.isclose(a,b,rel_tol=0,abs_tol=1e-7)
                             for a,b in zip(before['extent'],after['extent'])))
        stored = arcpy.RasterToNumPyArray(derived,nodata_to_value=255)
        checks={'counts_match':actual==expected,'grid_unchanged':same_grid,
                'pixels_match':bool(np.array_equal(mapped,stored))}
        payload={'checks':checks,'source_counts':counts,'expected_counts':expected,
                 'output_counts':actual,'source_grid':before,'output_grid':after,
                 'mapping':GROUPS,'labels':LABELS,
                 'status':'Verified thematic reconstruction' if all(checks.values()) else 'Inspection required; not production-ready',
                 'limitations':['No independent classification accuracy assessment',
                                'Water permanence unverified','Code 0 remains unknown',
                                'No susceptibility scores applied']}
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(payload,indent=2),encoding='utf-8')
        print(json.dumps({'checks':checks,'output_counts':actual}))
        if not all(checks.values()):
            raise RuntimeError('Output saved for inspection; verification failed, see report')
    finally:
        pass


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source')
    p.add_argument('output')
    p.add_argument('report')
    a=p.parse_args()
    rebuild(a.source,a.output,a.report)
