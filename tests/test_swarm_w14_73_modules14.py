"""Testes w14-73-modules14: desenho de modulos, MODULE_SIG null.
Offline, HW=0, NAO-FLASHABLE. Rodar da raiz da arvore:
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  tests.test_swarm_w14_73_modules14 -v"""
import copy
import glob
import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(RAIZ, "lab", "swarm", "w14-73-modules14")
sys.path.insert(0, LANE)

import modules14_checker as checker  # noqa: E402
import modules14_modelo as modelo  # noqa: E402


def carregar(rel):
    with open(os.path.join(LANE, rel), encoding="utf-8") as fh:
        return json.load(fh)


class TestModules14(unittest.TestCase):
    def setUp(self):
        self.plano = modelo.plano_pass()

    def bloqueado(self, plano):
        r = checker.avaliar(plano)
        self.assertEqual(r["veredito"], modelo.BLOQUEADO)
        self.assertTrue(r["bloqueadores"])
        self.assertIs(r["authorizes"], False)
        self.assertEqual(r["hw"], 0)
        return r

    def test_pass_teto_e_promocao_bloqueada(self):
        r = checker.avaliar(self.plano)
        self.assertEqual(r["veredito"], modelo.TETO)
        self.assertEqual(r["bloqueadores"], [])
        self.assertIs(r["promocao_bloqueada"], True)
        self.assertEqual(r["nulos_bloqueantes"],
                         ["MODULE_SIG", "MODULE_SIG_FORCE"])

    def test_fixture_pass_igual_modelo(self):
        self.assertEqual(carregar("fixtures/pass.json"), self.plano)
        self.assertEqual(carregar("plano.json"), self.plano)

    def test_module_sig_null_herdado_defconfig13(self):
        sig = next(i for i in self.plano["nulos"]
                   if i["simbolo"] == "MODULE_SIG")
        self.assertIsNone(sig["valor"])
        self.assertEqual((sig["motivo"], sig["dono"], sig["gate"]),
                         ("aguardando-lane-dona", "seguranca",
                          "prova-lane-dona"))
        self.assertIs(sig["bloqueia_promocao"], True)
        for item in self.plano["nulos"]:
            self.assertIsNone(item["valor"])

    def test_vermagic_nao_medido_nada_alegado(self):
        vm = self.plano["vermagic"]
        self.assertEqual(vm["estado"], "nao_medido")
        self.assertIsNone(vm["string"])
        self.assertEqual([c["nome"] for c in vm["componentes"]],
                         list(modelo.VERMAGIC_COMPONENTES))
        for c in vm["componentes"]:
            self.assertIsNone(c["valor"])
            self.assertEqual(c["estado"], "nao_alegado")

    def test_taint_nao_observado_so_hipotese(self):
        tt = self.plano["taint"]
        self.assertEqual(tt["estado"], "nao_observado")
        self.assertEqual(tt["flags_observadas"], [])
        self.assertEqual([c["flag"] for c in tt["consequencias_desenho"]],
                         ["E", "F", "O"])
        for c in tt["consequencias_desenho"]:
            self.assertEqual(c["estado"], "hipotese-nao-observada")

    def test_nenhum_modulo_carregado_ou_alegado(self):
        self.assertEqual(self.plano["carregamento"], modelo.CARREGAMENTO)
        self.assertEqual(self.plano["carregamento"]["modulos_carregados"],
                         [])
        self.assertEqual(self.plano["carregamento"]["modulos_alegados"], [])

    def test_ccci_ccif_so_referencia_66(self):
        (ref,) = self.plano["referencias"]
        self.assertEqual(ref["nome"], "ccci_ccif")
        self.assertEqual(ref["kernel_referencia"], "6.6")
        self.assertEqual(ref["estado_referencia"], "ausente")
        self.assertEqual(ref["papel"], "somente-referencia")
        self.assertIsNone(ref["estado_7_3"])
        self.assertIs(ref["transfere_prova"], False)
        self.assertIs(ref["carregamento_alegado"], False)
        self.assertEqual(json.dumps(self.plano).count("ccci_ccif"), 1)

    def test_todas_fixtures_fail_bloqueiam(self):
        fails = sorted(glob.glob(os.path.join(LANE, "fixtures",
                                              "fail-*.json")))
        self.assertGreaterEqual(len(fails), 12)
        for caminho in fails:
            with self.subTest(fixture=os.path.basename(caminho)):
                self.bloqueado(carregar(os.path.join(
                    "fixtures", os.path.basename(caminho))))

    def test_module_sig_resolvido_sem_gate_bloqueia(self):
        for valor in ("y", "n", "null", "", 0, False):
            plano = copy.deepcopy(self.plano)
            next(i for i in plano["nulos"]
                 if i["simbolo"] == "MODULE_SIG")["valor"] = valor
            with self.subTest(valor=valor):
                self.bloqueado(plano)

    def test_vermagic_ou_taint_alegados_bloqueiam(self):
        plano = copy.deepcopy(self.plano)
        plano["vermagic"]["string"] = "7.3 SMP aarch64"
        self.bloqueado(plano)
        plano = copy.deepcopy(self.plano)
        plano["taint"]["flags_observadas"] = ["E"]
        self.bloqueado(plano)
        plano = copy.deepcopy(self.plano)
        plano["taint"]["estado"] = "limpo"
        self.bloqueado(plano)

    def test_ccci_contrabandeado_fora_da_referencia_bloqueia(self):
        plano = copy.deepcopy(self.plano)
        plano["vermagic"]["evidencia_faltante"] = "ccci_ccif presente"
        self.bloqueado(plano)

    def test_flags_tipo_estrito(self):
        for campo, valor in (("hw", False), ("executar", "false"),
                             ("authorizes", 0), ("flashable", 1),
                             ("nao_flashable", 1)):
            plano = copy.deepcopy(self.plano)
            plano[campo] = valor
            with self.subTest(campo=campo):
                self.bloqueado(plano)

    def test_plano_nao_dict_bloqueia(self):
        self.bloqueado([])
        self.bloqueado(None)

    def test_cli_exit_codes(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        ok = subprocess.run(
            [sys.executable, os.path.join(LANE, "modules14_checker.py"),
             os.path.join(LANE, "fixtures", "pass.json")],
            capture_output=True, text=True, env=env)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn(modelo.TETO, ok.stdout)
        ruim = subprocess.run(
            [sys.executable, os.path.join(LANE, "modules14_checker.py"),
             os.path.join(LANE, "fixtures", "fail-module-sig-y.json")],
            capture_output=True, text=True, env=env)
        self.assertEqual(ruim.returncode, 1, ruim.stderr)
        uso = subprocess.run(
            [sys.executable, os.path.join(LANE, "modules14_checker.py")],
            capture_output=True, text=True, env=env)
        self.assertEqual(uso.returncode, 2)


if __name__ == "__main__":
    unittest.main()
