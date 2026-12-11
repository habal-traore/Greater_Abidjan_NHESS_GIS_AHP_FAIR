"""One-factor weight sensitivity on adopted reference grids.
CLI: python reference_sensitivity.py input_paths.json output_directory
Perturbations are deterministic stress tests, not uncertainty probabilities.
"""
import sys,json,csv,hashlib
from pathlib import Path
def run(inputs,output):
 import arcpy,numpy as np
 cfg=json.loads(Path(inputs).read_text(encoding='utf-8'));out=Path(output);out.mkdir(exist_ok=True,parents=True)
 ref=arcpy.Raster(cfg['domain']);D=arcpy.RasterToNumPyArray(ref,nodata_to_value=255)==1;N=int(D.sum());area=ref.meanCellWidth*ref.meanCellHeight/1e6
 def read(path):
  r=arcpy.Raster(str(path));assert (r.width,r.height,r.spatialReference.factoryCode)==(ref.width,ref.height,32630)
  assert np.allclose([r.extent.XMin,r.extent.YMin,r.meanCellWidth,r.meanCellHeight],[ref.extent.XMin,ref.extent.YMin,ref.meanCellWidth,ref.meanCellHeight],atol=1e-7,rtol=0)
  return arcpy.RasterToNumPyArray(r)[D]
 raw={key:read(cfg[key]) for key in ['slope','twi','landcover','river','road']}
 rows=[];transitions=[];scenarios=[]
 for phenomenon,order in [('flood',['twi','slope','landcover','river','road']),('landslide',['slope','twi','landcover'])]:
  spec=json.loads(Path(cfg[phenomenon+'_config']).read_text(encoding='utf-8'));weights=np.asarray(spec['weights'],dtype=float);assert np.isclose(weights.sum(),1)
  codes=np.empty((len(order),N),dtype='uint8')
  for j,key in enumerate(order):
   v=raw[key]
   if key=='landcover':
    mapping={int(k):int(s) for k,s in spec['landcover']['scores'].items()};assert set(np.unique(v).tolist())<=set(mapping)
    for k,s in mapping.items():codes[j,v==k]=s
   else:
    assert np.isfinite(v).all();codes[j]=np.asarray(spec[key]['scores'],dtype='uint8')[np.searchsorted(spec[key]['breaks'],v,side='right')]
  assert np.isin(codes,[1,2,3,4,5]).all()
  def calculate(w):
   result=np.zeros(N,dtype='float64')
   for j,weight in enumerate(w):result+=weight*(codes[j].astype('float64')-1)/4
   np.round(result,spec['numerical_rounding_decimals'],out=result);assert np.all((result>=0)&(result<=1))
   return result,(np.searchsorted(spec['index_class_breaks'],result,side='right')+1).astype('uint8')
  base,baseline=calculate(weights);stored=read(cfg[phenomenon+'_classes']);assert np.array_equal(stored,baseline),'Reconstructed reference differs from adopted raster';del stored
  definitions=[('reference','reference',weights.copy())]
  for j,key in enumerate(order):
   for factor in [.8,1.2]:
    v=weights.copy();v[j]*=factor;v/=v.sum();definitions.append((key+('_minus20' if factor<1 else '_plus20'),'weight_perturbation',v))
   v=weights.copy();v[j]=0;v/=v.sum();definitions.append(('without_'+key,'criterion_removal',v))
  if phenomenon=='landslide':definitions += [('manuscript_weights','historical_weights',np.array([.487,.435,.078])),('applied_weights','historical_weights',np.array([.5,.3,.2]))]
  for name,kind,values in definitions:
   score,classes=calculate(values);counts=np.bincount(classes,minlength=6)[1:6];assert int(counts.sum())==N
   matrix=np.bincount((baseline.astype('int64')-1)*5+classes-1,minlength=25).reshape(5,5);assert int(matrix.sum())==N
   high=classes>=4;bh=baseline>=4;union=int(np.count_nonzero(high|bh));intersection=int(np.count_nonzero(high&bh))
   change=float(np.mean(classes!=baseline)*100);mae=float(np.mean(np.abs(score-base)));rmse=float(np.sqrt(np.mean((score-base)**2)))
   if name=='reference':assert change==0 and mae==0 and rmse==0
   row=dict(phenomenon=phenomenon,scenario=name,kind=kind,cells=N,class_changed_percent=change,mean_absolute_index_difference=mae,index_rmse=rmse,upper_intervals_area_km2=float(counts[3:].sum()*area),upper_intervals_percent=float(counts[3:].sum()/N*100),upper_intervals_jaccard=intersection/union if union else 1.)
   for k,n in enumerate(counts,1):row[f'class_{k}_percent']=float(n/N*100)
   rows.append(row);scenarios.append(dict(phenomenon=phenomenon,scenario=name,criterion_order=order,weights=values.tolist(),kind=kind))
   for a in range(5):
    for b in range(5):transitions.append(dict(phenomenon=phenomenon,scenario=name,reference_class=a+1,scenario_class=b+1,cells=int(matrix[a,b])))
   print(phenomenon,name,round(change,4),'percent classes changed',flush=True)
  del codes,base,baseline
 for name,rr in [('reference_sensitivity.csv',rows),('class_transition_counts.csv',transitions)]:
  with (out/name).open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=rr[0]);w.writeheader();w.writerows(rr)
 provenance=dict(domain_cells=N,domain_area_km2=N*area,design='Multiply one reference weight by 0.8 or 1.2 and renormalise all weights; omit one criterion and renormalise remaining weights; compare two historical landslide vectors with all other settings fixed',perturbation_meaning='Author-selected diagnostic magnitude, not an empirical uncertainty interval or alternative pairwise-judgement matrix',fixed='Adopted domain, level2 land-cover score mappings, score directions, terrain bins, class boundaries',scenarios=scenarios,checks=['Input grids match domain','Reference classes reconstructed exactly for both phenomena','All values finite and in [0,1]','Class and transition totals conserve all domain cells','Reference change and error exactly zero'],limitations=['No predictive validation or claim of improved accuracy','Weight sensitivity conditional on adopted score rules','Excluded cells remain excluded; no local renormalisation','Removal tests change the model specification; not proof of causal contribution'],config_sha256={k:hashlib.sha256(Path(cfg[k]).read_bytes()).hexdigest() for k in ['flood_config','landslide_config']})
 (out/'sensitivity_provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
if __name__=='__main__':run(sys.argv[1],sys.argv[2])
