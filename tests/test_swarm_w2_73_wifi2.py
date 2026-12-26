import copy
import importlib.util
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w2-73-wifi2"


def load_mod(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = load_mod("check_wifi2")
gen = load_mod("gen_fixtures")


def manifest():
    return json.loads((LANE / "manifest.json").read_text())


def fixtures():
    return {p.stem: json.loads(p.read_text())
            for p in sorted((LANE / "fixtures").glob("*.json"))}


class TestW273Wifi2(unittest.TestCase):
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
        self.assertEqual(m["gates"][1]["status"], "blocked")  # core m-unpackaged

    def test_matriz_sincronizada_com_checker(self):
        mz = json.loads((LANE / "matriz.json").read_text())
        self.assertFalse(mz["flashable"])
        self.assertEqual([(g["id"], g["name"]) for g in mz["gates"]],
                         chk.GATES)
        self.assertEqual(mz["firmware_pinado_os3"], chk.PINNED_FW)
        self.assertEqual(set(mz["variantes_proibidas"]),
                         chk.FORBIDDEN_VARIANTS)
        self.assertEqual([tuple(p) for p in mz["precedencia"]],
                         chk.PRECEDENCE)
        self.assertEqual(mz["core_stack"], list(chk.CORE))

    def test_gerador_deterministico(self):
        self.assertEqual(gen.base(), manifest())
        fx = {f["nome"]: f for f in gen.build_fixtures()}
        self.assertEqual(fx, fixtures())
        self.assertEqual(gen.build_matriz(),
                         json.loads((LANE / "matriz.json").read_text()))

    def test_core_m_unpackaged_bloqueia_g1(self):
        m = manifest()
        m["gates"][1].update(status="pass-offline",
                             evidence=copy.deepcopy(gen.EV))
        m["score"]["offline_percent"] = 40
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m["core_stack"] = {k: "y" for k in m["core_stack"]}
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_variantes_proibidas_e_fora_do_fecho(self):
        for mod in ("wlan_drv_gen4m_6897", "wlan_drv_gen4m_6989",
                    "wmt_chrdev_wifi_connac3", "wmt_drv", "mt7921e"):
            m = manifest()
            m["load_order"].append(mod)
            with self.subTest(mod), self.assertRaises(chk.Fail):
                chk.avaliar(m)

    def test_ordem_topologica(self):
        m = manifest()
        m["load_order"].remove("cfg80211")
        m["load_order"].append("cfg80211")  # core depois do gen4m
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m = manifest()
        m["load_order"].remove("wmt_chrdev_wifi_connac2")
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_firmware_pin_os3(self):
        # wifi.cfg OS4 (2334 B) nao e o pin OS3 (2282 B)
        m = manifest()
        for e in m["firmware"]:
            if e["name"] == "wifi.cfg":
                e["size_bytes"] = 2334
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        # connfem.cfg 0 B e intencional e passa no desenho honesto
        self.assertEqual(chk.avaliar(manifest())["veredito"], "PASS_OFFLINE")

    def test_wifi_ram_code_absent_emi(self):
        m = manifest()
        for e in m["firmware"]:
            if e["name"] == "WIFI_RAM_CODE":
                e.update(status="pending", size_bytes=1)
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_regdb_assinado_em_par(self):
        m = manifest()
        m["regdb"].update(regulatory_db_present=True, source="official")
        with self.assertRaises(chk.Fail):  # sem .p7s
            chk.avaliar(m)
        m["regdb"]["regulatory_p7s_present"] = True
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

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
                    lambda m: m.pop("regdb"),
                    lambda m: m["driver"].update(status="pronto")):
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
        m["driver"]["ssid"] = "rede-exemplo"
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_cli_pass_fixtures_e_ilegivel(self):
        script = str(LANE / "check_wifi2.py")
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
