import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w9-73-lsm9"
sys.path.insert(0, str(LANE))
from lsm9_checker import validar  # noqa: E402
from lsm9_policy import ORDEM_PROPOSTA, avaliar_stacking  # noqa: E402

MATRIZ = json.loads((LANE / "matriz.json").read_text(encoding="utf-8"))


def mut(fn):
    m = copy.deepcopy(MATRIZ)
    fn(m)
    return m


class TestLsm9(unittest.TestCase):
    def test_matriz_no_teto(self):
        self.assertEqual(validar(MATRIZ), [])
        self.assertIs(MATRIZ["authorizes"], False)
        self.assertEqual(MATRIZ["hw"], 0)
        self.assertEqual(MATRIZ["placar"], {"cumpridos": 54, "total": 190})
        self.assertEqual(MATRIZ["gates_cumpridos"], [])

    def test_null_honesto_todos_lsms(self):
        for x in MATRIZ["lsms"]:
            for k in ("compilado", "ativo", "modo", "politica_carregada",
                      "politica_sha256", "carga_rc", "prova"):
                self.assertIsNone(x[k], (x["nome"], k))
        self.assertIsNone(MATRIZ["politica"]["ordem_medida"])

    def test_fixtures_negativas_rejeitam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            dados = json.loads(f.read_text(encoding="utf-8"))
            self.assertTrue(validar(dados), f.name)

    def test_fixture_pass_e_cli(self):
        for alvo, rc in [(LANE / "matriz.json", 0),
                         (LANE / "fixtures" / "pass-matriz.json", 0),
                         (LANE / "fixtures" / "fail-hw-bool.json", 1)]:
            r = subprocess.run(
                [sys.executable, str(LANE / "lsm9_checker.py"), str(alvo)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, rc, (alvo, r.stdout))

    def test_cli_arquivo_vazio_fail_closed(self):
        vazio = LANE / "fixtures" / ".tmp-vazio.json"
        vazio.write_text("", encoding="utf-8")
        try:
            r = subprocess.run(
                [sys.executable, str(LANE / "lsm9_checker.py"), str(vazio)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
        finally:
            vazio.unlink()

    def test_stacking_major_duplo_rejeitado(self):
        self.assertTrue(avaliar_stacking(
            ["selinux", "apparmor"], "permissive", None, None)
            .startswith("rejeitado"))

    def test_stacking_precedencia_e_duplicado(self):
        self.assertTrue(avaliar_stacking(
            ["apparmor", "lockdown"], "permissive", None, None)
            .startswith("rejeitado"))
        self.assertTrue(avaliar_stacking(
            ["yama", "yama"], "permissive", None, None)
            .startswith("rejeitado"))
        self.assertTrue(avaliar_stacking([], "permissive", None, None)
            .startswith("rejeitado"))

    def test_enforcing_exige_politica_e_rc_zero(self):
        sha = "a" * 64
        self.assertEqual(avaliar_stacking(
            ORDEM_PROPOSTA, "enforcing", sha, 0), "aceito-desenho")
        for sha2, rc in [(None, 0), ("abc", 0), (sha, 1), (sha, False),
                         (sha, None)]:
            self.assertTrue(avaliar_stacking(
                ORDEM_PROPOSTA, "enforcing", sha2, rc).startswith("rejeitado"))

    def test_permissive_sem_politica_so_desenho(self):
        self.assertEqual(avaliar_stacking(
            ORDEM_PROPOSTA, "permissive", None, None), "aceito-desenho")
        m = mut(lambda m: m["lsms"][0].update(modo="permissive"))
        self.assertTrue(validar(m))  # alegar modo real sem prova reprova

    def test_tipos_fail_closed(self):
        for fn in [lambda m: m.update(authorizes="false"),
                   lambda m: m.update(hw=False),
                   lambda m: m["placar"].update(cumpridos=-1),
                   lambda m: m.update(notas="  "),
                   lambda m: m["politica"].update(medido=True)]:
            self.assertTrue(validar(mut(fn)))

    def test_gate_enforcing_nao_autorizado(self):
        g = MATRIZ["politica"]["gate_enforcing"]
        self.assertIs(g["transicao_autorizada"], False)
        self.assertGreaterEqual(g["dias_permissive_min"], 7)

    def test_gates_g0_g5_fechados(self):
        self.assertEqual([g["estado"] for g in MATRIZ["gates"]],
                         ["nao-cumprido"] * 6)

    def test_docs_declaram_limites(self):
        doc = (ROOT / "docs" / "swarm" / "w9-73-lsm9.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "54/190", "null"):
            self.assertIn(trecho, doc)


if __name__ == "__main__":
    unittest.main()
