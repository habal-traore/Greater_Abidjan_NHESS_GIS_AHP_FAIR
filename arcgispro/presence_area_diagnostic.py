"""Exploratory presence-area curve for documentary records, not final ROC.

CLI: python presence_area_diagnostic.py CONFIG.local.json
Uses a fixed source selection and all valid domain cells, not assumed absences.
No parameter calibration, confidence interval or predictive validation claim.
"""
from pathlib import Path
import json,csv,hashlib,sys

def run(config_path):
 import arcpy
 import numpy as np
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 cp=Path(config_path).resolve();cfg=json.loads(cp.read_text(encoding='utf-8'))
 def path(key):
  p=Path(cfg[key]);return p if p.is_absolute() else (cp.parent/p).resolve()
 out=path('output');out.mkdir(parents=True,exist_ok=False)
 ledger=json.loads(path('support_ledger').read_text(encoding='utf-8'))
 selected=[r for r in ledger if r['source']==cfg['source'] and r['flood_candidate_after_subtype_screen'] and r['domain_state']=='included']
 assert len(selected)==cfg['expected_records'], 'Fixed source selection changed; review before rerun'
 domain=arcpy.Raster(str(path('domain')));raster=arcpy.Raster(str(path('flood_index')))
 assert domain.spatialReference.factoryCode==raster.spatialReference.factoryCode==32630
 assert (domain.width,domain.height)==(raster.width,raster.height)
 assert all(abs(a-b)<1e-8 for a,b in [(domain.meanCellWidth,raster.meanCellWidth),(domain.meanCellHeight,raster.meanCellHeight),(domain.extent.XMin,raster.extent.XMin),(domain.extent.YMax,raster.extent.YMax)])
 mask=arcpy.RasterToNumPyArray(domain)==1
 image=arcpy.RasterToNumPyArray(raster,nodata_to_value=-9999)
 values=image[mask];assert np.isfinite(values).all() and (values>=0).all() and (values<=1).all()
 scores=np.array([image[r['row'],r['column']] for r in selected])
 assert np.all(scores==np.array([r['flood_index'] for r in selected]))
 distinct,counts=np.unique(values,return_counts=True)
 thresholds=distinct[::-1]; area=np.cumsum(counts[::-1])/len(values)
 captured=np.array([np.sum(scores>=t)/len(scores) for t in thresholds])
 x=np.r_[0,area];y=np.r_[0,captured]
 integral=float(np.trapezoid(y,x))
 positions=np.searchsorted(distinct,scores)
 assert np.all(distinct[positions]==scores)
 ranks=(np.r_[0,np.cumsum(counts)][positions]+0.5*counts[positions])/len(values)
 assert abs(integral-float(ranks.mean()))<1e-10
 with (out/'presence_area_curve.csv').open('w',newline='',encoding='utf-8') as f:
  w=csv.writer(f);w.writerow(['threshold_inclusive','fraction_domain_area_at_or_above','fraction_candidate_records_at_or_above'])
  w.writerow(['above_maximum',0,0]);w.writerows(zip(thresholds.tolist(),area.tolist(),captured.tolist()))
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
 fig,ax=plt.subplots(figsize=(6,5));ax.plot(x,y,color='#0072B2',lw=2,label=f"{cfg['source']}: {len(scores)} candidate records")
 ax.plot([0,1],[0,1],color='#666666',ls='--',label='Equal fractions reference')
 ax.set(xlim=(0,1),ylim=(0,1),xlabel='Fraction of terrestrial domain at or above threshold',ylabel='Fraction of candidate records at or above threshold',title='Exploratory presence–area diagnostic')
 ax.legend(loc='lower right',fontsize=8);ax.grid(alpha=.2)
 fig.text(.5,.015,'Unreconciled records; no verified absences; not final predictive validation.',ha='center',fontsize=8)
 fig.tight_layout(rect=(0,.035,1,1));fig.savefig(out/'presence_area_diagnostic.png',dpi=180);fig.savefig(out/'presence_area_diagnostic.pdf');plt.close(fig)
 def sha(p):
  h=hashlib.sha256()
  with p.open('rb') as f:
   for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
  return h.hexdigest()
 report={'source':cfg['source'],'candidate_records':len(selected),'source_selection':'All runoff/flood candidates from fixed source, included in adopted domain; not selected by index values.','author_copy_confirmation':'Author confirms audited 19-point CATNAT copy is the verified copy; specific site Koumassi confirmed for CATNAT:12 on 2026-12-05.','domain_cells':int(len(values)),'comparison':'All included equal-area terrestrial cells; background, not confirmed non-flood observations.','integral_presence_area_curve':integral,'pairwise_rank_identity_check':True,'evaluation_status':'Exploratory diagnostic of unreconciled records, not final reviewer ROC or presence-absence predictive accuracy.','equal_weighting':'One vote per source notice; this is not a claim of independent event units.','confidence_interval':None,'limitations':['Site-to-report linkage, chronology and event independence remain unresolved.','Reporting and location bias are not corrected.','No invented positional-error buffers; no point moved.','No model, weight, score or class boundary selected using this diagnostic.','No verified absence sample or temporal prediction test.'],'sha256':{k:sha(path(k)) for k in ['domain','flood_index','support_ledger']}}
 (out/'presence_area_diagnostic.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 print(json.dumps(report));return report

if __name__=='__main__':run(sys.argv[1])
