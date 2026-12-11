from nhess_runtime import workspace_dir, local_path
"""Frozen-model descriptive comparison of self-reports, not independent ROC."""
from pathlib import Path
from collections import Counter
import csv,json,hashlib,math
import numpy as np
from osgeo import gdal,osr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=workspace_dir('NHESS_inventory_search_20261210_PRIVATE')
BASE=R.parent
OUT=R/'survey_susceptibility_crossing';OUT.mkdir(exist_ok=True)
INPUT=R/'survey_row_decisions_PRIVATE.csv'
rows=list(csv.DictReader(INPUT.open(encoding='utf-8-sig')))
paths={'flood':BASE/'NHESS_flood_reference/calculated','landslide':BASE/'NHESS_landslide_reference'}
groups={'flood_all':('flood','flood_descriptive_retained'),'flood_recall_year':('flood','flood_with_compatible_recall_year'),'flood_undated':('flood','flood_undated_sensitivity'),'landslide_all':('landslide','landslide_descriptive_retained')}
gdal.UseExceptions()
source=osr.SpatialReference();source.ImportFromEPSG(4326);source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
datasets={};prov=[]
for hazard,p in paths.items():
    for kind in ['index','classes']:
        fp=p/f'{hazard}_reference_{kind}.tif';ds=gdal.Open(str(fp));datasets[hazard,kind]=ds
        prov.append({'path':str(fp),'sha256':hashlib.sha256(fp.read_bytes()).hexdigest(),'size':list([ds.RasterXSize,ds.RasterYSize]),'geotransform':ds.GetGeoTransform()})
    assert datasets[hazard,'index'].GetGeoTransform()==datasets[hazard,'classes'].GetGeoTransform()
    assert datasets[hazard,'index'].GetProjection()==datasets[hazard,'classes'].GetProjection()
def sample(hazard,x,y):
    ds=datasets[hazard,'index'];dst=osr.SpatialReference(wkt=ds.GetProjection());dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    xx,yy,_=osr.CoordinateTransformation(source,dst).TransformPoint(x,y)
    c,r=gdal.ApplyGeoTransform(gdal.InvGeoTransform(ds.GetGeoTransform()),xx,yy);c=int(math.floor(c));r=int(math.floor(r))
    assert 0<=c<ds.RasterXSize and 0<=r<ds.RasterYSize
    b=ds.GetRasterBand(1);score=float(b.ReadAsArray(c,r,1,1)[0,0]);assert score!=b.GetNoDataValue() and 0<=score<=1
    b=datasets[hazard,'classes'].GetRasterBand(1);cls=int(b.ReadAsArray(c,r,1,1)[0,0]);assert 1<=cls<=5
    assert cls==min(5,int(score/0.2)+1),(score,cls)
    return r,c,score,cls
sampled=[];summary=[];classes=[]
for group,(hazard,flag) in groups.items():
    points=[]
    for row in rows:
        if row[flag]!='True':continue
        x=float(row['longitude_PRIVATE']);y=float(row['latitude_PRIVATE']);rr,cc,score,cls=sample(hazard,x,y)
        point={'group':group,'hazard':hazard,'audit_id_PRIVATE':row['audit_id'],'longitude_PRIVATE':x,'latitude_PRIVATE':y,'raster_row_PRIVATE':rr,'raster_column_PRIVATE':cc,'score':score,'index_class':cls,'recall_year':row['recall_year']}
        points.append(point);sampled.append(point)
    for unit in ['respondents','unique_coordinates','unique_cells']:
        if unit=='respondents':chosen=points
        else:
            key=(lambda p:(p['longitude_PRIVATE'],p['latitude_PRIVATE'])) if unit=='unique_coordinates' else (lambda p:(p['raster_row_PRIVATE'],p['raster_column_PRIVATE']))
            chosen=list({key(p):p for p in points}.values())
        values=np.array([p['score'] for p in chosen]);counts=Counter(p['index_class'] for p in chosen)
        summary.append({'group':group,'hazard':hazard,'unit':unit,'n':len(chosen),'mean_score':float(values.mean()),'median_score':float(np.median(values)),'min_score':float(values.min()),'max_score':float(values.max()),'classes_4_5_count':counts[4]+counts[5],'classes_4_5_percent':100*(counts[4]+counts[5])/len(chosen)})
        for cls in range(1,6):classes.append({'group':group,'hazard':hazard,'unit':unit,'index_class':cls,'count':counts[cls],'denominator':len(chosen),'percent':100*counts[cls]/len(chosen)})
    stat=list(csv.DictReader((paths[hazard]/'class_statistics.csv').open()))
    assert sum(int(s['cells']) for s in stat)==22496001
    for s in stat:classes.append({'group':group,'hazard':hazard,'unit':'domain_area','index_class':int(s['index_class']),'count':int(s['cells']),'denominator':22496001,'percent':float(s['percent_of_domain'])})
