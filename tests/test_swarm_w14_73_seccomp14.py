import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w14-73-seccomp14"
sys.path.insert(0, str(LANE))
from seccomp14_checker import validar  # noqa: E402
from seccomp14_policy import ALLOWLIST_PROPOSTA, avaliar_filtro  # noqa: E402

MATRIZ = json.loads((LANE / "matriz.json").read_text(encoding="utf-8"))
SHA = "a" * 64


def mut(fn):
    m = copy.deepcopy(MATRIZ)
    fn(m)
    return m


class TestSeccomp14(unittest.TestCase):
    def test_matriz_no_teto(self):
        self.assertEqual(validar(MATRIZ), [])
        self.assertIs(MATRIZ["authorizes"], False)
        self.assertIs(MATRIZ["flashable"], False)
        self.assertEqual(MATRIZ["hw"], 0)
        self.assertEqual(MATRIZ["placar"], {"cumpridos": 54, "total": 190})
        self.assertEqual(MATRIZ["gates_cumpridos"], [])
        self.assertEqual(MATRIZ["acoes_agora"], [])

    def test_null_honesto_todos_itens(self):
        for x in MATRIZ["itens"]:
            for k in ("compilado", "presente", "aplicado", "modo",
                      "filtro_sha256", "carga_rc", "prova"):
                self.assertIsNone(x[k], (x["nome"], k))
        self.assertIsNone(MATRIZ["politica"]["modo_medido"])
        self.assertIsNone(MATRIZ["politica"]["config_medido"])
        self.assertIs(MATRIZ["politica"]["aplicado"], False)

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
                [sys.executable, str(LANE / "seccomp14_checker.py"), str(alvo)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, rc, (alvo, r.stdout))

    def test_cli_arquivo_vazio_fail_closed(self):
        vazio = LANE / "fixtures" / ".tmp-vazio.json"
        vazio.write_text("", encoding="utf-8")
        try:
            r = subprocess.run(
                [sys.executable, str(LANE / "seccomp14_checker.py"), str(vazio)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
        finally:
            vazio.unlink()

    def test_syscall_perigosa_rejeitada(self):
        for perigosa in ("mount", "init_module", "kexec_load", "bpf",
                         "ptrace", "io_uring_setup", "reboot"):
            r = avaliar_filtro(ALLOWLIST_PROPOSTA + [perigosa], "errno",
                               True, True, SHA, 0)
            self.assertEqual(r, "rejeitado-desenho:syscall-perigosa", perigosa)

    def test_default_allow_rejeitado(self):
        self.assertEqual(
            avaliar_filtro(ALLOWLIST_PROPOSTA, "allow", True, True, SHA, 0),
            "rejeitado-desenho:default-allow")
        m = mut(lambda m: m["politica"].update(acao_padrao_proposta="allow"))
        self.assertTrue(validar(m))

    def test_sem_arch_check_ou_no_new_privs_rejeita(self):
        self.assertTrue(avaliar_filtro(
            ALLOWLIST_PROPOSTA, "errno", False, True, SHA, 0)
            .endswith("sem-arch-check"))
        self.assertTrue(avaliar_filtro(
            ALLOWLIST_PROPOSTA, "errno", True, False, SHA, 0)
            .endswith("sem-no-new-privs"))
        # "true" string nao e bool: fail-closed
        self.assertTrue(avaliar_filtro(
            ALLOWLIST_PROPOSTA, "log", "true", True, None, None)
            .startswith("rejeitado"))

    def test_enforcing_exige_programa_e_rc_zero(self):
        self.assertEqual(avaliar_filtro(
            ALLOWLIST_PROPOSTA, "errno", True, True, SHA, 0), "aceito-desenho")
        for sha, rc in [(None, 0), ("abc", 0), (SHA, 1), (SHA, False),
                         (SHA, None), (SHA, -1)]:
            self.assertTrue(avaliar_filtro(
                ALLOWLIST_PROPOSTA, "kill-process", True, True, sha, rc)
                .startswith("rejeitado"), (sha, rc))

    def test_log_sem_programa_so_desenho(self):
        self.assertEqual(avaliar_filtro(
            ALLOWLIST_PROPOSTA, "log", True, True, None, None),
            "aceito-desenho")
        m = mut(lambda m: m["itens"][0].update(modo="filter"))
        self.assertTrue(validar(m))  # alegar modo real sem prova reprova
        m = mut(lambda m: m["itens"][2].update(aplicado=True))
        self.assertTrue(validar(m))  # alegar filtro aplicado reprova

    def test_allowlist_vazia_duplicada_desconhecida(self):
        for allow in ([], ["read", "read"], ["syscall_inventada"], "read"):
            self.assertTrue(avaliar_filtro(allow, "log", True, True, None, None)
                            .startswith("rejeitado"), allow)

    def test_tipos_fail_closed(self):
        for fn in [lambda m: m.update(authorizes="false"),
                   lambda m: m.update(hw=False),
                   lambda m: m["placar"].update(cumpridos=-1),
                   lambda m: m.update(notas="  "),
                   lambda m: m["politica"].update(medido=True),
                   lambda m: m["politica"].update(arch_check_obrigatorio=False)]:
            self.assertTrue(validar(mut(fn)))

    def test_gate_enforcing_nao_autorizado(self):
        g = MATRIZ["politica"]["gate_enforcing"]
        self.assertIs(g["transicao_autorizada"], False)
        self.assertIs(g["aplicado"], False)
        self.assertGreaterEqual(g["dias_log_min"], 7)

    def test_gates_g0_g5_fechados(self):
        self.assertEqual([g["estado"] for g in MATRIZ["gates"]],
                         ["nao-cumprido"] * 6)
        self.assertTrue(all(g["evidencia_sha256"] is None
                            for g in MATRIZ["gates"]))

    def test_docs_declaram_limites(self):
        doc = (ROOT / "docs" / "swarm" / "w14-73-seccomp14.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "54/190", "null", "nenhum"):
            self.assertIn(trecho, doc)


if __name__ == "__main__":
    unittest.main()
