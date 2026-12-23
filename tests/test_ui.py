import unittest
from dubao_ui import *
R={'valid_utc':'2026-12-23T15:00:00+00:00','visibility':800,'weather_code':45,'weather_model':'Sương mù','wind_speed_10m':0,
   'cloud_candidate_lower_ft':None,'cloud_candidate_upper_ft':800}
class TestUI(unittest.TestCase):
 def test_visibility_thresholds(self):
    self.assertEqual([visibility_class(x) for x in (None,-1,0,999,1000,2999,3000,4999,5000)],['unknown','unknown','very-low','very-low','low','low','reduced','reduced','normal'])
 def test_missing_number(self):
    for x in (None,float('nan'),float('inf')):self.assertEqual(num(x),'—')
 def test_zero_vis(self):self.assertIn('0 m',vis_badge(0))
 def test_no_fake_cloud(self):
    self.assertEqual(cloud_label(None,None),'Chưa xác định')
    self.assertEqual(cloud_label(None,800),'Mẫu 800 ft*')
 def test_wind(self):
    self.assertEqual(wind_label(0,None),'Lặng')
    self.assertEqual(wind_label(None,None),'—')
    self.assertEqual(wind_label(10,270),'T 10.0 kt')
 def test_time(self):self.assertEqual(local_time(R).hour,22)
 def test_midnight_group(self):
    s=hour_table([R,{**R,'valid_utc':'2026-12-23T17:00:00+00:00'}])
    self.assertIn('23/12/2026',s);self.assertIn('24/12/2026',s)
 def test_escape_weather(self):
    s=hour_table([{**R,'weather_model':'<script>alert(1)</script>'}])
    self.assertNotIn('<script>',s);self.assertIn('&lt;script&gt;',s)
 def test_mode(self):
    self.assertNotIn('Điểm sương',hour_table([R],mode='Gọn'))
    self.assertIn('Điểm sương',hour_table([R],mode='Tổng hợp'))
 def test_selected(self):self.assertIn('aria-current="true"',hour_table([R],R['valid_utc']))
 def test_cards(self):
    s=overview_cards(R);self.assertIn('800 m',s);self.assertIn('không phải ceiling',s)
if __name__=='__main__':unittest.main()
