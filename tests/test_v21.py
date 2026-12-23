import unittest,json
from physics_mos_v2 import diagnostics as d
from physics_mos_v2.metar import parse
from physics_mos_v2.mos21 import train,predict,evaluate,event
from physics_mos_v2.archive import archive_rows,join
from physics_mos_v2.adapter import enrich,VERSION
import test_v2

def sample(day,lo,hi,base=1200):
    return dict(airport="VVTX",source="ecmwf_ifs",init=f"2026-01-{day:02}T00:00Z",
        issued=f"2026-01-{day:02}T02:00Z",valid=f"2026-01-{day:02}T12:00Z",
        observed_at=f"2026-01-{day:02}T12:00Z",available_at=f"2026-01-{day:02}T12:05Z",
        raw_visibility_m=base,vis_lower_m=lo,vis_upper_m=hi,
        ceiling_lower_ft=200,ceiling_upper_ft=300,ts=False)

class Diagnostics(unittest.TestCase):
    def test_wind(self):
        r=d.wind_profile([(10,1,0),(80,10,180),(120,None,None)])
        self.assertEqual(r["status"],"SAMPLED_NWP_NOT_ALERT")
        self.assertAlmostEqual(r["max_adjacent_delta_kt"],11*3600/1852)
        self.assertEqual(d.wind_profile([(10,1,0)])["status"],"INSUFFICIENT_WIND_PROFILE")
    def test_optics(self):
        self.assertEqual(d.optical(.0001,1e-5)["status"],"FOG_COMPONENT_ONLY")
        self.assertIn("estimated_light_range_m",d.optical(.0001,1e-5,.001,10000,.001))
        self.assertEqual(d.optical(None,1e-5)["status"],"INSUFFICIENT_OPTICAL_INPUT")
    def test_cloud(self):
        self.assertEqual(d.cloud_diagnostic(lcl_ft=100,cloud_low_pct=100)["status"],"UNKNOWN")
        self.assertEqual(d.cloud_diagnostic([(900,5),(150,3)])["ft"],900)
        self.assertEqual(d.cloud_diagnostic(vv_ft=0)["status"],"OBSCURED")
    def test_icing_and_stability(self):
        self.assertEqual(d.icing_layer(-3,None),"INSUFFICIENT_SUPERCOOLED_WATER_INPUT")
        self.assertEqual(d.icing_layer(-3,.0002),"MODEL_SUPERCOOLED_LIQUID_PRESENT")
        self.assertGreater(d.stability(10,100,20,21,90,90,1000,990,1,0,3,0)["n_squared_s_inv2"],0)

class METAR(unittest.TestCase):
    def parse(self,body):
        return parse("METAR VVTX 011200Z "+body,"2026-01-01T12:00Z","2026-01-01T12:03Z")
    def test_bounds(self):
        m=self.parse("08005KT 9999 SCT020 20/18 Q1015 NOSIG")
        self.assertEqual(m["vis_lower_m"],10000);self.assertIsNone(m["vis_upper_m"])
        m=self.parse("08005KT 0450 FG BKN002 20/20 Q1015")
        self.assertEqual((m["vis_lower_m"],m["vis_upper_m"]),(450,500))
        self.assertEqual((m["ceiling_lower_ft"],m["ceiling_upper_ft"]),(200,300))
        self.assertEqual(self.parse("00000KT 0000 FG VV///")["ceiling_state"],"UNKNOWN_LAYER_HEIGHT")
    def test_cavok_and_trend(self):
        m=self.parse("00000KT CAVOK 20/18 Q1015 TEMPO 0300 FG BKN001")
        self.assertEqual(m["vis_lower_m"],10000);self.assertEqual(m["ts"],False)
        self.assertEqual(self.parse("08005KT 1000 TSRA BKN010CB")["ts"],True)
        self.assertIsNone(self.parse("NIL")["vis_lower_m"])
    def test_time(self):
        with self.assertRaises(ValueError):parse("METAR VVTX 021200Z NIL","2026-01-01T12:00Z","2026-01-01T12:00Z")
    def test_unsupported(self):
        self.assertIsNone(self.parse("08005KT 3SM SCT020")["vis_lower_m"])
        self.assertIsNone(self.parse("08005KT //// SCT020")["vis_lower_m"])

class MOS(unittest.TestCase):
    def setUp(self):
        self.rows=[sample(1,300,350),sample(2,900,1000),sample(3,10000,None),sample(4,600,1100),sample(10,500,600)]
        self.profile=train(self.rows,"2026-01-05T00:00Z",2)
    def test_censored(self):
        pred=predict(self.profile,"VVTX","ecmwf_ifs","2026-01-10T00:00Z",12,1200)
        q=pred["events"]["visibility:1000"]
        self.assertEqual((q["n"],q["yes"],q["ambiguous"]),(4,2,1))
        self.assertEqual((q["p_lower"],q["p_upper"]),(.5,.75))
        self.assertEqual(pred["events"]["visibility:10000"]["yes"],3)
        json.dumps(pred,allow_nan=False)
    def test_holdout(self):
        r=evaluate(self.rows,self.profile)
        self.assertEqual(r["holdout_rows"],1)
        self.assertEqual(r["events"]["visibility:1000"]["raw_deterministic_brier"],1)
        self.assertEqual(r["events"]["visibility:1000"]["brier_lower"],.0625)
        self.assertEqual(r["events"]["visibility:1000"]["brier_upper"],.25)
    def test_leakage(self):
        self.assertEqual(predict(self.profile,"VVTX","ecmwf_ifs","2026-01-04T00:00Z",12,1200)["status"],"PROFILE_MISMATCH")
        with self.assertRaises(ValueError):train([self.rows[0],self.rows[0]],"2026-01-05T00:00Z",1)
        with self.assertRaises(ValueError):train([dict(self.rows[0],issued="2026-01-01T13:00Z")],"2026-01-05T00:00Z",1)
    def test_sparse(self):
        self.assertEqual(predict(train(self.rows,"2026-01-05T00:00Z",20),"VVTX","ecmwf_ifs","2026-01-10T00:00Z",12,1200)["status"],"INSUFFICIENT_TRAINING")
        self.assertEqual(predict(self.profile,"VVNB","ecmwf_ifs","2026-01-10T00:00Z",12,1200)["status"],"INSUFFICIENT_TRAINING")
    def test_exact_event(self):
        self.assertEqual(event(500,500,500,"visibility"),0)

