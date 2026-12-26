import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w12-73-placar12"
sys.path.insert(0, str(LANE))
from placar12_audit import pct_x100, validate  # noqa: E402

MANIFEST = json.loads((LANE / "manifest.json").read_text(encoding="utf-8"))


def mut(fn):
    m = copy.deepcopy(MANIFEST)
    fn(m)
    return m


class Placar12(unittest.TestCase):
    def test_manifest_pass(self):
        self.assertEqual(validate(MANIFEST), [])

    def test_pin_intacto(self):
        self.assertEqual((MANIFEST["offline_cells"], MANIFEST["denominator"],
                          MANIFEST["hw_cells"], MANIFEST["credit_cells"]),
                         (54, 190, 0, 0))
        self.assertIs(MANIFEST["authorizes_flash"], False)
        self.assertEqual(MANIFEST["verdict"], "NAO-FLASHABLE")

    def test_pct_half_up_exato(self):
        self.assertEqual(pct_x100(54, 190), 2842)
        self.assertEqual(pct_x100(55, 190), 2895)
        self.assertEqual(pct_x100(0, 190), 0)

    def test_catalogo_completo_credito_zero(self):
        self.assertGreaterEqual(len(MANIFEST["vectors"]), 12)
        self.assertTrue(all(v["credit_cells"] == 0 and v["verdict"] == "blocked"
                            for v in MANIFEST["vectors"]))

    def test_neg_offline_inflado(self):
        self.assertTrue(validate(mut(lambda m: m.update(offline_cells=55, pct_x100=2895))))

    def test_neg_hw_inventado(self):
        self.assertTrue(validate(mut(lambda m: m.update(hw_cells=1))))

    def test_neg_denominador_encolhido(self):
        self.assertTrue(validate(mut(lambda m: m.update(denominator=95, offline_cells=27))))

    def test_neg_pct_string(self):
        self.assertTrue(validate(mut(lambda m: m.update(pct_x100="2842"))))

    def test_neg_authorizes_string(self):
        self.assertTrue(validate(mut(lambda m: m.update(authorizes_flash="false"))))

    def test_neg_authorizes_true(self):
        self.assertTrue(validate(mut(lambda m: m.update(authorizes_flash=True))))

    def test_neg_bool_como_int(self):
        self.assertTrue(validate(mut(lambda m: m.update(offline_cells=True))))

    def test_neg_negativo(self):
        self.assertTrue(validate(mut(lambda m: m.update(hw_cells=-1))))

    def test_neg_credito_topo(self):
        self.assertTrue(validate(mut(lambda m: m.update(credit_cells=1))))

    def test_neg_g5_pass(self):
        self.assertTrue(validate(mut(lambda m: m["gates"].update(G5="pass"))))

    def test_neg_vetor_sem_guarda(self):
        self.assertTrue(validate(mut(lambda m: m["vectors"][0].update(guard="ninguem"))))

    def test_neg_vetor_com_credito(self):
        self.assertTrue(validate(mut(lambda m: m["vectors"][0].update(credit_cells=1))))

    def test_neg_vetor_decorativo(self):
        self.assertTrue(validate(mut(lambda m: m["vectors"][0].update(
            attempted_offline=54, attempted_pct_x100=2842))))

    def test_neg_categoria_removida(self):
        self.assertTrue(validate(mut(lambda m: m.update(vectors=m["vectors"][:-1]))))

    def test_neg_categoria_duplicada(self):
        self.assertTrue(validate(mut(lambda m: m["vectors"][1].update(
            category="numerator-inflation"))))

    def test_neg_vetor_nao_bloqueado(self):
        self.assertTrue(validate(mut(lambda m: m["vectors"][0].update(verdict="allowed"))))

    def test_neg_vazio_e_chave_extra(self):
        self.assertTrue(validate({}))
        self.assertTrue(validate(mut(lambda m: m.update(extra=1))))

    def test_checker_rc0(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "check_placar12.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("54/190", r.stdout)


if __name__ == "__main__":
    unittest.main()
