"""Verify raw JRC yearly codes, align with nearest neighbour, and compare to LULC.

This creates diagnostic outputs only. No disagreement is resolved automatically
and no permanent-water exclusion is applied to the susceptibility model.
"""
import argparse
import json
import math
from pathlib import Path


def compare(source,coverage,output_dir):
    import arcpy
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import Patch
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=False)
    raw=arcpy.Raster(source);ref=arcpy.Raster(coverage)
    if raw.spatialReference.factoryCode!=4326 or ref.spatialReference.factoryCode!=32630:
        raise ValueError('Expected source EPSG:4326 and reference EPSG:32630')
    rawarray=arcpy.RasterToNumPyArray(raw,nodata_to_value=255)
    rawcodes,rawcounts=np.unique(rawarray,return_counts=True)
    if not set(rawcodes.tolist())<={0,1,2,3,255}:
        raise ValueError('Reference is not raw categorical yearly water; stop')
    projected=str((out/'projected_reference_full_extent.tif').resolve())
    aligned=str((out/'jrc_2020_on_working_grid.tif').resolve())
    with arcpy.EnvManager(overwriteOutput=False,outputCoordinateSystem=ref.spatialReference,
              cellSize=ref.meanCellWidth,snapRaster=coverage,extent=ref.extent,mask=None):
        arcpy.management.ProjectRaster(source,projected,ref.spatialReference,'NEAREST',ref.meanCellWidth)
    # ProjectRaster can retain the full projected source envelope. Crop on its
    # already aligned grid, without another interpolation or category change.
    full=arcpy.Raster(projected)
    for cell in [full.meanCellWidth,full.meanCellHeight]:
        if not math.isclose(cell,ref.meanCellWidth,rel_tol=0,abs_tol=1e-7):
            raise ValueError('Projected cell spacing mismatch')
    for offset in [(ref.extent.XMin-full.extent.XMin)/ref.meanCellWidth,
                   (ref.extent.YMin-full.extent.YMin)/ref.meanCellHeight]:
        if not math.isclose(offset,round(offset),rel_tol=0,abs_tol=1e-7):
            raise ValueError('Projected grid not aligned with reference')
    crop=arcpy.RasterToNumPyArray(full,arcpy.Point(ref.extent.XMin,ref.extent.YMin),
                                  ref.width,ref.height,nodata_to_value=255)
    with arcpy.EnvManager(overwriteOutput=False):
        result=arcpy.NumPyArrayToRaster(crop,arcpy.Point(ref.extent.XMin,ref.extent.YMin),
                                          ref.meanCellWidth,ref.meanCellHeight,255)
        result.save(aligned)
    arcpy.management.DefineProjection(aligned,ref.spatialReference)
    r=arcpy.Raster(aligned)
    numbers=lambda v:[v.meanCellWidth,v.meanCellHeight,v.extent.XMin,v.extent.YMin,v.extent.XMax,v.extent.YMax]
    grid_match=((r.width,r.height,r.spatialReference.factoryCode)==(ref.width,ref.height,32630)
                and all(math.isclose(a,b,abs_tol=1e-7,rel_tol=0) for a,b in zip(numbers(r),numbers(ref))))
    if not grid_match:raise ValueError('Aligned grid mismatch; inspect saved output')
    j=arcpy.RasterToNumPyArray(r,nodata_to_value=255)
    if not set(np.unique(j).tolist())<={0,1,2,3,255}:raise ValueError('New category codes introduced')
    lc=arcpy.RasterToNumPyArray(ref,nodata_to_value=255)
    inside=lc!=255
    table={str(code):{str(w):int(np.count_nonzero((lc==code)&(j==w))) for w in [0,1,2,3,255]}
           for code in [0,11,21,31,41,51]}
    permanent=j==3;classified_water=lc==51
    groups=np.zeros(lc.shape,dtype=np.uint8)
    groups[inside]=1
    groups[inside&permanent&classified_water]=2
    groups[inside&permanent&~classified_water]=3
    groups[inside&~permanent&classified_water]=4
    groups[inside&np.isin(j,[0,255])]=5
    report={'grid_matches':grid_match,'raw_source_codes_counts':dict(zip(map(str,rawcodes.tolist()),rawcounts.tolist())),
            'raw_grid':{'crs':4326,'cell_width':raw.meanCellWidth,'cell_height':raw.meanCellHeight,
                        'width':raw.width,'height':raw.height},
            'cross_tab_lulc_rows_jrc_columns':table,
            'mapped_coverage_cells':int(inside.sum()),
            'jrc_permanent_cells_on_mapped_coverage':int((inside&permanent).sum()),
            'landcover_water_cells':int(classified_water.sum()),
            'diagnostic_group_counts':{str(k):int((groups==k).sum()) for k in range(6)},
            'cell_area_km2':ref.meanCellWidth*ref.meanCellHeight/1e6,
            'status':'Diagnostic comparison only; no final mask applied',
            'limitations':['JRC annual classification is not independent ground truth',
                           '2020 annual reference differs from 5 January 2020 snapshot',
                           'No observations is not dry land; wetlands remain a separate LULC category',
                           'Nearest-neighbour sampling to 12.5 m does not improve native 30 m information']}
    (out/'comparison.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    colors=['white','#e1e1d8','#2465ad','#8c510a','#dfb359','#b44da1']
    names=['Outside mapped coverage','Other mapped cells','Water in LULC + JRC permanent',
           'JRC permanent, LULC not water','LULC water, JRC not permanent','JRC no observations / NoData']
    fig,ax=plt.subplots(figsize=(12,7))
    ax.imshow(groups[::8,::8],cmap=ListedColormap(colors),norm=BoundaryNorm(np.arange(7)-.5,6),
              extent=[ref.extent.XMin/1000,ref.extent.XMax/1000,ref.extent.YMin/1000,ref.extent.YMax/1000],interpolation='nearest')
    ax.set(title='Water-reference comparison: LULC snapshot and JRC annual 2020',xlabel='UTM 30N easting (km)',ylabel='Northing (km)')
    ax.legend(handles=[Patch(color=c,label=t) for c,t in zip(colors,names)],loc='upper left',bbox_to_anchor=(1,1))
    fig.text(.02,.015,'Diagnostic disagreement map; not a final exclusion mask. Reference: EC JRC/Google; Pekel et al. (2016).',fontsize=9)
    fig.tight_layout(rect=[0,.03,1,1]);fig.savefig(out/'water_reference_comparison.png',dpi=180);plt.close(fig)
    print(json.dumps({k:report[k] for k in ['grid_matches','jrc_permanent_cells_on_mapped_coverage','landcover_water_cells','diagnostic_group_counts']}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['source','coverage','output_dir']:p.add_argument(arg)
    a=p.parse_args();compare(a.source,a.coverage,a.output_dir)
