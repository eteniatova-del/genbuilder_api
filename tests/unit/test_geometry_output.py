import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from shapely.geometry import Polygon,Point,GeometryCollection,LineString
from app.common.geometry_output import polygonal_valid,valid_output
class GeometryTests(unittest.TestCase):
 def test_bowtie_keeps_both_lobes(self):
  g=Polygon([(0,0),(2,2),(0,2),(2,0),(0,0)])
  fixed=valid_output(g)
  self.assertTrue(fixed.is_valid);self.assertAlmostEqual(fixed.area,2)
 def test_collection_excludes_line(self):
  g=GeometryCollection([Polygon([(0,0),(1,0),(1,1),(0,1)]),LineString([(2,2),(3,3)])])
  self.assertAlmostEqual(polygonal_valid(g).area,1)
 def test_point_preserved(self):
  self.assertEqual(valid_output(Point(1,2)),Point(1,2))
if __name__=='__main__':unittest.main()
