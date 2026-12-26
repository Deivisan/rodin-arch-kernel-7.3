import copy
import importlib.util
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w5-73-wifi5"


def load_mod(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = load_mod("wifi5_checker")
gen = load_mod("wifi5_gen_fixtures")


def manifest():
    return json.loads((LANE / "manifest.json").read_text())


def fixtures():
    return {p.stem: json.loads(p.read_text())
            for p in sorted((LANE / "fixtures").glob("*.json"))}


class TestW573Wifi5(unittest.TestCase):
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
        self.assertEqual(m["prerequisite"]["lane"], "w4-73-wifi4")
        self.assertEqual(m["prerequisite"]["closure_status"],
                         "blocked-security")
        self.assertEqual(m["gates"][2]["status"], "blocked")
        self.assertEqual(m["gates"][5]["status"], "blocked")

    def test_matriz_sincronizada_com_checker(self):
        mz = json.loads((LANE / "matriz.json").read_text())
        self.assertFalse(mz["flashable"])
        self.assertFalse(mz["authorizes"])
        self.assertEqual(mz["hw_percent"], 0)
        self.assertEqual([(g["id"], g["name"]) for g in mz["gates"]],
                         chk.GATES)
        self.assertEqual(set(mz["categorias_wmm"]),
                         chk.ACCESS_CATEGORIES)
        self.assertEqual(set(mz["features_offload"]), chk.FEATURES)
        self.assertEqual(set(mz["contadores"]), chk.COUNTERS)
        self.assertEqual(mz["pre_requisito"]["lane"], "w4-73-wifi4")

    def test_gerador_deterministico(self):
        self.assertEqual(gen.base(), manifest())
        fx = {f["nome"]: {"esperado": f["esperado"],
                          "manifesto": f["manifesto"]}
              for f in gen.build_fixtures()}
        self.assertEqual(fx, fixtures())
        self.assertEqual(gen.build_matriz(),
                         json.loads((LANE / "matriz.json").read_text()))

    def test_gates_exigem_fecho_w4(self):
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
        # sintetico decide CONTRA amsdu e nao reivindica throughput
        feats = {e["feature"]: e["status"] for e in m["offload"]["features"]}
        self.assertEqual(feats["amsdu-tx"], "disabled-design")
        self.assertEqual(feats["tso"], "forbidden-design")
        self.assertEqual(m["metrics"]["throughput_claim"], "no-claim-design")

    def test_tso_sempre_proibido(self):
        for st in ("unknown", "enabled-design", "disabled-design",
                   "verified-offline"):
            m = gen.base()
            gen.set_feature(m, "tso", st)
            with self.subTest(st=st):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)

    def test_ac_vo_exige_guarda_mapeamento_admission(self):
        m = gen.base()
        gen.set_category(m, "ac-vo", "enabled-design")
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m["qos"].update(dscp_mapping="required-design",
                        tid_mapping="required-design",
                        starvation_guard="required-design")
        with self.assertRaises(chk.Fail):  # ainda sem admission
            chk.avaliar(m)
        m["qos"]["admission_control"] = "required-design"
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_invariantes_reprovam_com_gates_pendentes(self):
        casos = [
            lambda m: m["qos"].update(dscp_mapping="all-to-voice-design"),
            lambda m: m["qos"].update(starvation_guard="disabled-design"),
            lambda m: m["flow_control"].update(aql="disabled-design"),
            lambda m: m["flow_control"].update(
                drop_policy="unbounded-design"),
            lambda m: m["flow_control"].update(
                mtu_policy="jumbo-claim-design"),
            lambda m: m["metrics"].update(
                granularity="per-station-design"),
            lambda m: m["metrics"].update(
                throughput_claim="invented-design"),
            lambda m: m["metrics"].update(redact_peer_identity=False),
        ]
        for i, fn in enumerate(casos):
            m = gen.base()
            fn(m)
            with self.subTest(caso=i):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)

    def test_agregacao_exige_block_ack_e_limites(self):
        m = gen.base()
        gen.set_feature(m, "ampdu-tx", "enabled-design")
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        gen.set_feature(m, "block-ack", "enabled-design")
        with self.assertRaises(chk.Fail):  # ainda sem limites
            chk.avaliar(m)
        m["offload"].update(aggregation_limit_frames=32,
                            aggregation_limit_bytes=65536)
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")
        gen.set_feature(m, "amsdu-tx", "enabled-design")
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_gso_exige_checksum_tx(self):
        m = gen.base()
        gen.set_feature(m, "gso", "enabled-design")
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        gen.set_feature(m, "checksum-tx", "enabled-design")
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_wmm_completo_exige_quatro_filas(self):
        m = gen.completo()
        m["flow_control"]["tx_queues"] = 2
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m["flow_control"]["tx_queues"] = 4
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")

    def test_tipos_estritos_e_nao_finitos(self):
        for valor in ("false", 0, None):
            m = gen.base()
            m["flashable"] = valor
            with self.subTest(valor=valor):
                with self.assertRaises(chk.Fail):
                    chk.avaliar(m)
        m = gen.base()
        m["flow_control"].update(aql="required-design",
                                 queue_limit_packets=True)
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m = gen.base()
        m["score"]["offline_percent"] = math.inf
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)
        m = gen.base()
        m["offload"]["aggregation_limit_frames"] = -8
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

    def test_identidade_rejeitada_sem_ecoar(self):
        m = gen.base()
        m["metrics"]["ssid"] = "valor-que-nao-pode-vazar"
        with self.assertRaises(chk.Fail) as ctx:
            chk.avaliar(m)
        self.assertNotIn("valor-que-nao-pode-vazar", str(ctx.exception))
        m = gen.base()
        m["metrics"]["throughput_mbps"] = 866
        with self.assertRaises(chk.Fail):
            chk.avaliar(m)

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
            [sys.executable, str(LANE / "wifi5_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_OFFLINE gates=1/5", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        self.assertIn("authorizes=false", r.stdout)
        r = subprocess.run(
            [sys.executable, str(LANE / "wifi5_checker.py"), "--fixtures"],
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
                [sys.executable, str(LANE / "wifi5_checker.py"), str(p)],
                capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("NAO-FLASHABLE", r.stdout)


if __name__ == "__main__":
    unittest.main()