for name,data in [('sampled_responses_PRIVATE.csv',sampled),('group_summary.csv',summary),('class_distributions.csv',classes)]:
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
# Verify invariants against the preceding audit, without deriving eligibility from map scores.
expected={'flood_all':(81,76),'flood_recall_year':(76,73),'flood_undated':(5,3),'landslide_all':(22,22)}
for group,(responses,coords) in expected.items():
    assert next(x['n'] for x in summary if x['group']==group and x['unit']=='respondents')==responses
    assert next(x['n'] for x in summary if x['group']==group and x['unit']=='unique_coordinates')==coords
for group in groups:
    for unit in ['respondents','unique_coordinates','unique_cells','domain_area']:
        assert abs(sum(x['percent'] for x in classes if x['group']==group and x['unit']==unit)-100)<1e-8
plt.rcParams.update({'font.size':11,'pdf.fonttype':42,'ps.fonttype':42})
fig,axes=plt.subplots(2,1,figsize=(10,7),layout='constrained')
colours=plt.colormaps['viridis'](np.linspace(.12,.9,5))
panels=[('flood',[('flood_recall_year','unique_cells','Compatible recall year'),('flood_undated','unique_cells','No recall date'),('flood_all','unique_cells','All flood damage reports'),('flood_all','domain_area','Terrestrial domain')]),('landslide',[('landslide_all','unique_cells','Landslide damage reports'),('landslide_all','domain_area','Terrestrial domain')])]
for ax,(hazard,view) in zip(axes,panels):
    for j,(group,unit,label) in enumerate(view):
        cc=[x for x in classes if x['group']==group and x['unit']==unit];left=0
        for cls in range(1,6):
            value=next(x['percent'] for x in cc if x['index_class']==cls)
            ax.barh(j,value,left=left,color=colours[cls-1],edgecolor='white',height=.65,label=str(cls) if j==0 else None)
            if value>=12:ax.text(left+value/2,j,f'{value:.1f}%',ha='center',va='center',color='white' if cls<4 else 'black',fontsize=10)
            left+=value
    ax.set_yticks(range(len(view)),[lab+(f" (n={next(x['n'] for x in summary if x['group']==g and x['unit']==u)})" if u!='domain_area' else '') for g,u,lab in view]);ax.invert_yaxis();ax.set_xlim(0,100);ax.set_xlabel('Share (%)');ax.set_title('Flood susceptibility' if hazard=='flood' else 'Landslide susceptibility');ax.spines[['top','right']].set_visible(False)
fig.legend(handles=[plt.Rectangle((0,0),1,1,color=c) for c in colours],labels=['1 Very low','2 Low','3 Moderate','4 High','5 Very high'],loc='outside lower center',ncol=5,frameon=False)
fig.suptitle('Self-reported damage at interview/residence locations\nDistinct raster cells; descriptive comparison, not independent validation',fontsize=13)
fig.savefig(OUT/'survey_class_comparison.png',dpi=220);fig.savefig(OUT/'survey_class_comparison.pdf');plt.close(fig)
provenance={'input_decisions_sha256':hashlib.sha256(INPUT.read_bytes()).hexdigest(),'rasters':prov,'method':'containing pixel; no interpolation, snapping, relocation, buffer search or model tuning','units':'respondents; exact coordinate pairs; distinct raster cells','primary_spatial_summary':'unique_cells','groups_overlap':'flood recall-year and undated subsets constitute flood_all; 17 respondents report both hazards; do not sum across hazards','background':'fixed terrestrial domain class area, not non-damage or verified absence sample','independent_roc':False,'confidence_intervals':False,'interpretation':'self-reported damage at interview/residence, not verified event initiation or footprint','checks_passed':['expected group counts','valid scores and classes','five class shares sum to 100','domain 22496001 cells'],'source_files_modified':False}
(OUT/'provenance.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps([s for s in summary if s['unit']=='unique_cells'],ensure_ascii=False,indent=2))
