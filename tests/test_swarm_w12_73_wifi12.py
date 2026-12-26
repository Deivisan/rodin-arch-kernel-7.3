import copy, json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w12-73-wifi12"
sys.path.insert(0, str(LANE))
import wifi12_checker as chk
import wifi12_gen_fixtures as gen

class Wifi12(unittest.TestCase):
    def test_honesto_pass_g0(self):
        m = gen.honest(); self.assertEqual(chk.check(m), [])
        v = chk.verdict(m)
        self.assertEqual((v["result"], v["gates_pass"], v["offline_percent"]),
                         ("PASS_OFFLINE", 1, 20))
        self.assertIs(v["authorizes"], False); self.assertEqual(v["hw_percent"], 0)
    def test_sintetico_completo_canais_regdom_null(self):
        m = gen.complete(); self.assertEqual(chk.check(m), [])
        self.assertIsNone(m["bands"]["channels"]); self.assertIsNone(m["regdom"]["regdom"])
        self.assertIsNone(m["regdom"]["country_code"])
        self.assertEqual(chk.verdict(m)["offline_percent"], 100)
    def test_manifest_em_disco(self):
        m = json.loads((LANE/"manifest.json").read_text())
        self.assertEqual(chk.check(m), []); self.assertEqual(m["verdict"], "NAO-FLASHABLE")
    def test_fixtures_todas(self):
        files = sorted((LANE/"fixtures").glob("*.json"))
        self.assertGreaterEqual(len(files), 14)
        neg = 0
        for p in files:
            fx = json.loads(p.read_text())
            got = "PASS" if not chk.check(fx["manifest"]) else "FAIL"
            self.assertEqual(got, fx["expect"], p.name)
            neg += fx["expect"] == "FAIL"
        self.assertGreaterEqual(neg, 12)
    def test_cli_honesto(self):
        r = subprocess.run([sys.executable, str(LANE/"wifi12_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); self.assertIn("PASS_OFFLINE gates=1/5", r.stdout)
    def test_cli_fixtures(self):
        r = subprocess.run([sys.executable, str(LANE/"wifi12_checker.py"), "--fixtures"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
    def test_canal_nao_null_reprova_sem_eco(self):
        m = gen.honest(); m["bands"]["channels"] = [999]
        errs = chk.check(m); self.assertTrue(errs)
        self.assertNotIn("999", " ".join(errs))
    def test_regdom_nao_null_reprova_sem_eco(self):
        m = gen.complete(); m["regdom"]["country_code"] = "ZZ"
        errs = chk.check(m); self.assertTrue(errs)
        self.assertNotIn("ZZ", " ".join(errs))
    def test_bool_nao_e_int(self):
        for key, val in [("offline_percent", True), ("hw_percent", False)]:
            m = gen.honest(); m[key] = val; self.assertTrue(chk.check(m), key)
        m = gen.complete(); m["interfaces"]["virtual_interface_limit"] = True
        self.assertTrue(chk.check(m))
    def test_authorizes_variantes(self):
        for val in [True, "false", 0, None]:
            m = gen.honest(); m["authorizes"] = val; self.assertTrue(chk.check(m), repr(val))
    def test_g5_nunca_passa(self):
        m = gen.complete()
        m["gates"]["G5"] = {"status":"pass","evidence":gen.EV("x.md")}
        self.assertTrue(any("G5" in e for e in chk.check(m)))
    def test_sem_fecho_w6_g1_bloqueado(self):
        m = gen.complete()
        m["prerequisite"] = {"lane":"w6-73-wifi6","closure_status":"blocked-l3","evidence":None}
        self.assertTrue(chk.check(m))
    def test_station_only(self):
        for op in ("start_ap","join_ibss","join_mesh"):
            m = gen.honest(); gen.set_op(m, op, "enabled-design")
            self.assertTrue(chk.check(m), op)
        for t in ("ap","monitor","mesh"):
            m = gen.honest(); gen.set_iface(m, t, "enabled-design")
            self.assertTrue(chk.check(m), t)
    def test_identidade_rejeitada_sem_eco(self):
        m = gen.honest(); m["cfg80211"]["ssid"] = "segredo-exemplo"
        errs = chk.check(m); self.assertTrue(errs)
        self.assertNotIn("segredo-exemplo", " ".join(errs))
    def test_entrada_nao_objeto(self):
        self.assertTrue(chk.check([])); self.assertTrue(chk.check(None))
        self.assertIs(chk.verdict([])["authorizes"], False)

if __name__ == "__main__":
    unittest.main()
