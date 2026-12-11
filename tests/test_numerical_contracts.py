"""Synthetic scientific checks independent of private observations or GIS data."""
from pathlib import Path
import sys,unittest,json
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'scripts/python')]
from presence_area_scores import evaluate
from reproduce_portable_checks import calculate
class PresenceAreaTests(unittest.TestCase):
    def test_tied_background_is_half_rank(self):
        r=evaluate({0.4:10},[0.4,0.4]);self.assertEqual(r['integral'],0.5);self.assertEqual(r['mean_midrank'],0.5)
    def test_inclusive_threshold_and_hand_computed_area(self):
        r=evaluate({0.0:2,0.5:2,1.0:2},[1.0]);self.assertEqual(r['presence'],[0,1,1,1]);self.assertAlmostEqual(r['integral'],5/6);self.assertFalse(r['conventional_ROC'])
    def test_site_not_in_histogram_is_rejected(self):
        with self.assertRaises(ValueError):evaluate({0.0:3,1.0:4},[0.9])
    def test_invalid_or_empty_input_is_rejected(self):
        for hist,sites in [({0.5:0},[0.5]),({0.5:2},[]),({float('nan'):2},[0.5])]:
            with self.assertRaises(ValueError):evaluate(hist,sites)
class AdoptedMatrixTests(unittest.TestCase):
    def test_saved_weights_and_reciprocity(self):
        for file in ['flood_scoring.json','landslide_weights.json']:
            r=calculate(json.loads((ROOT/'config/final'/file).read_text(encoding='utf-8')));self.assertLess(r['max_error_to_adopted'],1e-12);self.assertTrue(r['internally_consistent'])
    def test_invalid_matrix_is_rejected(self):
        with self.assertRaises(ValueError):calculate({'matrix':[[1,2,2],[2,1,2],[0.5,0.5,1]],'weights':[1/3]*3})
try:
    import numpy as np
    from criterion_scoring import continuous_scores,categorical_scores
except ImportError:np=None
@unittest.skipIf(np is None,'numpy not installed in minimal standard-library runtime')
class ScoringTests(unittest.TestCase):
    def test_boundary_directions_and_nodata(self):
        x=np.array([0,1,5,9,14,np.nan]);np.testing.assert_equal(continuous_scores(x,[1,5,9,14],'decreasing'),[5,4,3,2,1,np.nan]);np.testing.assert_equal(continuous_scores(x,[1,5,9,14],'increasing'),[1,2,3,4,5,np.nan])
    def test_unknown_category_cannot_silently_be_low_score(self):
        with self.assertRaises(ValueError):categorical_scores([11,99],{'11':5})
if __name__=='__main__':unittest.main()
