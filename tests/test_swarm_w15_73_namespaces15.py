"""Testes da lane w15-73-namespaces15 (desenho de namespaces)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w15-73-namespaces15"
sys.path.insert(0, str(LANE_DIR))

import namespaces15_checker as checker  # noqa: E402
import namespaces15_policy as policy  # noqa: E402


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class TestNamespaces15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matriz = load_json(LANE_DIR / "namespaces15_matriz.json")
        cls.fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))

    def test_matriz_passa_no_teto_bloqueado(self):
        self.assertEqual(checker.validate(self.matriz), [])
        self.assertEqual(self.matriz["veredito"], policy.VEREDITO_TETO)

    def test_matriz_igual_ao_build(self):
        self.assertEqual(self.matriz, policy.build_matriz())

    def test_nao_flashable_hw_zero_authorizes_false(self):
        self.assertIs(self.matriz["flashable"], False)
        self.assertIs(self.matriz["authorizes"], False)
        self.assertEqual(self.matriz["hw"], 0)
        self.assertEqual(self.matriz["rc"], 0)

    def test_gates_nenhum_cumprido_e_placar_intacto(self):
        self.assertEqual([g["gate"] for g in self.matriz["gates"]],
                         ["G0", "G1", "G2", "G3", "G4", "G5"])
        self.assertTrue(all(g["estado"] == "nao-cumprido"
                            for g in self.matriz["gates"]))
        self.assertEqual(self.matriz["gates_cumpridos"], [])
        self.assertEqual(self.matriz["placar"], {"feitos": 54, "total": 190})

    def test_presenca_toda_null(self):
        self.assertTrue(self.matriz["presenca"])
        self.assertTrue(all(v is None
                            for v in self.matriz["presenca"].values()))

    def test_oito_tipos_presenca_null_nada_criado(self):
        tipos = self.matriz["tipos"]
        self.assertEqual([t["tipo"] for t in tipos],
                         ["mount", "uts", "ipc", "pid", "net", "user",
                          "cgroup", "time"])
        for t in tipos:
            self.assertIsNone(t["presenca"])
            self.assertIs(t["criado_agora"], False)
            self.assertIs(t["exige_gates"], True)

    def test_sem_container_alegado(self):
        c = self.matriz["container"]
        self.assertIs(c["criado"], False)
        self.assertEqual(c["quantidade_criada"], 0)
        self.assertIs(c["processo_em_namespace_novo"], False)
        for campo in ("runtime", "imagem", "nome", "id", "rootfs",
                      "rede", "pid_init"):
            self.assertIsNone(c[campo])

    def test_namespace_nao_eh_container_nem_fronteira(self):
        rel = self.matriz["relacao"]
        self.assertEqual(rel["lane_cgroup_referencia"], "w9-73-cgroup9")
        self.assertEqual(rel["lane_lsm_referencia"], "w9-73-lsm9")
        self.assertIs(rel["namespace_eh_container"], False)
        self.assertIs(rel["namespace_sozinho_eh_fronteira_seguranca"],
                      False)
        self.assertIs(rel["container_exige_mais_que_namespace"], True)
        self.assertIs(rel["duplica_cgroup9"], False)
        self.assertIs(rel["duplica_lsm9"], False)

    def test_decisao_nada_autorizado_agora(self):
        for linha in self.matriz["decisao_desenho"]:
            self.assertIs(linha["exige_gates"], True)
            self.assertIs(linha["autorizado_agora"], False)
        self.assertEqual(self.matriz["acoes_agora"], [])

    def test_resumo_recomputa_zero(self):
        self.assertEqual(self.matriz["resumo"], {
            "tipos": 8, "cenarios": 6, "autorizados_agora": 0,
            "namespaces_criados": 0, "containers_criados": 0})

    def test_fixtures_minimo_e_todas_coerentes(self):
        self.assertGreaterEqual(len(self.fixtures), 13)
        for path in self.fixtures:
            erros = checker.validate(load_json(path))
            if path.name.startswith("pass-"):
                self.assertEqual(erros, [], path.name)
            else:
                self.assertTrue(erros, path.name)

    def test_mutacoes_criticas_reprovam(self):
        mutacoes = [
            lambda d: d.update(authorizes="false"),
            lambda d: d.update(hw=True),
            lambda d: d["presenca"].update(config_user_ns=True),
            lambda d: d["presenca"].update(
                sysctl_max_user_namespaces=15000),
            lambda d: d["container"].update(criado=True),
            lambda d: d["container"].update(runtime="runtime-x"),
            lambda d: d["relacao"].update(namespace_eh_container=True),
            lambda d: d["decisao_desenho"][4].update(
                autorizado_agora=True),
            lambda d: d.update(acoes_agora=["criar-container-agora"]),
            lambda d: d["lacunas"].append("executar unshare agora"),
        ]
        for mut in mutacoes:
            doc = copy.deepcopy(self.matriz)
            mut(doc)
            self.assertTrue(checker.validate(doc))

    def test_checker_cli_matriz_ok_e_fixture_falha(self):
        ok = subprocess.run(
            [sys.executable, "-B",
             str(LANE_DIR / "namespaces15_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, "-B",
             str(LANE_DIR / "namespaces15_checker.py"),
             str(LANE_DIR / "fixtures" / "fail-container-criado.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)

    def test_gen_deterministico(self):
        esperado = policy.build_fixtures()
        self.assertGreaterEqual(len(esperado), 13)
        for nome, doc in esperado.items():
            self.assertEqual(
                load_json(LANE_DIR / "fixtures" / (nome + ".json")), doc)


if __name__ == "__main__":
    unittest.main()
