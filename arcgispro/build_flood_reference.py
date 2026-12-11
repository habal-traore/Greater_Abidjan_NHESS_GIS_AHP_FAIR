"""Build the author-adopted flood reference from one explicit scoring configuration.
CLI inputs only. The output is a relative index, not predictive validation.
"""
import argparse,json,hashlib,csv
from pathlib import Path

def build(config,slope,twi,landcover,river,road,domain,output):
 import arcpy,numpy as np
 cfg=json.loads(Path(config).read_text(encoding='utf-8'))
 if not cfg.get('author_scores_adopted'):raise ValueError('Reference scores must be explicitly adopted before this production step')
 if cfg['criteria_order']!=['TWI','Slope','Land cover','River distance','Road distance']:raise ValueError('Unexpected criterion order')
 weights=np.asarray(cfg['weights'],dtype=float);assert np.all(weights>=0) and np.isclose(weights.sum(),1,atol=1e-12)
 output=Path(output);output.mkdir(parents=True,exist_ok=False);ref=arcpy.Raster(str(domain));D=arcpy.RasterToNumPyArray(ref,nodata_to_value=255)==1;assert ref.spatialReference.factoryCode==32630;N=int(D.sum());assert N>0
 attrs=lambda r:[r.extent.XMin,r.extent.YMin,r.extent.XMax,r.extent.YMax,r.meanCellWidth,r.meanCellHeight]
 def read(path,fill):
  r=arcpy.Raster(str(path));assert (r.width,r.height,r.spatialReference.factoryCode)==(ref.width,ref.height,ref.spatialReference.factoryCode);assert np.allclose(attrs(r),attrs(ref),rtol=0,atol=1e-7);return arcpy.RasterToNumPyArray(r,nodata_to_value=fill)
 codes=np.empty((5,N),dtype=np.uint8);observed={}
 for i,name,path in [(0,'twi',twi),(1,'slope',slope),(3,'river',river),(4,'road',road)]:
  a=read(path,float('nan'));v=a[D];assert np.isfinite(v).all()
  if name=='slope':assert np.all((v>=0)&(v<=90))
  if name in ['river','road']:assert np.all(v>=0)
  breaks=np.asarray(cfg[name]['breaks']);assert len(breaks)==4 and np.all(np.diff(breaks)>0);ranks=np.searchsorted(breaks,v,side='right');score_values=np.asarray(cfg[name]['scores'],dtype=np.uint8);assert len(score_values)==5 and np.all((score_values>=1)&(score_values<=5));codes[i]=score_values[ranks];observed[name]={'minimum':float(v.min()),'maximum':float(v.max())};del a,v
 lc=read(landcover,255)[D];mapping={int(k):int(v) for k,v in cfg['landcover']['scores'].items()};unique=set(np.unique(lc).tolist());assert unique<=set(mapping),f'Unscored landcover codes: {unique-set(mapping)}';assert all(1<=v<=5 for v in mapping.values())
 for code,value in mapping.items():codes[2,lc==code]=value
 del lc
 index=np.empty(N,dtype=np.float64)
 for start in range(0,N,500000):
  end=min(start+500000,N);normalized=(codes[:,start:end].astype(float)-1)/4;index[start:end]=np.round(np.sum(normalized*weights[:,None],axis=0),cfg['numerical_rounding_decimals'])
 assert np.all((index>=0)&(index<=1));bounds=np.asarray(cfg['index_class_breaks']);classes=(np.searchsorted(bounds,index,side='right')+1).astype(np.uint8);counts=np.bincount(classes,minlength=6)[1:6];assert int(counts.sum())==N
 sample=np.linspace(0,N-1,min(10000,N),dtype=int);expected=np.round(np.sum(((codes[:,sample].astype(float)-1)/4)*weights[:,None],axis=0),cfg['numerical_rounding_decimals']);assert np.array_equal(index[sample],expected);del codes
 def save(values,name,fill):
  full=np.full(D.shape,fill,dtype=values.dtype);full[D]=values;r=arcpy.NumPyArrayToRaster(full,arcpy.Point(ref.extent.XMin,ref.extent.YMin),ref.meanCellWidth,ref.meanCellHeight,fill);path=output/name;r.save(str(path.resolve()));arcpy.management.DefineProjection(str(path),ref.spatialReference);stored=read(path,fill);assert np.array_equal(stored,full);return dict(filename=name,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
 rasters=[save(index.astype(np.float32),'flood_reference_index.tif',-9999.),save(classes,'flood_reference_classes.tif',255)]
 area=ref.meanCellWidth*ref.meanCellHeight/1e6;edges=[0]+cfg['index_class_breaks']+[1];rows=[dict(index_class=i+1,lower_inclusive=edges[i],upper_bound=edges[i+1],upper_inclusive=i==4,cells=int(counts[i]),area_km2=float(counts[i]*area),percent_of_domain=float(counts[i]/N*100)) for i in range(5)]
 with (output/'class_statistics.csv').open('w',encoding='utf-8',newline='') as h:w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 meta=dict(status='Author-adopted reference parameterisation, not independently validated prediction',configuration=cfg,configuration_sha256=hashlib.sha256(Path(config).read_bytes()).hexdigest(),domain_sha256=hashlib.sha256(Path(domain).read_bytes()).hexdigest(),input_filenames={'slope':Path(slope).name,'twi':Path(twi).name,'landcover':Path(landcover).name,'river':Path(river).name,'road':Path(road).name},domain_cells=N,domain_area_km2=N*area,index_min=float(index.min()),index_max=float(index.max()),observed_criteria=observed,rasters=rasters,classification_note='Classes derived from rounded float64 calculation; float32 display index must not be reclassified to reconstruct exact boundary classes',checks=['Input grid/CRS','Finite criteria and admissible slope','No unscored categories in domain','Class counts equal domain','10000-cell independent direct calculation','Stored raster pixels exact'],limitations=cfg['limitations'])
 (output/'provenance.json').write_text(json.dumps(meta,indent=2),encoding='utf-8');print(json.dumps({k:meta[k] for k in ['status','domain_cells','domain_area_km2','index_min','index_max','checks']}),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['config','slope','twi','landcover','river','road','domain','output']:p.add_argument(name)
 a=p.parse_args();build(a.config,a.slope,a.twi,a.landcover,a.river,a.road,a.domain,a.output)
