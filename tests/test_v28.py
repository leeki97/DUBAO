import json,unittest
from pathlib import Path
from unittest.mock import patch
from physics_mos_v2.v28 import *
from physics_mos_v2.v27 import parcel_scenario
from dubao_sources import fetch_network,fetch_context
SITES=json.loads((Path(__file__).resolve().parents[1]/'airports_v25.json').read_text())
T='2026-12-23T00:00:00+00:00'
def source(p,i,fields):
    return {'latitude':p['lat'],'longitude':p['lon'],'elevation':50,'location_id':i,'utc_offset_seconds':0,
       'hourly_units':{k:v[0] for k,v in fields.items()},
       'hourly':{'time':['2026-12-23T00:00'],**{k:[max(v[1],min(10,v[2]))] for k,v in fields.items()}}}
class TestV28(unittest.TestCase):
    def test_registry(self):
        self.assertEqual(len(SITES),22);self.assertEqual(set(REGIONS),{s['code'] for s in SITES})
    def test_all_site_seasons(self):
        for s in SITES:
            for m in range(1,13):self.assertTrue(season(s['code'],m))
    def test_invalid_season(self):
        with self.assertRaises(ValueError):season('VVTX',0)
    def test_season_boundary(self):
        self.assertNotEqual(season('VVNB',2),season('VVTS',2))
        self.assertNotEqual(season('VVDN',10),season('VVDN',3))
    def test_dem_points(self):
        for s in SITES:
            p=dem_points(s['lat'],s['lon']);self.assertEqual(len(p),25)
            self.assertEqual(len(set((x['lat'],x['lon']) for x in p)),25)
            self.assertEqual(make_dem(s,p,[100]*25)['arp']['elevation_m'],s.get('elevation_m',100))
    def test_invalid_dem(self):
        with self.assertRaises(ValueError):make_dem(SITES[0],dem_points(20,105),[0]*24)
    def test_bad_dem_values(self):
        with self.assertRaises(ValueError):make_dem(SITES[0],dem_points(20,105),[None]*25)
    def test_shear_reversal(self):
        self.assertAlmostEqual(vector_shear({'wind_speed_10m':10,'wind_direction_10m':0,'wind_speed_100m':10,'wind_direction_100m':180}),20/KT/90)
    def test_shear_calm_missing_angle(self):
        self.assertEqual(vector_shear({'wind_speed_10m':0,'wind_speed_100m':0}),0)
    def test_shear_missing(self):self.assertIsNone(vector_shear({}))
    def test_wmo(self):self.assertIn('Dông',WX[95]);self.assertEqual(WX[45],'Sương mù')
    def test_flow(self):
        self.assertIn('Bắc',flow([{'p':850,'dir':45,'wind':10}]))
        self.assertIn('Tây',flow([{'p':850,'dir':225,'wind':10}]))
    def test_grad(self):
        r={b:{T:{'pressure_msl':p,'wind_speed_10m':10,'wind_direction_10m':0}} for b,p in zip((0,90,180,270),(1012,1009,1006,1003))}
        g=regional_gradient(r,T);self.assertEqual(g['mslp_grad_n_hpa_100km'],2);self.assertEqual(g['mslp_grad_e_hpa_100km'],2);self.assertAlmostEqual(g['div10_s1'],0)
    def test_grad_missing(self):
        self.assertIsNone(regional_gradient({},T)['div10_s1'])
    def test_all_airports_hourly(self):
        for s in SITES:
            dem=make_dem(s,dem_points(s['lat'],s['lon']),[100]*25)
            rows=[{'valid_utc':T,'visibility':800,'weather_code':45,'wind_speed_10m':4,'wind_direction_10m':90,'rh_pct':99}]
            o=enrich(rows,{},100,dem,{},s)[0]
            self.assertEqual(o['vis_ifs_m'],800);self.assertEqual(o['weather_model'],'Sương mù')
    def test_cloud_height_local_reference(self):
        s=next(x for x in SITES if x['code']=='VVPL')
        dem=make_dem(s,dem_points(s['lat'],s['lon']),[700]*25)
        p=[dict(p=925,z=800,t=15,rh=95,cloud=100,wind=5,dir=0)]
        o=enrich([{'valid_utc':T}],{T:p},700,dem,{},s)[0]
        self.assertAlmostEqual(o['cloud_candidate_upper_ft'],100/.3048)
    def test_parcel_site_specific(self):
        row={'valid_utc':T,'wind_speed_10m':5,'wind_direction_10m':0,'visibility':2000}
        up={0:{'elev_m':100,'dem_m':100,'rows':{T:{'temperature_2m':20,'dew_point_2m':20,'surface_pressure':1000,'wind_direction_10m':0,'wind_speed_10m':5}}}}
        self.assertEqual(parcel_scenario(row,up,site_z=200)['status'],'CONDENSATE')
        self.assertEqual(parcel_scenario(row,up,site_z=0)['status'],'NO_CONDENSATE')
    def test_network_mapping(self):
        from physics_mos_v2.v25 import FIELDS
        fs={k:FIELDS[k] for k in ('visibility','wind_speed_10m','wind_direction_10m','wind_gusts_10m','temperature_2m','cloud_cover_low')}
        fs['weather_code']=('wmo code',0,99)
        with patch('dubao_sources.get_json',return_value=[source(s,i,fs) for i,s in enumerate(SITES)]):
            x=fetch_network(SITES)
        self.assertEqual({s['code'] for s in x},set(REGIONS))
    def test_context_mapping(self):
        from physics_mos_v2.v27 import UP_FIELDS,upstream_points
        s=SITES[0];dem=make_dem(s,dem_points(s['lat'],s['lon']),[100]*25)
        ps=upstream_points(dem)+regional_points(s['lat'],s['lon'])
        with patch('dubao_sources.get_json',return_value=[source(p,i,{**UP_FIELDS,**REGIONAL_FIELDS}) for i,p in enumerate(ps)]):
            a,b=fetch_context(dem,s)
        self.assertEqual(len(a),8);self.assertEqual(len(b),4)
    def test_no_dem_context(self):
        s=SITES[0];dem={'points':[],'arp':{'elevation_m':None}}
        ps=regional_points(s['lat'],s['lon'])
        from physics_mos_v2.v27 import UP_FIELDS
        with patch('dubao_sources.get_json',return_value=[source(p,i,{**UP_FIELDS,**REGIONAL_FIELDS}) for i,p in enumerate(ps)]):
            a,b=fetch_context(dem,s)
        self.assertEqual(a,{});self.assertEqual(len(b),4)
if __name__=='__main__':unittest.main()
