import unittest,json
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
from dubao_bulletin import *
from dubao_sources import fetch_network_flow
SITES=json.loads((Path(__file__).resolve().parents[1]/'airports_v25.json').read_text())
def row(t,**kw):
    return {'valid_utc':t.isoformat(),'visibility':1200,'weather_code':3,'wind_speed_10m':5,'wind_direction_10m':45,'temperature_2m':21,'precipitation':0,'pressure_msl':1010,'cloud_cover_low':90,**kw}
T=datetime(2026,12,23,15,tzinfo=timezone.utc)
class TestBulletin(unittest.TestCase):
 def test_all22(self):
    for s in SITES:
        x=daily_bulletins([row(T)],s);self.assertEqual(len(x),1);self.assertIn('1/24',x[0]['coverage'])
 def test_timezone_split(self):
    x=daily_bulletins([row(T),row(T+timedelta(hours=2))],SITES[0]);self.assertEqual([a['day'] for a in x],['2026-12-23','2026-12-24'])
 def test_fog_times_separate(self):
    a=[row(T,weather_code=45),row(T+timedelta(hours=1),weather_code=3),row(T+timedelta(hours=2),weather_code=45)]
    self.assertIn('22:00, 00:00',phenomenon_times(a)[0])
 def test_dont_claim_front(self):
    x=daily_bulletins([row(T)],SITES[0])[0];self.assertNotIn('front',x['synoptic']);self.assertIn('chưa đủ',x['synoptic'])
 def test_missing_rain(self):
    self.assertIn('thiếu dữ liệu',rain_total([row(T,precipitation=None)]))
 def test_coverage_partial(self):
    x=daily_bulletins([row(T),row(T+timedelta(hours=1))],SITES[0])[0];self.assertEqual(x['hours'],2);self.assertEqual(len(x['phases']),1)
 def test_pressure(self):
    x=pressure_text([row(T,pressure_msl=1010),row(T+timedelta(hours=2),pressure_msl=1013)])
    self.assertIn('+3.0 hPa/2 giờ',x)
 def test_mixed_direction(self):
    self.assertEqual(dominant_wind([row(T,wind_direction_10m=0),row(T,wind_direction_10m=180)]),'hướng biến đổi')
 def test_calm(self):self.assertEqual(wind_sector(0,None),'lặng')
 def test_no_dong_from_cape(self):
    self.assertFalse(phenomenon_times([row(T,cape=3000)]))
 def test_gap_no_contiguous(self):
    x=phenomenon_times([row(T,weather_code=95),row(T+timedelta(hours=3),weather_code=95)])
    self.assertIn('22:00, 01:00',x[0])
 def test_duplicate(self):
    with self.assertRaises(ValueError):daily_bulletins([row(T),row(T)],SITES[0])
 def test_html_escape(self):
    rs=daily_bulletins([row(T)],SITES[0]);rs[0]['weather']='<script>';self.assertNotIn('<script>',bulletin_html(rs))
 def test_batch_flow_below_ground(self):
    a={'latitude':SITES[0]['lat'],'longitude':SITES[0]['lon'],'elevation':900,'location_id':0,'utc_offset_seconds':0,'hourly_units':{'wind_speed_850hPa':'kn','wind_direction_850hPa':'°','geopotential_height_850hPa':'m'},'hourly':{'time':['2026-12-23T15:00','2026-12-23T16:00'],'wind_speed_850hPa':[10,10],'wind_direction_850hPa':[45,45],'geopotential_height_850hPa':[800,1000]}}
    with patch('dubao_sources.get_json',return_value=[a]):out=fetch_network_flow(SITES[:1])
    self.assertEqual(len(out),1);self.assertEqual(out[0]['wind_speed_850hPa'],10)
if __name__=='__main__':unittest.main()
