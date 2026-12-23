import unittest, base64, json, zlib
from physics_mos_v2.v25 import FIELDS,parse_ifs
from dubao_sources import decode_product,validate_config
def fixture():
    v={'temperature_2m':[20,20],'dew_point_2m':[18,20],'visibility':[0,10000],
       'cloud_cover_low':[0,100],'surface_pressure':[1010,1010],
       'wind_speed_10m':[0,10],'wind_direction_10m':[None,128.79],'wind_gusts_10m':[0,14]}
    return {'utc_offset_seconds':0,'hourly_units':{k:x[0] for k,x in FIELDS.items()},
        'hourly':{'time':['2026-12-23T00:00','2026-12-23T01:00'],**v}}
class TestV25(unittest.TestCase):
    def test_zero_calm(self):
        r=parse_ifs(fixture(),'VVTX')['rows'][0];self.assertEqual(r['visibility'],0);self.assertEqual(r['rwy1_crosswind_kt'],0);self.assertIsNone(r['gust_factor'])
    def test_saturated(self):
        r=parse_ifs(fixture(),'VVTX')['rows'][1];self.assertAlmostEqual(r['rh_pct'],100);self.assertEqual(r['lcl_ft_agl'],0)
    def test_units(self):
        j=fixture();j['hourly_units']['visibility']='km';self.assertIsNone(parse_ifs(j,'VVTX')['rows'][0]['visibility'])
    def test_series_length(self):
        j=fixture();j['hourly']['visibility'].pop();self.assertIsNone(parse_ifs(j,'VVTX')['rows'][0]['visibility'])
    def test_invalid_td(self):
        j=fixture();j['hourly']['dew_point_2m'][0]=21;r=parse_ifs(j,'VVTX')['rows'][0];self.assertIsNone(r['dew_point_2m']);self.assertIsNone(r['density_kg_m3'])
    def test_invalid_pressure(self):
        j=fixture();j['hourly']['surface_pressure'][0]=0;self.assertIsNone(parse_ifs(j,'VVTX')['rows'][0]['density_altitude_ft'])
    def test_bad_gust(self):
        j=fixture();j['hourly']['wind_gusts_10m'][1]=2;self.assertIsNone(parse_ifs(j,'VVTX')['rows'][1]['gust_factor'])
    def test_bad_utc(self):
        j=fixture();j['utc_offset_seconds']=25200
        with self.assertRaises(ValueError):parse_ifs(j,'VVTX')
    def test_duplicate(self):
        j=fixture();j['hourly']['time'][1]=j['hourly']['time'][0]
        with self.assertRaises(ValueError):parse_ifs(j,'VVTX')
    def test_missing_hour(self):
        j=fixture();j['hourly']['time'][1]='2026-12-23T02:00'
        with self.assertRaises(ValueError):parse_ifs(j,'VVTX')
    def test_rwy(self):
        r=parse_ifs(fixture(),'VVTX')['rows'][1];self.assertAlmostEqual(r['rwy1_headwind_kt'],10);self.assertAlmostEqual(r['rwy2_tailwind_kt'],10,places=5)
        self.assertNotIn('rwy1_headwind_kt',parse_ifs(fixture(),'VVNB')['rows'][1])
    def test_missing_direction(self):
        j=fixture();j['hourly']['wind_direction_10m'][1]=None;self.assertNotIn('rwy1_headwind_kt',parse_ifs(j,'VVTX')['rows'][1])
    def test_density(self):
        r=parse_ifs(fixture(),'VVTX')['rows'][0];self.assertTrue(1.15<r['density_kg_m3']<1.25)
    def test_readonly_config(self):
        self.assertEqual(validate_config('https://abc.supabase.co/','sb_publishable_example'),'https://abc.supabase.co')
        with self.assertRaises(ValueError):validate_config('https://abc.supabase.co','sb_secret_example')
        with self.assertRaises(ValueError):validate_config('https://abc.supabase.co.evil','sb_publishable_example')
    def test_decode(self):
        b=base64.b64encode(zlib.compress(json.dumps([{'forecast_time':'2026-12-23T07:00','wind_unit':'kmh','wind_speed_10m':18.52,'visibility_raw':0}]).encode())).decode()
        r=decode_product(b)[0];self.assertEqual(r['valid_utc'],'2026-12-23T00:00:00+00:00');self.assertAlmostEqual(r['wind_kt'],10);self.assertEqual(r['vis_raw_m'],0)
    def test_malformed_blob(self):
        with self.assertRaises(Exception):decode_product('not-base64')
if __name__=='__main__':unittest.main()
