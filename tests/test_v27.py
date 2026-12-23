import unittest,json
from pathlib import Path
from physics_mos_v2.v27 import *
DEM=json.loads((Path(__file__).resolve().parents[1]/'vvtx_dem.json').read_text())
T='2026-12-23T00:00:00+00:00'
def row(**kw):return dict(valid_utc=T,visibility=2000,rh_pct=99,temperature_2m=20,wind_speed_10m=4,wind_direction_10m=270,shortwave_radiation=0,precipitation=0,weather_code=0,**kw)
def upstream(z=0,dir=270):
    return {270:{'elev_m':z,'dem_m':z,'rows':{T:{'temperature_2m':20,'dew_point_2m':20,'surface_pressure':1010,'wind_speed_10m':5,'wind_direction_10m':dir}}}}
class TestV27(unittest.TestCase):
 def test_q_conservation(self):
    a=saturation_adjustment(20,20,1010,100)
    self.assertGreater(a['q_liquid'],0);self.assertAlmostEqual(a['q_total'],a['q_vapor']+a['q_liquid'],12);self.assertAlmostEqual(a['rh_pct'],100,6)
 def test_energy_conservation(self):
    a=saturation_adjustment(20,20,1010,100)
    tdry=(20+273.15)*(a['pressure_hpa']/1010)**(RD/CP)-273.15
    self.assertAlmostEqual(CP*(a['temperature_c']-tdry)+LV*(a['q_vapor']-a['q_total']),0,places=6)
 def test_dry(self):self.assertEqual(saturation_adjustment(20,10,1010,100)['q_liquid'],0)
 def test_descend(self):self.assertEqual(saturation_adjustment(20,20,1010,-100)['q_liquid'],0)
 def test_frozen_excluded(self):self.assertIsNone(saturation_adjustment(-1,-2,1010,100))
 def test_bad_td(self):self.assertIsNone(saturation_adjustment(20,22,1010,100))
 def test_bad_pres(self):self.assertIsNone(saturation_adjustment(20,18,0,100))
 def test_zero_displacement(self):self.assertLess(saturation_adjustment(20,20,1010,0)['q_liquid'],1e-10)
 def test_upwind(self):
    s=parcel_scenario(row(),upstream());self.assertEqual(s['status'],'CONDENSATE');self.assertLessEqual(s['vis_lower_scenario_m'],2000)
 def test_no_condensate(self):self.assertIsNone(parcel_scenario(row(),upstream(100))['vis_lower_scenario_m'])
 def test_mismatch(self):self.assertEqual(parcel_scenario(row(),upstream(dir=90))['status'],'DIRECTION_MISMATCH')
 def test_calm(self):
    r=row();r['wind_speed_10m']=0;self.assertEqual(parcel_scenario(r,upstream())['status'],'NO_UPWIND')
 def test_missing_sector(self):self.assertEqual(parcel_scenario(row(),{0:{}})['status'],'NO_SECTOR')
 def test_rad_support(self):
    r=row();p={**r,'valid_utc':'2026-12-22T23:00:00+00:00','temperature_2m':21};self.assertTrue(fog_guidance(r,p,{})['radiation_support'])
 def test_rain(self):
    r=row();r.update(visibility=800,precipitation=1);self.assertEqual(fog_guidance(r,None,{})['fog_status'],'VIS thấp + mưa')
 def test_wmo_fog(self):
    r=row();r['weather_code']=45;self.assertEqual(fog_guidance(r,None,{})['fog_status'],'IFS mã sương mù')
 def test_missing_rain(self):
    r=row();r['precipitation']=None;p={**r,'valid_utc':'2026-12-22T23:00:00+00:00','temperature_2m':21};self.assertFalse(fog_guidance(r,p,{})['radiation_support'])
 def test_gaps_not_cooling(self):
    self.assertIsNone(fog_guidance(row(),{**row(),'valid_utc':'2026-12-22T22:00:00+00:00'}, {})['cooling_c_h'])
 def test_hourly(self):
    a=hourly_guidance([row()],{},19,DEM,upstream())[0];self.assertEqual(a['vis_ifs_m'],2000);self.assertEqual(a['low_cloud_screen'],'Chưa xác định')
 def test_fields_units(self):
    j={'utc_offset_seconds':0,'hourly':{'time':['2026-12-23T00:00'],'precipitation':[2]},'hourly_units':{'precipitation':'cm'}}
    self.assertIsNone(hourly_fields(j,EXTRA_FIELDS)[T]['precipitation'])
 def test_n_upwind(self):self.assertEqual(len(upstream_points(DEM)),8)
if __name__=='__main__':unittest.main()
