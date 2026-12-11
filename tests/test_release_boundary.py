"""Publication boundary regressions, with deliberately synthetic fixtures."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from release_boundary import text_issues,PROHIBITED_SUFFIXES
class ReleaseBoundaryTests(unittest.TestCase):
 def test_both_windows_path_separators_are_caught(self):
  for sep in ['/',chr(92)]:
   self.assertIn('hard-coded Windows path',text_issues('C'+':'+sep+'Users'+sep+'synthetic'+sep+'private.json'))
 def test_unix_home_is_caught_but_provider_url_is_not(self):
  self.assertIn('machine-local home path',text_issues('/'+'home'+'/synthetic/private.json'))
  self.assertEqual(text_issues('https://data.humdata.org/dataset/cod-ab-civ'),[])
  self.assertEqual(text_issues('https://www.arcgis.com/home/item.html?id=example'),[])
  self.assertEqual(text_issues('with resource as f:'+chr(10)+'    pass'),[])
 def test_credential_shape_is_caught_without_a_real_secret(self):
  self.assertIn('credential-shaped token',text_issues('gh'+'p_'+'a'*36))
 def test_raw_companion_file_types_stay_out(self):
  for suffix in ['.dbf','.shx','.parquet','.pkl','.gpkg','.tif']:
   self.assertIn(suffix,PROHIBITED_SUFFIXES)
if __name__=='__main__':unittest.main()
