import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w14-73-landlock14"
sys.path.insert(0, str(LANE))
from landlock14_checker import validar  # noqa: E402
from landlock14_model import MAX_CAMADAS, avaliar_ruleset  # noqa: E402

MATRIZ = json.loads(
    (LANE / "landlock14_matriz.json").read_text(encoding="utf-8"))
FS1 = ["execute", "read_file", "read_dir", "write_file"]


def mut(fn):
    m = copy.deepcopy(MATRIZ)
    fn(m)
    return m


class TestLandlock14(unittest.TestCase):
    def test_matriz_no_teto(self):
        self.assertEqual(validar(MATRIZ), [])
        self.assertIs(MATRIZ["authorizes"], False)
        self.assertIs(MATRIZ["flashable"], False)
        self.assertEqual(MATRIZ["hw"], 0)
        self.assertEqual(MATRIZ["placar"], {"cumpridos": 54, "total": 190})
        self.assertEqual(MATRIZ["gates_cumpridos"], [])

    def test_presenca_null_honesto(self):
        for k in ("config_security_landlock", "landlock_na_lista_lsm",
                  "abi_version_medido", "syscalls_presentes", "prova"):
            self.assertIsNone(MATRIZ["presenca"][k], k)

    def test_sem_policy_aplicada(self):
        d = MATRIZ["desenho"]
        for k in ("aplicado", "medido", "ruleset_criado",
                  "restrict_self_executado", "policy_aplicada"):
            self.assertIs(d[k], False, k)

    def test_fixtures_negativas_rejeitam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            dados = json.loads(f.read_text(encoding="utf-8"))
            self.assertTrue(validar(dados), f.name)

    def test_fixture_pass_e_cli(self):
        for alvo, rc in [(LANE / "landlock14_matriz.json", 0),
                         (LANE / "fixtures" / "pass-matriz.json", 0),
                         (LANE / "fixtures" / "fail-abi-alegado.json", 1)]:
            r = subprocess.run(
                [sys.executable, str(LANE / "landlock14_checker.py"),
                 str(alvo)], capture_output=True, text=True)
            self.assertEqual(r.returncode, rc, (alvo, r.stdout))

    def test_cli_arquivo_vazio_fail_closed(self):
        vazio = LANE / "fixtures" / ".tmp-vazio.json"
        vazio.write_text("", encoding="utf-8")
        try:
            r = subprocess.run(
                [sys.executable, str(LANE / "landlock14_checker.py"),
                 str(vazio)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
        finally:
            vazio.unlink()

    def test_abi_minima_por_direito(self):
        # refer>=2, truncate>=3, net>=4, ioctl_dev>=5, escopo>=6
        casos = [(1, FS1 + ["refer"], [], []),
                 (2, FS1 + ["truncate"], [], []),
                 (3, FS1, ["connect_tcp"], []),
                 (4, FS1 + ["ioctl_dev"], [], []),
                 (5, FS1, [], ["signal"])]
        for abi, fs, net, scoped in casos:
            self.assertTrue(avaliar_ruleset(
                abi, fs, net, scoped, [], True, 1).startswith("rejeitado"),
                abi)
        self.assertEqual(avaliar_ruleset(
            6, FS1 + ["refer", "truncate", "ioctl_dev"],
            ["bind_tcp", "connect_tcp"],
            ["abstract_unix_socket", "signal"], [], True, 1),
            "aceito-desenho")

    def test_allowed_subset_de_handled(self):
        regra = [{"tipo": "path_beneath", "allowed": ["write_file"],
                  "porta": None}]
        self.assertTrue(avaliar_ruleset(
            1, ["read_file"], [], [], regra, True, 1)
            .startswith("rejeitado"))
        self.assertEqual(avaliar_ruleset(
            1, FS1, [], [], regra, True, 1), "aceito-desenho")

    def test_no_new_privs_obrigatorio(self):
        for nnp in (False, None, "true", 1):
            self.assertTrue(avaliar_ruleset(
                1, FS1, [], [], [], nnp, 1).startswith("rejeitado"), nnp)

    def test_camadas_e_tipos_fail_closed(self):
        for camadas in (0, -1, MAX_CAMADAS + 1, True, "1"):
            self.assertTrue(avaliar_ruleset(
                1, FS1, [], [], [], True, camadas).startswith("rejeitado"),
                camadas)
        self.assertEqual(avaliar_ruleset(
            1, FS1, [], [], [], True, MAX_CAMADAS), "aceito-desenho")
        for abi in (0, 7, True, "6", None):
            self.assertTrue(avaliar_ruleset(
                abi, FS1, [], [], [], True, 1).startswith("rejeitado"), abi)

    def test_regras_net_port_e_path(self):
        net = lambda porta: [{"tipo": "net_port",
                              "allowed": ["connect_tcp"], "porta": porta}]
        self.assertEqual(avaliar_ruleset(
            4, FS1, ["connect_tcp"], [], net(443), True, 1),
            "aceito-desenho")
        for porta in (0, -1, 65536, True, None):
            self.assertTrue(avaliar_ruleset(
                4, FS1, ["connect_tcp"], [], net(porta), True, 1)
                .startswith("rejeitado"), porta)
        # path_beneath com porta, tipo desconhecido, allowed vazio
        for regra in ([{"tipo": "path_beneath", "allowed": ["read_file"],
                        "porta": 80}],
                      [{"tipo": "outra", "allowed": ["read_file"],
                        "porta": None}],
                      [{"tipo": "path_beneath", "allowed": [],
                        "porta": None}]):
            self.assertTrue(avaliar_ruleset(
                1, FS1, [], [], regra, True, 1).startswith("rejeitado"))

    def test_handled_vazio_duplicado_desconhecido(self):
        for fs in ([], ["read_file", "read_file"], ["voar"], "read_file"):
            self.assertTrue(avaliar_ruleset(
                1, fs, [], [], [], True, 1).startswith("rejeitado"), fs)

    def test_tipos_matriz_fail_closed(self):
        for fn in [lambda m: m.update(authorizes="false"),
                   lambda m: m.update(hw=False),
                   lambda m: m["placar"].update(cumpridos=-1),
                   lambda m: m.update(notas="  "),
                   lambda m: m["presenca"].update(abi_version_medido=6),
                   lambda m: m["desenho"].update(policy_aplicada=True),
                   lambda m: m["desenho"].update(exige_no_new_privs=False)]:
            self.assertTrue(validar(mut(fn)))

    def test_gates_g0_g5_fechados(self):
        self.assertEqual([g["estado"] for g in MATRIZ["gates"]],
                         ["nao-cumprido"] * 6)
        self.assertTrue(all(g["evidencia_sha256"] is None
                            for g in MATRIZ["gates"]))

    def test_docs_declaram_limites(self):
        doc = (ROOT / "docs" / "swarm" /
               "w14-73-landlock14.md").read_text(encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "54/190", "null", "lsm9"):
            self.assertIn(trecho, doc)


if __name__ == "__main__":
    unittest.main()
