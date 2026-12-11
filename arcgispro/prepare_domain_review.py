"""Prepare review states, NOT an approved model mask or susceptibility result.

Positive JRC permanent class 3 is a candidate water exclusion. JRC 0/255 do not
automatically exclude independently mapped land. Seasonal water, unresolved water
and unknown LULC remain separate; wetlands are not excluded as a whole category.
"""
import argparse
import json
from pathlib import Path


LABELS={0:'Outside mapped coverage',1:'Candidate land: criteria available',
        2:'JRC permanent water: candidate exclusion',3:'Mapped water: JRC seasonal',
        4:'Mapped water: unresolved permanence',5:'Unknown land cover',
        6:'Candidate land: missing criterion data'}


def prepare(landcover,water,twi,slope,river,road,output_dir):
    import arcpy
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap,BoundaryNorm
    from matplotlib.patches import Patch
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=False)
    ref=arcpy.Raster(landcover)
    def read(path,fill):
        r=arcpy.Raster(path)
        if (r.width,r.height,r.spatialReference.factoryCode)!=(ref.width,ref.height,32630):
            raise ValueError('Grid dimensions/CRS mismatch')
        attrs=lambda v:[v.extent.XMin,v.extent.YMin,v.extent.XMax,v.extent.YMax,v.meanCellWidth,v.meanCellHeight]
        if not np.allclose(attrs(r),attrs(ref),rtol=0,atol=1e-7):raise ValueError('Grid mismatch')
        return arcpy.RasterToNumPyArray(r,nodata_to_value=fill)
    lc=read(landcover,255);j=read(water,255)
    if not set(np.unique(lc).tolist())<={0,11,21,31,41,51,255}:raise ValueError('Unknown LULC codes')
    if not set(np.unique(j).tolist())<={0,1,2,3,255}:raise ValueError('Unknown JRC codes')
    inside=lc!=255
    states=np.zeros(lc.shape,dtype=np.uint8)
    candidate=np.isin(lc,[11,21,31,41])&(j!=3)
    states[candidate]=1
    states[inside&(j==3)]=2
    states[(lc==51)&(j==2)]=3
    states[(lc==51)&np.isin(j,[0,1,255])]=4
    states[lc==0]=5
    all_valid=np.ones(lc.shape,dtype=bool);availability={}
    for name,path in [('twi',twi),('slope',slope),('river',river),('road',road)]:
        values=read(path,float('nan'))
        valid=np.isfinite(values)
        if name=='slope' and np.any(((values<0)|(values>90))&valid&candidate):
            raise ValueError('Invalid slope on candidate land')
        if name in ['river','road'] and np.any((values<0)&valid&candidate):
            raise ValueError('Negative distance on candidate land')
        availability[name]={'missing_on_candidate_land':int((candidate&~valid).sum()),
                            'missing_on_all_mapped_coverage':int((inside&~valid).sum())}
        all_valid &= valid
        del values
    states[candidate&~all_valid]=6
    output=out/'domain_review_states.tif'
    with arcpy.EnvManager(overwriteOutput=False):
        r=arcpy.NumPyArrayToRaster(states,arcpy.Point(ref.extent.XMin,ref.extent.YMin),
                                  ref.meanCellWidth,ref.meanCellHeight,255)
        r.save(str(output.resolve()))
    arcpy.management.DefineProjection(str(output),ref.spatialReference)
    saved=read(str(output),255)
    if not np.array_equal(saved,states):raise ValueError('Stored domain states mismatch')
    area=ref.meanCellWidth*ref.meanCellHeight/1e6
    counts={str(k):{'label':v,'cells':int((states==k).sum()),
                    'area_km2':int((states==k).sum())*area} for k,v in LABELS.items()}
    payload={'status':'Domain review only; not final mask; no susceptibility scores',
             'states':counts,'criterion_availability':availability,
             'mapped_coverage_cells':int(inside.sum()),
             'partition_matches_coverage':sum(v['cells'] for k,v in counts.items() if k!='0')==int(inside.sum()),
             'limitations':['Seasonal and unresolved water still need explicit treatment/scoring',
                            'JRC 0/255 do not establish dry land or automatic exclusion',
                            'Permanent water is annual JRC 2020 reference, not ground truth',
                            'Candidate land areas are not final published denominators']}
    if not payload['partition_matches_coverage']:raise ValueError('Partition mismatch')
    (out/'domain_review.json').write_text(json.dumps(payload,indent=2),encoding='utf-8')
    colors=['white','#8baa72','#2669ac','#f2ca63','#dd8e40','#b64aa1','#d33038']
    fig,ax=plt.subplots(figsize=(12,7))
    ax.imshow(states[::8,::8],cmap=ListedColormap(colors),norm=BoundaryNorm(np.arange(8)-.5,7),
              extent=[ref.extent.XMin/1000,ref.extent.XMax/1000,ref.extent.YMin/1000,ref.extent.YMax/1000],interpolation='nearest')
    ax.set(title='Provisional domain states for review',xlabel='UTM 30N easting (km)',ylabel='Northing (km)')
    ax.legend(handles=[Patch(color=c,label=LABELS[k]) for k,c in enumerate(colors)],loc='upper left',bbox_to_anchor=(1,1))
    fig.text(.02,.015,'Review map only; no final mask applied. Water reference: EC JRC/Google; Pekel et al. (2016).',fontsize=9)
    fig.tight_layout(rect=[0,.03,1,1]);fig.savefig(out/'domain_review.png',dpi=180);plt.close(fig)
    print(json.dumps(payload))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['landcover','water','twi','slope','river','road','output_dir']:p.add_argument(arg)
    a=p.parse_args();prepare(a.landcover,a.water,a.twi,a.slope,a.river,a.road,a.output_dir)
