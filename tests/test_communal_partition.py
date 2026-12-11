"""Synthetic GIS regression: gaps, overlaps and domain exclusions stay distinct."""
import unittest,tempfile,json,sys
from pathlib import Path
from unittest.mock import patch
try:
 import numpy as np
 from osgeo import gdal,ogr,osr
 HAS_GIS=True
except ImportError:
 HAS_GIS=False
if HAS_GIS:
 try:
  import communal_susceptibility as tool
 except ImportError:
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/python'))
  import communal_susceptibility as tool

@unittest.skipUnless(HAS_GIS,'Optional GIS dependencies GDAL and numpy are required')
class PartitionTest(unittest.TestCase):
 def test_overlap_gap_and_excluded_cell_are_not_reallocated(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);sr=osr.SpatialReference();sr.ImportFromEPSG(32630);sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);gt=(0,1,0,3,0,-1)
   arrays={'domain':np.array([[1,1,1,1],[1,1,1,1],[1,1,1,0]],dtype='uint8'),'flood':np.array([[1,2,3,4],[2,3,4,5],[3,4,5,255]],dtype='uint8'),'landslide':np.array([[5,4,3,2],[4,3,2,1],[3,2,1,255]],dtype='uint8')};cfg={}
   for key,a in arrays.items():
    p=root/(key+'.tif');r=gdal.GetDriverByName('GTiff').Create(str(p),4,3,1,gdal.GDT_Byte);r.SetGeoTransform(gt);r.SetProjection(sr.ExportToWkt());r.GetRasterBand(1).WriteArray(a);r.GetRasterBand(1).SetNoDataValue(255);r=None;cfg[key]=str(p)
   vpath=root/'units.gpkg';v=ogr.GetDriverByName('GPKG').CreateDataSource(str(vpath));layer=v.CreateLayer('units',sr,ogr.wkbPolygon);layer.CreateField(ogr.FieldDefn('SHAPENAME',ogr.OFTString))
   for name,x in [('A',0),('B',1)]:
    geom=ogr.CreateGeometryFromWkt(f'POLYGON (({x} 0,{x+2} 0,{x+2} 3,{x} 3,{x} 0))');f=ogr.Feature(layer.GetLayerDefn());f.SetField('SHAPENAME',name);f.SetGeometry(geom);layer.CreateFeature(f)
   v=None;cfg.update(local_units=str(vpath),expected_domain_cells=11);manifest=root/'inputs.json';manifest.write_text(json.dumps(cfg))
   with patch.object(tool,'plot'):
    audit=tool.main(manifest,root/'result')
   self.assertEqual((audit['uniquely_assigned_cells'],audit['unassigned_cells'],audit['overlap_ambiguous_cells']),(6,2,3))
   self.assertEqual(audit['checks']['flood']['unique_assignment_class_cells'],[1,1,2,1,1])
   self.assertEqual(audit['checks']['flood']['ambiguous_class_cells'],[0,1,1,1,0])
   self.assertEqual(audit['checks']['flood']['unassigned_class_cells'],[0,0,0,1,1])
   self.assertTrue(all(x['classwise_conservation_passed'] for x in audit['checks'].values()))

if __name__=='__main__':unittest.main()
