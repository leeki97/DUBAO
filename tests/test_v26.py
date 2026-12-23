import unittest,json
from pathlib import Path
from physics_mos_v2.v26 import *
DEM=json.loads((Path(__file__).resolve().parents[1]/'vvtx_dem.json').read_text())
def lev(p,z,t,c):return dict(p=p,z=z,t=t,cloud=c,rh=90,wind=10,dir=270)
class TestV26(unittest.TestCase):
 def test_dem(self):self.assertEqual(len(DEM['points']),49);self.assertEqual(max(p['elevation_m'] for p in DEM['points']),1042)
 def test_cloud_candidate(self):
    d=cloud_diagnostic([lev(1000,100,15,20),lev(925,800,10,80)],19,18);self.assertEqual(d['status'],'MODEL_LAYER_CANDIDATE');self.assertAlmostEqual(d['lower_ft'],81*FT);self.assertAlmostEqual(d['upper_ft'],781*FT)
 def test_cloud_unknown_lower(self):self.assertIsNone(cloud_diagnostic([lev(1000,100,15,80)],19,18)['lower_ft'])
 def test_below_ground(self):self.assertEqual(cloud_diagnostic([lev(1000,5,15,100),lev(925,800,10,0)],19,18)['status'],'NO_SAMPLED_LAYER')
 def test_missing_grid(self):self.assertEqual(cloud_diagnostic([],19,None)['status'],'MISSING_GRID_ELEVATION')
 def test_missing_layer(self):self.assertEqual(cloud_diagnostic([lev(1000,100,15,None)],19,18)['status'],'MISSING_PROFILE')
 def test_invalid_height(self):self.assertEqual(cloud_diagnostic([lev(1000,200,15,10),lev(925,100,10,80)],19,18)['status'],'INVALID_PROFILE')
 def test_stable(self):self.assertGreater(stability([lev(1000,100,15,20),lev(925,800,10,80)],19,18)['n2_s2'],0)
 def test_calm(self):self.assertIsNone(terrain_diagnostic(DEM,270,0))
 def test_radial(self):self.assertEqual(terrain_diagnostic(DEM,359,10)['bearing_deg'],0)
 def test_relief(self):self.assertGreater(terrain_diagnostic(DEM,270,10)['relief_m'],0)
 def test_extinction(self):self.assertAlmostEqual(extinction_from_visibility(1000),-log(.05)/1000)
 def test_zero_visibility(self):self.assertIsNone(extinction_from_visibility(0))
 def test_scenario(self):
    r=optical_scenario(1000,0,10);self.assertIsNone(r['mor_droplet_m']);self.assertAlmostEqual(r['mor_if_independent_m'],1000)
    self.assertLess(optical_scenario(1000,.1,10)['mor_if_independent_m'],1000)
 def test_profile_units(self):
    h={'time':['2026-12-23T00:00'],'temperature_1000hPa':[20]};j={'utc_offset_seconds':0,'hourly':h,'hourly_units':{'temperature_1000hPa':'undefined'}}
    self.assertIsNone(next(iter(profile_rows(j).values()))[0]['t'])
if __name__=='__main__':unittest.main()
