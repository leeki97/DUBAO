import unittest,math,json
from datetime import datetime
from physics_mos_v2 import physics as p
from physics_mos_v2.adapter import enrich,timestamp
from physics_mos_v2.calibration import Pair,fit_visibility,apply_visibility,BiasKalman
from physics_mos_v2.verification import continuous,below,brier

class Physics(unittest.TestCase):
    def test_saturation(self):
        self.assertAlmostEqual(p.humidity(0,0),100);self.assertEqual(p.lcl_m(20,20),0)
        self.assertAlmostEqual(p.lcl_m(20,18),250,delta=20)
        self.assertLess(p.es_hpa(-10,"ice"),p.es_hpa(-10))
    def test_bad(self):
        for x in [None,float("nan"),float("inf"),-999]:
            with self.assertRaises(ValueError):p.humidity(x,0)
        with self.assertRaises(ValueError):p.humidity(20,21)
    def test_pressure(self):
        d=p.pressure(1013.25,15,-40,0,0)
        self.assertAlmostEqual(d["pressure_altitude_ft"],0)
        self.assertAlmostEqual(d["qnh_hpa"],1013.25)
        self.assertGreater(p.pressure(1000,35,30)["density_altitude_ft"],p.pressure(1000,35,5)["density_altitude_ft"])
        self.assertGreater(p.pressure(990,15,10,100,100)["qnh_hpa"],990)
        with self.assertRaises(ValueError):p.pressure(None,15,10)
    def test_wind(self):
        self.assertEqual(p.uv(0,None),(0,0))
        self.assertIsNone(p.wind(0,0)[1])
        self.assertAlmostEqual(p.runway(10,90,0)["crosswind_from_right_kt"],10*p.KT)
        self.assertAlmostEqual(p.runway(10,180,0)["tailwind_kt"],10*p.KT)
        self.assertAlmostEqual(p.wind(*p.uv(3,359))[1],359)
        self.assertAlmostEqual(p.shear(0,0,10,0,0,100)["gradient_s_inv"],.1)
        self.assertIsNone(p.richardson(290,291,1,0,1,0,10,100))
        self.assertGreater(p.neutral_wind(3,10,20,.1),3)
        self.assertIsNone(p.froude(5,0,100))
        self.assertEqual(p.orographic_lift(10,0,.01,0),.1)
    def test_optics(self):
        self.assertAlmostEqual(p.fog_beta(.0001,.00001),.015)
        self.assertAlmostEqual(p.mor_m(.015),199.71548,places=4)
        self.assertIsNone(p.mor_m(0))
        r=p.light_range_m(.005,10000,.001)
        self.assertAlmostEqual(10000/r**2*math.exp(-.005*r),.001)
        self.assertEqual(p.light_range_m(0,100,1),10)
    def test_ceiling(self):
        self.assertEqual(p.ceiling([(200,4),(800,5)])["ft"],800)
        self.assertEqual(p.ceiling([],complete=True)["status"],"NO_CEILING")
        self.assertEqual(p.ceiling([])["status"],"UNKNOWN")
        self.assertEqual(p.ceiling([],0)["ft"],0)
        self.assertGreater(p.omega_to_w(-1,700,280),0)
    def test_metrics(self):
        self.assertEqual(continuous([1,2],[2,3])["mae"],1)
        self.assertEqual(below([100,1000],[100,100],500)["far"],.5)
        self.assertEqual(brier([0,1],[0,1])["brier"],0)
        self.assertIsNone(below([],[],500)["pod"])
    def test_calibration(self):
        row=Pair("VVTX","ecmwf_ifs","2026-01-01T00:00Z","2026-01-01T02:00Z","2026-01-01T12:00Z","2026-01-01T12:00Z","2026-01-01T12:05Z",1000,500)
        kw=dict(train_end="2026-02-01T00:00Z",airport="VVTX",source="ecmwf_ifs",lead_min=12,lead_max=24,min_samples=1)
        model=fit_visibility([row],**kw)
        v,s=apply_visibility(1000,model,airport="VVTX",source="ecmwf_ifs",init="2026-02-02T00:00Z",lead=12)
        self.assertEqual(v,500);self.assertEqual(s,"SHADOW_UNVALIDATED")
        with self.assertRaises(ValueError):fit_visibility([row,row],**kw)
        self.assertIsNone(fit_visibility([row],**dict(kw,train_end="2026-01-01T10:00Z")))
        k=BiasKalman(0,1);self.assertEqual(k.update(2,0,1),1)

class Adapter(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(forecast_time="2026-12-23T19:00",visibility_m=700,mos_values={"site_bias":{"before":1000}})]
        h=dict(time=["2026-12-23T19:00"],visibility=[1500],temperature_2m=[20],dew_point_2m=[19],wind_speed_10m=[3.6],wind_direction_10m=[90])
        self.raw=dict(ifs=dict(hourly=h,hourly_units=dict(visibility="m",temperature_2m="°C",dew_point_2m="°C",wind_speed_10m="km/h",wind_direction_10m="°"),utc_offset_seconds=25200),_model_cycles=dict(ecmwf_ifs="2026-12-23T00:00Z"))
    def test_shadow_and_idempotence(self):
        result=enrich(self.rows,self.raw,"VVTX")
        self.assertEqual(result[0]["visibility_m"],700)
        d=result[0]["mos_values"]["physics_mos_v2"]
        self.assertEqual(d["lead_h"],12);self.assertEqual(d["visibility_candidate_m"],1500)
        self.assertEqual(d["visibility_status"],"UNCALIBRATED")
        self.assertAlmostEqual(d["wind_speed_kt"],p.KT)
        self.assertIsNotNone(d["lcl_ft_agl"]);self.assertNotIn("pressure",d)
        self.assertEqual(result,enrich(result,self.raw,"VVTX"))
        self.assertNotIn("physics_mos_v2",self.rows[0]["mos_values"])
        self.assertEqual(enrich(self.rows,self.raw,"VVNB"),self.rows)
        json.dumps(result,allow_nan=False)
    def test_missing(self):
        d=enrich(self.rows,{},"VVTX")[0]["mos_values"]["physics_mos_v2"]
        self.assertIn("NO_VALID_IFS_CYCLE",d["flags"])
    def test_time(self):
        self.assertEqual(timestamp("2026-12-23T19:00",25200),timestamp("2026-12-23T12:00Z"))
if __name__=="__main__":unittest.main()
