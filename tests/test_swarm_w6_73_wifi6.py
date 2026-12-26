import copy
import importlib.util
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w6-73-wifi6"


def load_mod(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = load_mod("wifi6_checker")
gen = load_mod("wifi6_gen_fixtures")


def manifest():
    return json.loads((LANE / "manifest.json").read_text())


def fixtures():
    return {p.stem: json.loads(p.read_text())
            for p in sorted((LANE / "fixtures").glob("*.json"))}


class TestW673Wifi6(unittest.TestCase):
    def test_fixtures_todas(self):
        fx = fixtures()
        negativos = [n for n, f in fx.items() if f["esperado"] == "FAIL"]
        self.assertGreaterEqual(len(negativos), 12)
        for nome, f in fx.items():
            with self.subTest(nome):
                try:
                    got = chk.avaliar(f["manifesto"])["veredito"]
                except chk.Fail:
                    got = "FAIL"
                self.assertEqual(got, f["esperado"])

    def test_manifest_honesto_pass_nao_flashable(self):
        r = chk.avaliar(manifest())
        self.assertEqual(r["veredito"], "PASS_OFFLINE")
        self.assertFalse(r["flashable"])
        self.assertFalse(r["authorizes"])
        self.assertEqual(r["gates_pass"], 1)
        m = manifest()
        self.assertEqual(m["score"], {"offline_percent": 20,
                                      "hw_percent": 0})
        self.assertEqual(m["prerequisite"]["lane"], "w5-73-wifi5")
        self.assertEqual(m["prerequisite"]["closure_status"],
                         "blocked-datapath")
        self.assertEqual(m["gates"][2]["status"], "blocked")
        self.assertEqual(m["gates"][5]["status"], "blocked")

    def test_manifest_igual_gerador(self):
        self.assertEqual(manifest(), gen.honest())
        self.assertEqual(fixtures()["pass-desenho-completo-sintetico"]
                         ["manifesto"], gen.complete())

    def test_completo_sintetico_nao_autoriza(self):
        r = chk.avaliar(gen.complete())
        self.assertEqual(r["gates_pass"], 5)
        self.assertFalse(r["authorizes"])
        self.assertFalse(r["flashable"])

    def test_vazio_e_tipos_reprovam(self):
        for bad in ({}, [], None, "x", 0, False):
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(bad)

    def test_false_estrito(self):
        for key in ("flashable", "authorizes_flash",
                    "executes_hardware"):
            for val in ("false", 0, None, []):
                m = gen.honest()
                m[key] = val
                with self.subTest(key=key, val=repr(val)):
                    with self.assertRaises(chk.Fail):
                        chk.avaliar(m)

    def test_estatico_sempre_forbidden(self):
        for st in ("unknown", "enabled-design", "disabled-design",
                   "verified-offline"):
            m = gen.honest()
            gen.mode(m, "static-manual")["status"] = st
            with self.subTest(st=st):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)

    def test_slaac_exige_privacy_dad_accept_ra(self):
        m = gen.honest()
        gen.mode(m, "slaac")["status"] = "enabled-design"
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m["addressing"].update(ipv6_privacy="required-design",
                               dad="required-design")
        with self.assertRaises(chk.Fail):  # ainda sem accept_ra
            chk.avaliar(m)
        m["routing"]["accept_ra"] = "required-design"
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_forwarding_e_hostname_sempre_reprovam(self):
        m = gen.honest()
        m["routing"]["forwarding"] = "enabled-design"
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m = gen.honest()
        m["resolver"]["hostname_disclosure"] = "allowed-design"
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_retry_limitado(self):
        m = gen.complete()
        for val in (True, 0, -1, 11, 1.5, float("nan")):
            mm = copy.deepcopy(m)
            mm["failure"]["max_attempts"] = val
            with self.subTest(val=repr(val)):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(mm)
        mm = copy.deepcopy(m)
        mm["failure"]["max_attempts"] = 10
        self.assertEqual(chk.avaliar(mm)["veredito"], "PASS_OFFLINE")

    def test_metrica_limites(self):
        for val, ok in ((0, True), (10000, True), (10001, False),
                        (-1, False), (True, False), ("600", False)):
            m = gen.complete()
            m["routing"]["default_route_metric"] = val
            with self.subTest(val=repr(val)):
                if ok:
                    self.assertEqual(chk.avaliar(m)["veredito"],
                                     "PASS_OFFLINE")
                else:
                    with self.assertRaises(chk.Fail):
                        chk.avaliar(m)

    def test_nao_finito_reprova(self):
        m = gen.honest()
        m["score"]["offline_percent"] = math.inf
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_vazamento_sem_ecoar(self):
        segredo = ".".join(["192", "0", "2", "1"])
        m = gen.honest()
        m["resolver"]["dns_source"] = segredo
        with self.assertRaises(chk.Fail) as ctx:
            chk.avaliar(m)
        self.assertNotIn(segredo, str(ctx.exception))
        m = gen.honest()
        m["failure"]["fallback"] = "/" + "ho" + "me" + "/x"
        with self.assertRaises(chk.Fail) as ctx:
            chk.avaliar(m)
        self.assertNotIn("/x", str(ctx.exception).split(":")[-1])

    def test_chaves_proibidas(self):
        for key in ("ip_address", "hostname", "dns_server", "duid",
                    "ssid", "gateway"):
            m = gen.honest()
            m[key] = "redacted"
            with self.subTest(key=key):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)

    def test_gate_sem_fecho_w5(self):
        m = gen.complete()
        m["prerequisite"] = {"lane": "w5-73-wifi5",
                             "closure_status": "pending",
                             "evidence": None}
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_score_recalculado(self):
        m = gen.honest()
        m["score"]["offline_percent"] = 21
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_matriz_coerente(self):
        matriz = json.loads((LANE / "matriz.json").read_text())
        self.assertEqual(matriz["lane"], "w6-73-wifi6")
        self.assertFalse(matriz["flashable"])
        self.assertFalse(matriz["authorizes"])
        self.assertEqual(matriz["hw_percent"], 0)
        self.assertEqual([g["id"] for g in matriz["gates"]],
                         ["G0", "G1", "G2", "G3", "G4", "G5"])

    def test_cli_manifest_e_fixtures(self):
        r = subprocess.run(
            [sys.executable, str(LANE / "wifi6_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("authorizes=false", r.stdout)
        r = subprocess.run(
            [sys.executable, str(LANE / "wifi6_checker.py"),
             "--fixtures"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
