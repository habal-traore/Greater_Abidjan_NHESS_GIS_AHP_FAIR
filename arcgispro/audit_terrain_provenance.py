"""Summarise terrain metadata without publishing local paths or source rasters.
CLI: python audit_terrain_provenance.py source_data_directory output_directory
"""
import sys,json,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
def run(source,output):
 import arcpy,numpy as np
 root=Path(source);out=Path(output);out.mkdir(parents=True,exist_ok=True)
 granules=[]
 for p in sorted((root/'MNT/Asf alaska DEM').glob('*/*.iso.xml')):
  tree=ET.parse(p);sources=[e.text.strip() for e in tree.getroot().iter() if e.text and e.text.strip().startswith('DEM used for terrain correction:')]
  granules.append(dict(id=p.stem.replace('.iso',''),metadata_filename=p.name,metadata_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),dem_source_statements=list(dict.fromkeys(sources))))
 steps=[]
 for p in sorted((root/'TWI/TWI_New').glob('*.tif.xml')):
  for el in ET.parse(p).getroot().iter('Process'):
   text=(el.text or '').strip();prefix=text.split(' "F:')[0]
   # Output path is unnecessary for the reproducible formula description.
   if prefix==text and ':\\' in prefix:prefix=text.split(' "')[0]
   steps.append(dict(metadata_filename=p.name,operation=prefix,process_date=el.attrib.get('Date'),metadata_sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 slope1=root/'Slope/Slope_New/4-Pente_degre.tif';slope2=root/'TWI/TWI_New/4-Pente_degre.tif'
 a=arcpy.Raster(str(slope1));b=arcpy.Raster(str(slope2));aa=arcpy.RasterToNumPyArray(a,nodata_to_value=-9999.);bb=arcpy.RasterToNumPyArray(b,nodata_to_value=-9999.)
 grids=np.allclose([a.extent.XMin,a.extent.YMin,a.meanCellWidth,a.meanCellHeight],[b.extent.XMin,b.extent.YMin,b.meanCellWidth,b.meanCellHeight],atol=1e-7,rtol=0) and (a.width,a.height)==(b.width,b.height)
 identical=bool(grids and np.array_equal(aa,bb));del aa,bb
 assert identical,'Reference slope differs from historical TWI-chain slope'
 rasters=[]
 for p in [root/'MNT/MNT_GA_12-5_ALOS_PALSAR.tif',root/'TWI/TWI_New/8-TWI.tif',slope1]:
  r=arcpy.Raster(str(p));rasters.append(dict(filename=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),width=r.width,height=r.height,epsg=r.spatialReference.factoryCode,cell_width=r.meanCellWidth,cell_height=r.meanCellHeight))
 result=dict(granules=granules,processing_steps=steps,rasters=rasters,reference_slope_equals_twi_chain_slope=identical,established=['Six local ASF RTC metadata files identify SRTMGL1 30 m, with additional ASF corrections (June 2015 version 1.1)','Saved Fill history names MNT_GA_12-5_ALOS_PALSAR.tif as input','Planar slope in degrees with z-factor 1 on filled terrain','TWI history: radians=slope_degrees*(3.14/180); denominator=tan(radians) if radians>0 else 0.001; numerator=(flow_accumulation+1)*12.499754749024397; TWI=ln(numerator/denominator)','Active continuous slope pixels equal the TWI-chain slope pixels'],not_established=['Exact source-granule membership and resampling of the final elevation mosaic','Full original elevation mosaic construction history','Independent elevation or hydrological-derivative accuracy','Current redistribution terms applicable to each source and derived raster'],interpretation='12.5 m is a sampled grid spacing, not evidence for a new native 12.5 m ALOS-derived elevation measurement; do not identify this source as AW3D30 solely from the JAXA attribution')
 # Test the recovered final TWI formula on deterministic valid-cell positions.
 r=arcpy.Raster(str(root/'TWI/TWI_New/8-TWI.tif'));v=arcpy.RasterToNumPyArray(r,nodata_to_value=-9999.).ravel()
 valid=np.flatnonzero(np.isfinite(v)&(v!=-9999.));pos=valid[np.linspace(0,len(valid)-1,min(10000,len(valid)),dtype=int)];observed=v[pos].astype(float);del v,valid
 sample={}
 for key,filename in [('accumulation','3-Accumulation_flux.tif'),('slope','4-Pente_degre.tif'),('numerator','7-Accumulation_flux_ajusté.tif'),('denominator','6-Tangente_pente.tif')]:
  rr=arcpy.Raster(str(root/'TWI/TWI_New'/filename));assert (rr.width,rr.height)==(r.width,r.height)
  aa=arcpy.RasterToNumPyArray(rr).ravel();sample[key]=aa[pos].astype(float);del aa
 expected=np.log(sample['numerator']/sample['denominator']);assert np.allclose(observed,expected,rtol=1e-5,atol=1e-5)
 radians=sample['slope']*3.14/180;den=np.where(radians>0,np.tan(radians),.001);num=(sample['accumulation']+1)*12.499754749024397
 assert np.allclose(sample['denominator'],den,rtol=1e-5,atol=1e-6)
 assert np.allclose(sample['numerator'],num,rtol=1e-5,atol=1e-5)
 result['twi_formula_check']={'sample_n':len(pos),'sampling':'Evenly spaced row-major positions among finite TWI cells; not independent observations','max_abs_difference_final_log':float(np.max(np.abs(expected-observed))),'max_abs_denominator_difference':float(np.max(np.abs(sample['denominator']-den))),'max_abs_numerator_difference':float(np.max(np.abs(sample['numerator']-num))),'checks':'Saved intermediates and final TWI agree with recovered formulas at stated floating-point tolerances; not an independent terrain reconstruction'}
 # Guard against exposing local paths in the portable metadata report.
 text=json.dumps(result,indent=2,ensure_ascii=True)
 import re
 assert not re.search(r'[A-Za-z]:[\\/]',text),'Unexpected local path in public metadata'
 (out/'terrain_provenance_audit.json').write_text(text,encoding='utf-8');print(json.dumps({'granules':len(granules),'slope_pixels_identical':identical,'history_steps':len(steps)}),flush=True)
if __name__=='__main__':run(sys.argv[1],sys.argv[2])
