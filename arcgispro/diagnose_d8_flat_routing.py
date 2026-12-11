"""Controlled ASF D8 experiments; no changes to adopted terrain or AHP."""
from pathlib import Path
import json,time,sys
import numpy as np
from osgeo import gdal
import arcpy
from rebuild_adopted_terrain import compare

import argparse
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--filled',required=True);p.add_argument('--stored',required=True);p.add_argument('--fresh',required=True);p.add_argument('--output',required=True)
args=p.parse_args();source=Path(args.filled);old=Path(args.stored);baseline=Path(args.fresh);O=Path(args.output);O.mkdir(parents=True,exist_ok=True)
report={'source':'original ASF filled raster; unchanged','software':arcpy.GetInstallInfo(),'experiments':[], 'cause_established':False}
arcpy.CheckOutExtension('Spatial')
for name,factor,edge in [('serial_repeat','0','NORMAL'),('parallel_50','50%','NORMAL'),('forced_edge_control','0','FORCE')]:
    dest=O/(name+'.tif');t=time.monotonic()
    with arcpy.EnvManager(overwriteOutput=False,parallelProcessingFactor=factor,compression='LZW'):
        if not dest.exists():arcpy.sa.FlowDirection(str(source),edge,None,'D8').save(str(dest))
    entry={'name':name,'parallel_processing_factor':factor,'edge':edge,'seconds':time.monotonic()-t,'against_stored':compare(dest,old),'against_serial_replay':compare(dest,baseline),'messages':arcpy.GetMessages()}
    report['experiments'].append(entry)
    (O/'controlled_runs_PRIVATE.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(entry),flush=True)
arcpy.CheckInExtension('Spatial')

# Local gradients and trace endpoints for all differing interior cells.
zds=gdal.Open(str(source));ods=gdal.Open(str(old));nds=gdal.Open(str(baseline))
z=zds.ReadAsArray();a=ods.ReadAsArray();b=nds.ReadAsArray();valid=z!=zds.GetRasterBand(1).GetNoDataValue()
h,w=z.shape;diff=(a!=b)&valid&(a!=ods.GetRasterBand(1).GetNoDataValue())&(b!=nds.GetRasterBand(1).GetNoDataValue())
interior=diff.copy();interior[[0,-1],:]=False;interior[:,[0,-1]]=False
rr,cc=np.nonzero(interior);offsets={1:(0,1),2:(1,1),4:(1,0),8:(1,-1),16:(0,-1),32:(-1,-1),64:(-1,0),128:(-1,1)}
classification={}
for label,dirs in [('stored',a),('fresh',b)]:
    equal=down=up=missing=0
    for code,(dr,dc) in offsets.items():
        sel=dirs[rr,cc]==code;r=rr[sel];c=cc[sel];ok=valid[r+dr,c+dc];delta=z[r+dr,c+dc].astype(float)-z[r,c]
        equal+=int(((delta==0)&ok).sum());down+=int(((delta<0)&ok).sum());up+=int(((delta>0)&ok).sum());missing+=int((~ok).sum())
    classification[label]={'equal_elevation_destination':equal,'lower_destination':down,'higher_destination':up,'NoData_destination':missing}

# Trace a fixed, evenly spaced sample of differences, keeping plateaus exact.
# Stop at first lower elevation, invalid boundary, higher elevation, or a cycle.
indices=np.linspace(0,len(rr)-1,min(3000,len(rr)),dtype=int)
samples=[]
def trace(dirs,r,c):
    elevation=z[r,c];seen=set();steps=0
    while True:
        idx=r*w+c
        if idx in seen:return {'status':'cycle','steps':steps}
        seen.add(idx);code=int(dirs[r,c]);off=offsets.get(code)
        if off is None:return {'status':'undefined_direction','steps':steps,'code':code}
        dr,dc=off;r+=dr;c+=dc;steps+=1
        if r<0 or r>=h or c<0 or c>=w or not valid[r,c]:return {'status':'boundary_or_NoData','steps':steps}
        if z[r,c]<elevation:return {'status':'lower_elevation_reached','steps':steps,'outlet_cell':int(r*w+c)}
        if z[r,c]>elevation:return {'status':'higher_elevation','steps':steps}
        if steps>h*w:return {'status':'trace_limit','steps':steps}
for i in indices:
    r=int(rr[i]);c=int(cc[i]);samples.append({'cell':int(r*w+c),'stored':trace(a,r,c),'fresh':trace(b,r,c)})
counts={label:{} for label in ['stored','fresh']}
for row in samples:
    for label in counts:
        key=row[label]['status'];counts[label][key]=counts[label].get(key,0)+1
both=[s for s in samples if s['stored']['status']==s['fresh']['status']=='lower_elevation_reached']
same=sum(s['stored']['outlet_cell']==s['fresh']['outlet_cell'] for s in both)
report['flat_diagnostics']={'all_different_valid_cells':int(diff.sum()),'interior_different_cells':len(rr),'different_outer_border_cells':int(diff.sum()-interior.sum()),'destinations':classification,'fixed_systematic_sample_n':len(samples),'sample_trace_outcomes':counts,'both_reach_lower_n':len(both),'same_first_lower_cell_n':same,'different_first_lower_cell_n':len(both)-same,'sample_is_not_statistical_independent_validation':True}
(O/'flat_trace_samples_PRIVATE.json').write_text(json.dumps(samples,indent=2))
(O/'controlled_runs_PRIVATE.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report['flat_diagnostics']),flush=True)
