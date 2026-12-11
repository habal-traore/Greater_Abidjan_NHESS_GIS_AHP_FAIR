"""Compare population products on an adopted mask with count-conserving centre assignment.
No raster count interpolation or ground-truth accuracy claim. CLI inputs only.
"""
import argparse,json,math,csv,hashlib
from pathlib import Path

def compare(meta,worldpop,domain,output):
 import arcpy,numpy as np
 from pyproj import Transformer
 from scipy.stats import spearmanr
 output=Path(output);output.mkdir(parents=True,exist_ok=False);ref=arcpy.Raster(str(domain));D=arcpy.RasterToNumPyArray(ref,nodata_to_value=255)==1;assert ref.spatialReference.factoryCode==32630
 inverse=Transformer.from_crs(32630,4326,always_xy=True);forward=Transformer.from_crs(4326,32630,always_xy=True)
 xx=np.linspace(ref.extent.XMin,ref.extent.XMax,101);yy=np.linspace(ref.extent.YMin,ref.extent.YMax,101);x=np.r_[xx,xx,np.repeat(ref.extent.XMin,101),np.repeat(ref.extent.XMax,101)];y=np.r_[np.repeat(ref.extent.YMin,101),np.repeat(ref.extent.YMax,101),yy,yy];lon,lat=inverse.transform(x,y)
 step=.01;xmin=math.floor(min(lon)/step)*step;ymin=math.floor(min(lat)/step)*step;xmax=math.ceil(max(lon)/step)*step;ymax=math.ceil(max(lat)/step)*step;nx=round((xmax-xmin)/step);ny=round((ymax-ymin)/step);vectors=[];supports=[];summaries=[]
 for label,path in [('Meta',meta),('WorldPop',worldpop)]:
  r=arcpy.Raster(str(path));assert r.spatialReference.factoryCode==4326;dx,dy=r.meanCellWidth,r.meanCellHeight
  x0=r.extent.XMin+math.floor((xmin-r.extent.XMin)/dx)*dx;y0=r.extent.YMin+math.floor((ymin-r.extent.YMin)/dy)*dy;nc=math.ceil((xmax-x0)/dx);nr=math.ceil((ymax-y0)/dy)
  a=arcpy.RasterToNumPyArray(r,arcpy.Point(x0,y0),nc,nr).astype(float);v=np.isfinite(a);nd=r.noDataValue
  if nd is not None and np.isfinite(nd):v &= a!=nd
  i,j=np.nonzero(v);values=a[i,j];assert np.all(values>=0);lo=x0+(j+.5)*dx;la=y0+(nr-i-.5)*dy;del a
  gx,gy=forward.transform(lo,la);cols=np.floor((gx-ref.extent.XMin)/ref.meanCellWidth).astype(int);rows=np.floor((ref.extent.YMax-gy)/ref.meanCellHeight).astype(int);inside=(cols>=0)&(cols<ref.width)&(rows>=0)&(rows<ref.height);chosen=np.zeros(len(values),dtype=bool);chosen[inside]=D[rows[inside],cols[inside]]
  ix=np.floor((lo[chosen]-xmin)/step).astype(int);iy=np.floor((la[chosen]-ymin)/step).astype(int);codes=iy*nx+ix;assert ((codes>=0)&(codes<nx*ny)).all();z=np.bincount(codes,weights=values[chosen],minlength=nx*ny);support=np.bincount(codes,minlength=nx*ny);assert np.isclose(z.sum(),values[chosen].sum(),rtol=1e-12)
  vectors.append(z);supports.append(support);summaries.append(dict(product=label,filename=Path(path).name,valid_native_cells_assigned=int(chosen.sum()),native_domain_total=float(values[chosen].sum()),aggregated_total=float(z.sum()),cell_degrees=[dx,dy],nodata=str(nd)))
 m,w=vectors;ms,ws=supports
 def metrics(mask):
  a,b=m[mask],w[mask]
  if len(a)<2:raise ValueError('Not enough matched bins')
  return dict(bins=int(mask.sum()),pearson=float(np.corrcoef(a,b)[0,1]),spearman=float(spearmanr(a,b).statistic),mae_people_per_bin=float(np.abs(a-b).mean()),rmse_people_per_bin=float(np.sqrt(((a-b)**2).mean())))
 common=(ms>0)&(ws>0);union=(m>0)|(w>0);positive=(m>0)&(w>0)
 payload=dict(status='Product agreement on author-adopted terrestrial domain; not independent validation',bin_degrees=step,bounds=[xmin,ymin,xmax,ymax],sources=summaries,common_native_support_bins=metrics(common),union_positive_bins_zero_or_missing_mixed=metrics(union),both_positive_bins=metrics(positive),meta_positive_without_worldpop_positive=int(((m>0)&(w==0)).sum()),worldpop_positive_without_meta_positive=int(((w>0)&(m==0)).sum()),percent_total_difference_worldpop_relative_to_meta=float((w.sum()-m.sum())/m.sum()*100),domain_mask_sha256=hashlib.sha256(Path(domain).read_bytes()).hexdigest(),checks=['Native counts conserved per product','Same adopted domain, source-cell centre assignment','Missing-support bins explicitly distinguished'],caveats=['Different native cell sizes cause boundary assignment differences','Meta reference-year/version confirmation pending','WorldPop national total UN-adjusted; Meta adjustment basis unconfirmed','Bins with absent source values are not observed zero population','Agreement/correlation does not establish accuracy or quantify mobile-penetration bias'])
 (output/'comparison.json').write_text(json.dumps(payload,indent=2),encoding='utf-8')
 with (output/'common_grid_counts.csv').open('w',encoding='utf-8',newline='') as h:
  writer=csv.writer(h);writer.writerow(['bin_id','meta_estimated_people','worldpop_estimated_people','meta_valid_native_cells','worldpop_valid_native_cells'])
  for k in np.flatnonzero((ms>0)|(ws>0)):writer.writerow([int(k),float(m[k]),float(w[k]),int(ms[k]),int(ws[k])])
 print(json.dumps(payload),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['meta','worldpop','domain','output']:p.add_argument(name)
 a=p.parse_args();compare(a.meta,a.worldpop,a.domain,a.output)
