import copy
import importlib.util
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-wifi3"


def load_mod(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = load_mod("check_wifi3")
gen = load_mod("gen_fixtures")


def manifest():
    return json.loads((LANE / "manifest.json").read_text())


def fixtures():
    return {p.stem: json.loads(p.read_text())
            for p in sorted((LANE / "fixtures").glob("*.json"))}


class TestW373Wifi3(unittest.TestCase):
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
        m = manifest()
        self.assertEqual(m["score"], {"offline_percent": 20,
                                      "hw_percent": 0})
        self.assertEqual(m["prerequisite"]["closure_status"], "blocked-core")
        self.assertEqual(m["lifecycle"]["current_state"], "rfkill-blocked")
        self.assertEqual(m["gates"][2]["status"], "blocked")

    def test_matriz_sincronizada_com_checker(self):
        mz = json.loads((LANE / "matriz.json").read_text())
        self.assertFalse(mz["flashable"])
        self.assertEqual([(g["id"], g["name"]) for g in mz["gates"]],
                         chk.GATES)
        self.assertEqual({tuple(t) for t in mz["transicoes"]},
                         chk.TRANSITIONS)
        self.assertEqual(set(mz["estado_atual_ok"]), chk.CURRENT_OK)
        self.assertEqual({tuple(i) for i in mz["interfaces"]},
                         chk.INTERFACES)

    def test_gerador_deterministico(self):
        self.assertEqual(gen.base(), manifest())
        fx = {f["nome"]: f for f in gen.build_fixtures()}
        self.assertEqual(fx, fixtures())
        self.assertEqual(gen.build_matriz(),
                         json.loads((LANE / "matriz.json").read_text()))

    def test_runtime_exige_fecho_w2(self):
        m = gen.completo()
        m["prerequisite"].update(closure_status="pending", evidence=None)
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_estado_atual_sem_rf(self):
        for st in ("idle-up", "scanning", "associating", "connected",
                   "suspended", "recovering"):
            m = manifest()
            m["lifecycle"]["current_state"] = st
            with self.subTest(st), self.assertRaises(chk.Fail):
                chk.avaliar(m)

    def test_transicoes_conjunto_exato(self):
        m = manifest()
        m["lifecycle"]["transitions"].append(
            {"from": "suspended", "to": "connected", "trigger": "resume",
             "guard": "none"})
        with self.assertRaises(chk.Fail):  # resume nunca volta a connected
            chk.avaliar(m)
        m = manifest()
        m["lifecycle"]["transitions"].pop()
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_monitor_nunca_enabled_ap_exige_regdb(self):
        for role in ("monitor", "ap"):
            m = manifest()
            for e in m["interfaces"]:
                if e["role"] == role:
                    e["status"] = "enabled-design"
            with self.subTest(role), self.assertRaises(chk.Fail):
                chk.avaliar(m)

    def test_coexistencia_antena_compartilhada(self):
        m = manifest()
        m["coexistence"].update(shared_antenna="shared",
                                arbitration="not-needed")
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m["coexistence"]["arbitration"] = "required"
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_power_wowlan_coerente(self):
        m = gen.completo()
        m["power"].update(suspend_policy="keep-connected-wowlan",
                          wowlan="enabled-design",
                          wake_sources=["magic-packet"])
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")
        m["power"]["wake_sources"] = []
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_recovery_retry_limitado(self):
        for v in (-1, 4, 99, True, 1.5):
            m = manifest()
            m["recovery"]["max_attempts"] = v
            with self.subTest(v), self.assertRaises(chk.Fail):
                chk.avaliar(m)
        m = manifest()
        m["recovery"].update(fw_crash_action="auto-reload", max_attempts=2)
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_observabilidade_redacao_invariante(self):
        for k in ("redact_ssid", "redact_mac", "redact_psk"):
            for v in (False, 0, "true", None):
                m = manifest()
                m["observability"][k] = v
                with self.subTest((k, v)), self.assertRaises(chk.Fail):
                    chk.avaliar(m)

    def test_gates_monotonicos_e_g5_nunca(self):
        fx = fixtures()
        for nome in ("fail-gate-pulado", "fail-g5-pass"):
            with self.subTest(nome), self.assertRaises(chk.Fail):
                chk.avaliar(fx[nome]["manifesto"])

    def test_score_recalculado_e_hw_zero(self):
        for campo, valor in (("offline_percent", 21), ("hw_percent", 1),
                             ("offline_percent", True),
                             ("offline_percent", math.nan)):
            m = manifest()
            m["score"][campo] = valor
            with self.subTest((campo, valor)), self.assertRaises(chk.Fail):
                chk.avaliar(m)

    def test_tipos_estritos_e_formato(self):
        for mut in (lambda m: m.update(flashable=0),
                    lambda m: m.update(authorizes_flash="false"),
                    lambda m: m.update(kernel_target=7.3),
                    lambda m: m.pop("recovery"),
                    lambda m: m["power"].update(wowlan="on")):
            m = manifest()
            mut(m)
            with self.assertRaises(chk.Fail):
                chk.avaliar(m)
        for lixo in (None, [], {}, "x", 7):
            with self.assertRaises(chk.Fail):
                chk.avaliar(lixo)

    def test_privacidade_nao_ecoa(self):
        m = manifest()
        m["gates"][0]["evidence"]["ref"] = "docs/aa:bb:cc:dd:ee:ff.md"
        with self.assertRaises(chk.Fail) as ctx:
            chk.avaliar(m)
        self.assertNotIn("aa:bb", str(ctx.exception))
        m = manifest()
        m["regulatory"]["country_code"] = "BR"
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_cli_pass_fixtures_e_ilegivel(self):
        script = str(LANE / "check_wifi3.py")
        r = subprocess.run([sys.executable, script],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        r = subprocess.run([sys.executable, script, "--fixtures"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, script, "/nao/existe.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
