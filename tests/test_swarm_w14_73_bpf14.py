"""Testes w14-73-bpf14: desenho eBPF com BPF_SYSCALL null.
Offline, HW=0, NAO-FLASHABLE, nenhum programa carregado.
Rodar da raiz da arvore:
python3 -m unittest tests.test_swarm_w14_73_bpf14 -v
(ou direto neste arquivo)."""
import copy
import glob
import json
import os
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(RAIZ, "lab", "swarm", "w14-73-bpf14")
sys.path.insert(0, LANE)

import bpf14_checker as checker  # noqa: E402
import bpf14_modelo as modelo  # noqa: E402


def carregar(rel):
    with open(os.path.join(LANE, rel), encoding="utf-8") as fh:
        return json.load(fh)


class TestBpf14(unittest.TestCase):
    def setUp(self):
        self.plano = modelo.plano_pass()

    def bloqueado(self, plano):
        r = checker.avaliar(plano)
        self.assertEqual(r["veredito"], modelo.BLOQUEADO)
        self.assertTrue(r["bloqueadores"])
        self.assertIs(r["authorizes"], False)
        self.assertIs(r["observabilidade_alegada"], False)
        self.assertIs(r["programa_carregado"], False)
        self.assertIs(r["alegacao_observabilidade_bloqueada"], True)
        self.assertEqual(r["hw"], 0)
        return r

    # --- caminho feliz / semantica null ---
    def test_pass_teto_sem_alegar_observabilidade(self):
        r = checker.avaliar(self.plano)
        self.assertEqual(r["veredito"], modelo.TETO)
        self.assertEqual(r["bloqueadores"], [])
        self.assertIs(r["alegacao_observabilidade_bloqueada"], True)
        self.assertIs(r["observabilidade_alegada"], False)
        self.assertIs(r["programa_carregado"], False)
        self.assertIn("BPF_SYSCALL", r["presencas_nulas"])
        self.assertIn("verifier", r["presencas_nulas"])
        self.assertIn("jit-arm64", r["presencas_nulas"])

    def test_fixture_pass_igual_modelo(self):
        self.assertEqual(carregar("fixtures/pass.json"), self.plano)
        self.assertEqual(carregar("matriz.json"), self.plano)

    def test_ancora_herdada_defconfig13(self):
        ancora = self.plano["ancora_bpf_syscall"]
        self.assertEqual(ancora, modelo.ANCORA)
        self.assertIsNone(ancora["valor"])
        self.assertEqual(ancora["fonte_lane"], "w13-73-defconfig13")
        self.assertEqual(ancora["motivo"],
                         "custo-tamanho-boot-nao-medido")
        self.assertIs(ancora["bloqueia_promocao"], False)
        self.assertIs(ancora["bloqueia_alegacao_observabilidade"], True)

    def test_componentes_todos_presenca_null(self):
        self.assertEqual(len(modelo.COMPONENTES), 10)
        for item in self.plano["componentes"]:
            self.assertIsNone(item["presenca"], item["nome"])
            self.assertIs(
                item["bloqueia_alegacao_observabilidade"], True)
        nomes = {i["nome"] for i in self.plano["componentes"]}
        self.assertTrue({"verifier", "jit-arm64", "btf-debug-info",
                         "bpffs", "maps-ringbuf"} <= nomes)

    def test_desenhos_nenhum_carregado(self):
        self.assertEqual(len(modelo.DESENHOS), 4)
        for item in self.plano["desenhos"]:
            self.assertEqual(item["estado"], "desenho-nao-carregado")
            self.assertIs(item["carregado"], False)
            self.assertIsNone(item["attach"])
            self.assertIsNone(item["resultado"])
            self.assertIs(item["observabilidade_alegada"], False)
            self.assertIn("bpf-syscall", item["depende_de"])
            self.assertIn("verifier", item["depende_de"])

    def test_invariantes_sem_carga(self):
        self.assertIs(self.plano["programa_carregado"], False)
        self.assertEqual(self.plano["programas_carregados"], 0)
        self.assertIs(self.plano["attach_realizado"], False)
        self.assertIs(self.plano["syscall_bpf_executada"], False)
        self.assertIs(self.plano["observabilidade_alegada"], False)

    # --- fixtures negativas (>=12 exigidos) ---
    def test_todas_fixtures_fail_bloqueiam(self):
        fails = sorted(glob.glob(os.path.join(LANE, "fixtures",
                                              "fail-*.json")))
        self.assertGreaterEqual(len(fails), 12)
        for caminho in fails:
            with self.subTest(fixture=os.path.basename(caminho)):
                with open(caminho, encoding="utf-8") as fh:
                    self.bloqueado(json.load(fh))

    # --- negativos diretos, um defeito cada ---
    def test_presenca_null_nao_e_bool_nem_string(self):
        for valor in (True, False, "presente", "null", "", 0, 1):
            p = copy.deepcopy(self.plano)
            comp = next(i for i in p["componentes"]
                        if i["nome"] == "verifier")
            comp["presenca"] = valor
            p["matriz_sha256"] = modelo.matriz_sha256(
                p["ancora_bpf_syscall"], p["componentes"], p["desenhos"])
            with self.subTest(valor=valor):
                self.bloqueado(p)

    def test_ancora_promovida_bloqueia(self):
        for valor in ("y", "n", "m", "null", False, 0):
            p = copy.deepcopy(self.plano)
            p["ancora_bpf_syscall"]["valor"] = valor
            p["matriz_sha256"] = modelo.matriz_sha256(
                p["ancora_bpf_syscall"], p["componentes"], p["desenhos"])
            with self.subTest(valor=valor):
                self.bloqueado(p)

    def test_apagar_componente_ou_desenho_bloqueia(self):
        # Ausencia nao resolve null: some da matriz = bloqueado.
        p = copy.deepcopy(self.plano)
        p["componentes"] = [c for c in p["componentes"]
                            if c["nome"] != "jit-arm64"]
        p["matriz_sha256"] = modelo.matriz_sha256(
            p["ancora_bpf_syscall"], p["componentes"], p["desenhos"])
        self.bloqueado(p)
        p = copy.deepcopy(self.plano)
        p["desenhos"] = p["desenhos"][:-1]
        p["matriz_sha256"] = modelo.matriz_sha256(
            p["ancora_bpf_syscall"], p["componentes"], p["desenhos"])
        self.bloqueado(p)

    def test_flags_tipo_estrito(self):
        for campo, valor in (("authorizes", 0), ("executar", "false"),
                             ("flashable", None),
                             ("nao_flashable", 1), ("hw", True),
                             ("hw", -1), ("hw", "0"),
                             ("programa_carregado", 0),
                             ("programas_carregados", False),
                             ("programas_carregados", -1),
                             ("observabilidade_alegada", "false"),
                             ("syscall_bpf_executada", 0)):
            p = copy.deepcopy(self.plano)
            p[campo] = valor
            with self.subTest(campo=campo, valor=valor):
                self.bloqueado(p)

    def test_identidade_e_proibidos(self):
        for campo, valor in (("lane", "w13-73-defconfig13"),
                             ("kernel", "6.6"), ("device", "outro"),
                             ("soc", "MT6897")):
            p = copy.deepcopy(self.plano)
            p[campo] = valor
            with self.subTest(campo=campo):
                self.bloqueado(p)
        p = copy.deepcopy(self.plano)
        p["proibidos"] = p["proibidos"] + ["flash"]
        self.bloqueado(p)

    def test_fora_de_ordem_bloqueia(self):
        for campo in ("componentes", "desenhos"):
            p = copy.deepcopy(self.plano)
            p[campo] = list(reversed(p[campo]))
            p["matriz_sha256"] = modelo.matriz_sha256(
                p["ancora_bpf_syscall"], p["componentes"], p["desenhos"])
            with self.subTest(campo=campo):
                self.bloqueado(p)

    def test_texto_sujo_e_alegacao_bloqueiam(self):
        for sujo in ("ver " + ".".join(["192", "168", "0", "1"]),
                     "arquivo em /ho" + "me/x/y", "tok" + "en: abc",
                     "rodar bpf" + "tool prog load x.o",
                     "observabilidade " + "ativa no rodin",
                     "verifier " + "presente e ok",
                     "jit " + "presente e ok"):
            p = copy.deepcopy(self.plano)
            p["componentes"][0]["evidencia_faltante"] = sujo
            p["matriz_sha256"] = modelo.matriz_sha256(
                p["ancora_bpf_syscall"], p["componentes"], p["desenhos"])
            with self.subTest(sujo=sujo):
                self.bloqueado(p)

    def test_riscos_e_gates_exatos(self):
        p = copy.deepcopy(self.plano)
        p["riscos"] = []
        self.bloqueado(p)
        p = copy.deepcopy(self.plano)
        p["gates_futuros"] = list(reversed(p["gates_futuros"]))
        self.bloqueado(p)

    def test_plano_nao_dict_e_vazio(self):
        for plano in (None, [], {}, "null", 0):
            self.bloqueado(plano)

    def test_doc_lane_existe_com_selos(self):
        caminho = os.path.join(RAIZ, "docs", "swarm",
                               "w14-73-bpf14.md")
        with open(caminho, encoding="utf-8") as fh:
            doc = fh.read()
        for selo in ("NAO-FLASHABLE", "authorizes=false",
                     "BPF_SYSCALL", "w13-73-defconfig13", "verifier",
                     "JIT", "HW=0"):
            self.assertIn(selo, doc)

    def test_sem_pyc_na_lane(self):
        achados = glob.glob(os.path.join(LANE, "**", "*.pyc"),
                            recursive=True)
        achados += glob.glob(os.path.join(LANE, "**", "__pycache__"),
                             recursive=True)
        self.assertEqual(achados, [])

    # --- CLI: exit 0 teto, 1 bloqueado, 2 uso/leitura ---
    def _cli(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "bpf14_checker.py")]
            + list(args), capture_output=True, text=True, env=env)

    def test_cli_pass_e_fail(self):
        ok = self._cli(os.path.join(LANE, "matriz.json"))
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn(modelo.TETO, ok.stdout)
        ruim = self._cli(os.path.join(
            LANE, "fixtures", "fail-verifier-presenca-true.json"))
        self.assertEqual(ruim.returncode, 1)
        self.assertIn(modelo.BLOQUEADO, ruim.stdout)

    def test_cli_uso_e_leitura(self):
        self.assertEqual(self._cli().returncode, 2)
        self.assertEqual(self._cli("/nao/existe.json").returncode, 2)


if __name__ == "__main__":
    unittest.main()
