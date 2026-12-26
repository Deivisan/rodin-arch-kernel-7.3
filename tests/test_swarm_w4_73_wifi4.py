import copy
import importlib.util
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w4-73-wifi4"


def load_mod(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = load_mod("check_wifi4")
gen = load_mod("gen_fixtures")


def manifest():
    return json.loads((LANE / "manifest.json").read_text())


def fixtures():
    return {p.stem: json.loads(p.read_text())
            for p in sorted((LANE / "fixtures").glob("*.json"))}


class TestW473Wifi4(unittest.TestCase):
    def test_fixtures_todas(self):
        fx = fixtures()
        self.assertGreaterEqual(len(fx), 12)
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
        self.assertEqual(m["prerequisite"]["closure_status"],
                         "blocked-runtime")
        self.assertEqual(m["gates"][2]["status"], "blocked")
        self.assertEqual(m["gates"][5]["status"], "blocked")

    def test_matriz_sincronizada_com_checker(self):
        mz = json.loads((LANE / "matriz.json").read_text())
        self.assertFalse(mz["flashable"])
        self.assertFalse(mz["authorizes"])
        self.assertEqual(mz["hw_percent"], 0)
        self.assertEqual([(g["id"], g["name"]) for g in mz["gates"]],
                         chk.GATES)
        self.assertEqual(set(mz["modos_auth"]), chk.AUTH_MODES)
        self.assertEqual(set(mz["modos_legado_proibidos"]),
                         chk.LEGACY_MODES)
        self.assertEqual(set(mz["modos_exigem_pmf_required"]),
                         chk.PMF_REQUIRED_MODES)
        self.assertEqual(set(mz["bandas"]), chk.BANDS)
        self.assertEqual(set(mz["phy"]), chk.PHYS)

    def test_gerador_deterministico(self):
        self.assertEqual(gen.base(), manifest())
        fx = {f["nome"]: {"esperado": f["esperado"],
                          "manifesto": f["manifesto"]}
              for f in gen.build_fixtures()}
        self.assertEqual(fx, fixtures())
        self.assertEqual(gen.build_matriz(),
                         json.loads((LANE / "matriz.json").read_text()))

    def test_gates_exigem_fecho_w3(self):
        m = gen.completo()
        m["prerequisite"].update(closure_status="pending", evidence=None)
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_completo_sintetico_continua_nao_flashable(self):
        m = gen.completo()
        r = chk.avaliar(m)
        self.assertEqual(r["gates_pass"], 5)
        self.assertFalse(r["flashable"])
        self.assertFalse(r["authorizes"])
        self.assertEqual(m["claimed_verdict"], "NAO-FLASHABLE")
        self.assertEqual(m["score"]["hw_percent"], 0)
        # sintetico decide CONTRA 6ghz/eht: nao inventa capacidade
        bands = {e["band"]: e["status"]
                 for e in m["band_policy"]["bands"]}
        phys = {e["phy"]: e["status"] for e in m["band_policy"]["phy"]}
        self.assertEqual(bands["6ghz"], "forbidden-design")
        self.assertEqual(phys["eht"], "forbidden-design")

    def test_legado_sempre_proibido(self):
        for mode in ("open", "wep", "tkip"):
            for st in ("unknown", "allowed-design", "verified-offline"):
                m = gen.base()
                gen.set_mode(m, mode, st)
                with self.subTest(mode=mode, st=st):
                    with self.assertRaises(chk.Fail):
                        chk.avaliar(m)

    def test_wpa3_owe_exigem_pmf_required(self):
        for mode in ("wpa3-sae", "owe"):
            m = gen.base()
            gen.set_mode(m, mode, "allowed-design")
            m["auth"]["pmf"] = "optional-design"
            with self.subTest(mode=mode):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)
            m["auth"]["pmf"] = "required-design"
            self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_invariantes_reprovam_com_gates_pendentes(self):
        casos = [
            lambda m: m["auth"].update(wps="enabled-design"),
            lambda m: m["auth"].update(enterprise_eap="insecure-design"),
            lambda m: m["credentials"].update(storage="plaintext-design"),
            lambda m: m["credentials"].update(psk_in_manifest=True),
            lambda m: m["scan_privacy"].update(
                probe_mac_randomization="disabled-design"),
            lambda m: m["scan_privacy"].update(
                directed_probes="unrestricted-design"),
        ]
        for i, fn in enumerate(casos):
            m = gen.base()
            fn(m)
            with self.subTest(caso=i):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)

    def test_roaming_exige_histerese_e_vizinhos(self):
        m = gen.base()
        m["roaming"].update(ft_80211r="enabled-design",
                            hysteresis="required-design",
                            roam_trigger="signal-and-failure-design")
        m["auth"]["pmf"] = "required-design"
        with self.assertRaises(chk.Fail):  # sem 802.11k
            chk.avaliar(m)
        m["roaming"]["neighbor_80211k"] = "enabled-design"
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")
        m["roaming"]["hysteresis"] = "disabled-design"
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_largura_exige_phy_e_banda(self):
        m = gen.base()
        m["band_policy"]["channel_width"] = "320-design"
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        gen.set_phy(m, "eht", "allowed-design")
        with self.assertRaises(chk.Fail):  # ainda sem 6ghz
            chk.avaliar(m)
        gen.set_band(m, "6ghz", "allowed-design")
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_tipos_estritos_e_nao_finitos(self):
        for valor in ("false", 0, None):
            m = gen.base()
            m["flashable"] = valor
            with self.subTest(valor=valor):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)
        m = gen.base()
        m["scan_privacy"].update(scan_throttle="required-design",
                                 max_scan_interval_s=True)
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m = gen.base()
        m["score"]["offline_percent"] = math.inf
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_segredo_rejeitado_sem_ecoar(self):
        m = gen.base()
        m["auth"]["psk"] = "valor-que-nao-pode-vazar"
        with self.assertRaises(chk.Fail) as ctx:
            chk.avaliar(m)
        self.assertNotIn("valor-que-nao-pode-vazar", str(ctx.exception))

    def test_score_recalculado_dos_gates(self):
        m = gen.completo()
        m["score"]["offline_percent"] = 80
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m = gen.base()
        m["score"]["hw_percent"] = 1
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_cli_manifest_e_fixtures(self):
        r = subprocess.run(
            [sys.executable, str(LANE / "check_wifi4.py")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_OFFLINE gates=1/5", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        r = subprocess.run(
            [sys.executable, str(LANE / "check_wifi4.py"), "--fixtures"],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        n = len(fixtures())
        self.assertIn(f"fixtures: {n}/{n}", r.stdout)

    def test_cli_manifesto_adulterado_falha(self):
        import tempfile
        m = copy.deepcopy(manifest())
        m["flashable"] = True
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.json"
            p.write_text(json.dumps(m))
            r = subprocess.run(
                [sys.executable, str(LANE / "check_wifi4.py"), str(p)],
                capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("NAO-FLASHABLE", r.stdout)


if __name__ == "__main__":
    unittest.main()