class Integration(unittest.TestCase):
    def test_archive_join(self):
        obj=test_v2.Adapter();obj.setUp()
        f=archive_rows(obj.raw,"VVTX","2026-12-23T02:00Z")
        o=parse("METAR VVTX 231200Z 08005KT 1000 BR BKN003","2026-12-23T12:00Z","2026-12-23T12:05Z")
        r=join(f,[o])
        self.assertEqual(len(r),1);self.assertEqual(r[0]["raw_visibility_m"],1500)
        with self.assertRaises(ValueError):join(f,[o,o])
    def test_profile_and_old_values(self):
        obj=test_v2.Adapter();obj.setUp()
        h=obj.raw["ifs"]["hourly"];u=obj.raw["ifs"]["hourly_units"]
        h.update(wind_speed_80m=[36],wind_direction_80m=[270],cloud_cover_low=[100]);u.update(wind_speed_80m="km/h",wind_direction_80m="°",cloud_cover_low="%")
        obj.raw["_research_profiles"]=[dict(source="ecmwf_ifs",init="2026-12-23T00:00Z",valid="2026-12-23T12:00Z",cloud_layers_ft_okta=[[400,5]],cloud_complete=True,optics=dict(lwc_kg_m3=.0001,radius_m=.00001,beta_other_m_inv=.001))]
        result=enrich(obj.rows,obj.raw,"VVTX")
        r=result[0]["mos_values"]["physics_mos_v2"]
        self.assertEqual(r["version"],VERSION);self.assertEqual(result[0]["visibility_m"],700)
        self.assertEqual(r["cloud_diagnostic"]["ft"],400);self.assertGreater(r["llws_diagnostic"]["max_adjacent_delta_kt"],20)
        self.assertIsNotNone(r["optical_diagnostic"]["mor_m"])
        json.dumps(result,allow_nan=False)
if __name__=="__main__":unittest.main()

class Nowcast(unittest.TestCase):
    def test_availability_and_age(self):
        from physics_mos_v2.nowcast import persistence
        o=parse("METAR VVTX 011200Z 08005KT 9999 SCT020","2026-01-01T12:00Z","2026-01-01T12:05Z")
        self.assertEqual(persistence([o],"VVTX","2026-01-01T12:02Z","2026-01-01T13:00Z",30)["status"],"NO_FRESH_AVAILABLE_OBSERVATION")
        self.assertEqual(persistence([o],"VVTX","2026-01-01T12:10Z","2026-01-01T13:00Z",30)["visibility_interval_m"],[10000,None])
        self.assertEqual(persistence([o],"VVTX","2026-01-01T13:00Z","2026-01-01T14:00Z",30)["status"],"NO_FRESH_AVAILABLE_OBSERVATION")

class Regime(unittest.TestCase):
    def test_fallback(self):
        rows=[dict(sample(1,300,350),raw_temperature_c=18,raw_dewpoint_c=17.5,raw_low_cloud_pct=90),
              dict(sample(2,400,450),raw_temperature_c=19,raw_dewpoint_c=18.5,raw_low_cloud_pct=90)]
        prof=train(rows,"2026-01-05T00:00Z",2)
        result=predict(prof,"VVTX","ecmwf_ifs","2026-01-10T00:00Z",12,1200,valid="2026-01-10T12:00Z",t=18,td=17.5,low_cloud=90)
        self.assertIn("|",result["group"][-1])
        result=predict(prof,"VVTX","ecmwf_ifs","2026-01-10T00:00Z",12,1200,valid="2026-01-10T12:00Z",t=20,td=10,low_cloud=5)
        self.assertNotIn("|",result["group"][-1])

class PBL(unittest.TestCase):
    def test_neutral_and_stability(self):
        from physics_mos_v2.pbl import wind_at_height,obukhov_length,psi_m
        from physics_mos_v2.physics import neutral_wind
        args=(3,10,20,.1)
        neutral=wind_at_height(*args,length_m=None,surface_layer_top_m=30)
        self.assertAlmostEqual(neutral,neutral_wind(*args))
        self.assertGreater(wind_at_height(*args,length_m=50,surface_layer_top_m=30),neutral)
        self.assertLess(wind_at_height(*args,length_m=-50,surface_layer_top_m=30),neutral)
        self.assertLess(obukhov_length(.3,290,.02),0)
        self.assertIsNone(obukhov_length(.3,290,0))
        self.assertEqual(psi_m(0),0)
        with self.assertRaises(ValueError):wind_at_height(*args,length_m=1,surface_layer_top_m=30)
