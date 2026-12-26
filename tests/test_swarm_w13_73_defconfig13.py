"""Testes w13-73-defconfig13: fragmento Arch + ledger de simbolos null.
Offline, HW=0, NAO-FLASHABLE. Rodar da raiz da arvore:
python3 -m unittest tests.test_swarm_w13_73_defconfig13 -v
(ou direto neste arquivo)."""
import copy
import glob
import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(RAIZ, "lab", "swarm", "w13-73-defconfig13")
sys.path.insert(0, LANE)

import defconfig13_checker as checker  # noqa: E402
import defconfig13_modelo as modelo  # noqa: E402


def carregar(rel):
    with open(os.path.join(LANE, rel), encoding="utf-8") as fh:
        return json.load(fh)


class TestDefconfig13(unittest.TestCase):
    def setUp(self):
        self.plano = modelo.plano_pass()

    def bloqueado(self, plano):
        r = checker.avaliar(plano)
        self.assertEqual(r["veredito"], modelo.BLOQUEADO)
        self.assertTrue(r["bloqueadores"])
        self.assertIs(r["authorizes"], False)
        self.assertEqual(r["hw"], 0)
        return r

    # --- caminho feliz / semantica null ---
    def test_pass_teto_e_promocao_bloqueada(self):
        r = checker.avaliar(self.plano)
        self.assertEqual(r["veredito"], modelo.TETO)
        self.assertEqual(r["bloqueadores"], [])
        self.assertIs(r["promocao_bloqueada"], True)
        self.assertEqual(r["nulos_bloqueantes"],
                         ["ACPI", "EFI_STUB", "KEXEC", "LOCK_DOWN_KERNEL",
                          "MODULE_SIG"])

    def test_fixture_pass_igual_modelo(self):
        self.assertEqual(carregar("fixtures/pass.json"), self.plano)
        self.assertEqual(carregar("plano.json"), self.plano)

    def test_fragmento_so_resolvidos_sem_null(self):
        with open(os.path.join(LANE, "fragmento-arch.fragment"),
                  encoding="utf-8") as fh:
            texto = fh.read()
        self.assertEqual(texto, modelo.render_fragmento(
            self.plano["resolvidos"]))
        for nulo in modelo.NULOS:
            self.assertNotIn("CONFIG_" + nulo, texto)
        self.assertIn("NAO-FLASHABLE", texto)
        r = checker.avaliar_fragmento(texto, self.plano)
        self.assertEqual(r["veredito"], modelo.TETO)

    def test_resolvidos_e_nulos_disjuntos_e_completos(self):
        self.assertFalse(set(modelo.RESOLVIDOS) & set(modelo.NULOS))
        self.assertEqual(len(modelo.RESOLVIDOS), 12)
        self.assertEqual(len(modelo.NULOS), 10)
        for item in self.plano["nulos"]:
            self.assertIsNone(item["valor"])

    def test_render_recusa_null(self):
        with self.assertRaises(ValueError):
            modelo.render_fragmento(
                [{"simbolo": "KEXEC", "valor": None}])

    # --- fixtures negativas (>=12 exigidos; sao 28) ---
    def test_todas_fixtures_fail_bloqueiam(self):
        fails = sorted(glob.glob(os.path.join(LANE, "fixtures",
                                              "fail-*.json")))
        self.assertGreaterEqual(len(fails), 12)
        for caminho in fails:
            with self.subTest(fixture=os.path.basename(caminho)):
                with open(caminho, encoding="utf-8") as fh:
                    self.bloqueado(json.load(fh))

    # --- negativos diretos, um defeito cada ---
    def test_null_nao_e_nem_string_nem_false(self):
        for valor in ("null", "n", "", 0, False, "not set"):
            p = copy.deepcopy(self.plano)
            p["nulos"][0]["valor"] = valor
            with self.subTest(valor=valor):
                self.bloqueado(p)

    def test_null_sem_dono_ou_gate_bloqueia(self):
        for campo in ("dono", "gate", "motivo"):
            p = copy.deepcopy(self.plano)
            p["nulos"][0][campo] = ""
            with self.subTest(campo=campo):
                self.bloqueado(p)

    def test_apagar_null_do_ledger_bloqueia(self):
        # Ausencia nao resolve null: some do ledger = bloqueado.
        p = copy.deepcopy(self.plano)
        p["nulos"] = [n for n in p["nulos"] if n["simbolo"] != "KEXEC"]
        self.bloqueado(p)

    def test_promover_null_sem_revisao_bloqueia(self):
        p = copy.deepcopy(self.plano)
        p["nulos"] = [n for n in p["nulos"] if n["simbolo"] != "KEXEC"]
        p["resolvidos"].append({
            "simbolo": "KEXEC", "valor": "y", "categoria": "arch",
            "justificativa": "atalho", "evidencia_faltante": "nenhuma"})
        p["resolvidos"].sort(key=lambda i: i["simbolo"])
        p["fragmento_sha256"] = modelo.fragmento_sha256(p["resolvidos"])
        self.bloqueado(p)

    def test_flags_tipo_estrito(self):
        for campo, valor in (("authorizes", 0), ("executar", "false"),
                             ("flashable", None), ("nao_flashable", 1),
                             ("hw", True), ("hw", -1), ("hw", "0")):
            p = copy.deepcopy(self.plano)
            p[campo] = valor
            with self.subTest(campo=campo, valor=valor):
                self.bloqueado(p)

    def test_identidade_e_proibidos(self):
        for campo, valor in (("lane", "w8-73-defconfig8"),
                             ("device", "outro"), ("soc", "MT6897")):
            p = copy.deepcopy(self.plano)
            p[campo] = valor
            with self.subTest(campo=campo):
                self.bloqueado(p)
        p = copy.deepcopy(self.plano)
        p["proibidos"] = p["proibidos"] + ["flash"]
        self.bloqueado(p)

    def test_fora_de_ordem_bloqueia(self):
        p = copy.deepcopy(self.plano)
        p["nulos"] = list(reversed(p["nulos"]))
        self.bloqueado(p)
        p = copy.deepcopy(self.plano)
        p["resolvidos"] = list(reversed(p["resolvidos"]))
        self.bloqueado(p)

    def test_texto_sujo_bloqueia(self):
        for sujo in ("ver " + ".".join(["192","168","0","1"]), "arquivo em /ho" + "me/x/y",
                     "token: abc", "dd if=/dev/zero"):
            p = copy.deepcopy(self.plano)
            p["nulos"][0]["evidencia_faltante"] = sujo
            with self.subTest(sujo=sujo):
                self.bloqueado(p)

    def test_fragmento_com_null_literal_bloqueia(self):
        texto = modelo.render_fragmento(self.plano["resolvidos"])
        for extra in ("CONFIG_KEXEC=null\n", "CONFIG_KEXEC=\n",
                      "# CONFIG_KEXEC is not set\n", "CONFIG_KEXEC=y\n"):
            with self.subTest(extra=extra):
                r = checker.avaliar_fragmento(texto + extra, self.plano)
                self.assertEqual(r["veredito"], modelo.BLOQUEADO)

    def test_fragmento_crlf_sem_newline_header(self):
        texto = modelo.render_fragmento(self.plano["resolvidos"])
        for defeito in (texto.replace("\n", "\r\n"), texto.rstrip("\n"),
                        texto.replace("NAO-FLASHABLE", "FLASHABLE")):
            r = checker.avaliar_fragmento(defeito, self.plano)
            self.assertEqual(r["veredito"], modelo.BLOQUEADO)

    def test_plano_nao_dict_e_vazio(self):
        for plano in (None, [], {}, "null", 0):
            self.bloqueado(plano)

    # --- CLI: exit 0 teto, 1 bloqueado, 2 uso/leitura ---
    def _cli(self, *args):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "defconfig13_checker.py")]
            + list(args), capture_output=True, text=True)

    def test_cli_pass_e_fail(self):
        ok = self._cli(os.path.join(LANE, "plano.json"),
                       os.path.join(LANE, "fragmento-arch.fragment"))
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn(modelo.TETO, ok.stdout)
        ruim = self._cli(os.path.join(LANE, "fixtures",
                                      "fail-nulo-valor-n.json"))
        self.assertEqual(ruim.returncode, 1)
        self.assertIn(modelo.BLOQUEADO, ruim.stdout)

    def test_cli_uso_e_leitura(self):
        self.assertEqual(self._cli().returncode, 2)
        self.assertEqual(self._cli("/nao/existe.json").returncode, 2)


if __name__ == "__main__":
    unittest.main()
