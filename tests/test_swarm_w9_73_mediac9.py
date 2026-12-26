import copy, json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-mediac9"
sys.path.insert(0, str(LANE))
from mediac9_checker import check  # noqa: E402
M = json.loads((LANE / "grafo.json").read_text(encoding="utf-8"))

class Mediac9(unittest.TestCase):
    def test_grafo_passa_no_teto(self): self.assertEqual(check(M), [])
    def test_teto_e_travas(self):
        self.assertIs(M["flashable"], False); self.assertIs(M["authorizes"], False)
        self.assertEqual((type(M["hw"]), M["hw"]), (int, 0))
        self.assertIn("nao-flashable", M["veredito"])
    def test_pipeline_nunca_alegado(self):
        self.assertIs(M["pipeline_alegado"], False)
        self.assertIs(M["media_device_presente"], False)
    def test_sensores_disabled_null(self):
        sensores = [e for e in M["entidades"] if e["tipo"] == "sensor"]
        self.assertEqual([e["sensor"] for e in sensores],
                         ["IMX882", "OV20B", "SC820CS"])
        for e in sensores:
            self.assertEqual(e["status"], "disabled")
            for k in ("entity_id", "funcao_mc", "pads"):
                self.assertIsNone(e[k])
            self.assertIs(e["registrada"], False)
    def test_receptor_e_processadores_ausentes(self):
        resto = [e for e in M["entidades"] if e["tipo"] != "sensor"]
        self.assertEqual([e["id"] for e in resto],
                         ["seninf", "camsys-isp", "ccu"])
        for e in resto:
            self.assertEqual(e["status"], "ausente-upstream")
            self.assertIsNone(e["sensor"]); self.assertIs(e["registrada"], False)
    def test_links_nunca_habilitados(self):
        self.assertEqual(len(M["links"]), 5)
        for l in M["links"]:
            self.assertIs(l["habilitado"], False)
            self.assertIs(l["verificado"], False)
            for k in ("source_pad", "sink_pad", "flags"):
                self.assertIsNone(l[k])
    def test_interfaces_ausentes(self):
        self.assertEqual([i["tipo"] for i in M["interfaces"]],
                         ["media", "v4l-video", "v4l-subdev"])
        for i in M["interfaces"]:
            self.assertIs(i["presente"], False)
            for k in ("devnode", "major", "minor"):
                self.assertIsNone(i[k])
    def test_sem_acoes_nem_medicao(self):
        self.assertEqual(M["acoes_agora"], [])
        self.assertIs(M["aplicado"], False); self.assertIs(M["medido"], False)
    def test_fixtures_fail_reprovam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(f=f.name):
                self.assertNotEqual(check(json.loads(f.read_text(encoding="utf-8"))), [])
    def test_fixture_pass_aprova(self):
        d = json.loads((LANE / "fixtures/pass-grafo.json").read_text(encoding="utf-8"))
        self.assertEqual(check(d), [])
    def test_authorizes_string_reprova(self):
        d = copy.deepcopy(M); d["authorizes"] = "false"; self.assertTrue(check(d))
    def test_hw_bool_reprova(self):
        d = copy.deepcopy(M); d["hw"] = False; self.assertTrue(check(d))
    def test_contrabando_acentuado_reprova(self):
        d = copy.deepcopy(M); d["entidades"][0]["lacuna"] = "câmera funcionando"
        self.assertTrue(check(d))
    def test_campo_extra_reprova(self):
        d = copy.deepcopy(M); d["extra"] = 1; self.assertTrue(check(d))
    def test_raiz_nao_objeto_reprova(self): self.assertTrue(check([]))
    def test_cli_grafo_exit0(self):
        r = subprocess.run([sys.executable, str(LANE / "mediac9_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_cli_fixture_fail_exit1(self):
        r = subprocess.run([sys.executable, str(LANE / "mediac9_checker.py"),
                            str(LANE / "fixtures/fail-link-habilitado.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

if __name__ == "__main__":
    unittest.main()
