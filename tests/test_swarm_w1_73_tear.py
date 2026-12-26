import copy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-tear"
sys.path.insert(0, str(LANE))
import tear_check
BASE = json.loads((LANE / "avaliacao.json").read_text())
def mut(fn):
    d = copy.deepcopy(BASE); fn(d); return tear_check.check(d)
class T(unittest.TestCase):
    def test_01_limpo(self): self.assertEqual(tear_check.check(BASE), [])
    def test_02_fixtures_rejeitadas(self):
        fs = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fs), 8)
        for f in fs: self.assertTrue(tear_check.check(json.loads(f.read_text())), f.name)
    def test_03_flashable(self): self.assertTrue(mut(lambda d: d.update(flashable=True)))
    def test_04_flashable_string(self): self.assertTrue(mut(lambda d: d.update(flashable="false")))
    def test_05_hw(self):
        self.assertTrue(mut(lambda d: d.update(hw=1)))
        self.assertTrue(mut(lambda d: d.update(hw=False)))
    def test_06_autoriza(self):
        self.assertTrue(mut(lambda d: d.update(authorizes_load=True)))
        self.assertTrue(mut(lambda d: d.update(authorizes_flash=True)))
    def test_07_adotado_instalado_executado(self):
        for k in ["adopted", "installed_here", "executed_here"]:
            self.assertTrue(mut(lambda d, k=k: d["tear_facts"].update({k: True})), k)
    def test_08_fatos_inventados(self):
        self.assertTrue(mut(lambda d: d["tear_facts"].update(license="Apache-2.0")))
        self.assertTrue(mut(lambda d: d["tear_facts"].update(latest_release="v1.0.0")))
        self.assertTrue(mut(lambda d: d["tear_facts"].update(pre_1_0=False)))
    def test_09_usos_proibidos_promovidos(self):
        for k in ["prova_hardware_kernel", "substituir_unittest_checker",
                  "executar_no_aparelho_rodin", "gate_de_flash_ou_merge"]:
            self.assertTrue(mut(lambda d, k=k: d["usos"].update({k: "candidato_desenho"})), k)
    def test_10_gate_fechado_ou_removido(self):
        self.assertTrue(mut(lambda d: d["gates"][0].update(status="closed")))
        self.assertTrue(mut(lambda d: d["gates"].pop()))
        self.assertTrue(mut(lambda d: d["gates"][1].update(trava="")))
    def test_11_proibida_removida(self):
        self.assertTrue(mut(lambda d: d["acoes_proibidas"].remove("instalar_tear_nesta_lane")))
    def test_12_chave_extra_e_veredito(self):
        self.assertTrue(mut(lambda d: d.update(extra=1)))
        self.assertTrue(mut(lambda d: d.update(veredito="ADOTADO")))
        self.assertTrue(mut(lambda d: d.update(marker="FLASHABLE")))
    def test_13_cli_limpo_e_fixture(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "tear_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); o = json.loads(r.stdout)
        self.assertEqual(o["verdict"], "TEAR_CANDIDATO_OFFLINE_NAO_ADOTADO_GATES_ABERTOS")
        self.assertFalse(o["adopted"]); self.assertFalse(o["installed_here"])
        r = subprocess.run([sys.executable, "-B", str(LANE / "tear_check.py"),
                            str(LANE / "fixtures/fail_adotado.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
    def test_14_docs_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w1-73-tear.md").read_text()
        for s in ["NAO-FLASHABLE", "anomalyco/tear", "v0.4.0", "G1", "não adotado"]:
            self.assertIn(s, doc)
if __name__ == "__main__": unittest.main()
