"""Synthetic display-bin conservation, including negative UTM-like coordinates."""
import unittest,sys
from pathlib import Path
try:
 from osgeo import ogr
 import numpy
 import matplotlib
 HAS_GIS=True
except ImportError:HAS_GIS=False
if HAS_GIS:
 sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/python'))
 from workflow_observation_figures import display_bins

@unittest.skipUnless(HAS_GIS,'Optional GIS plotting dependencies are needed')
class DisplayBinsTest(unittest.TestCase):
 def test_negative_edges_and_count_conservation(self):
  points=[(-1,-1),(0,0),(1999,1999),(2000,2000),(-2000,-2000),(-2001,-2001)]
  bins=display_bins(points,2000)
  self.assertEqual(sum(r[2] for r in bins),len(points))
  self.assertEqual({(x,y):n for x,y,n in bins},{(-3000,-3000):1,(-1000,-1000):2,(1000,1000):2,(3000,3000):1})
  self.assertEqual(display_bins([],2000),[])

if __name__=='__main__':unittest.main()
