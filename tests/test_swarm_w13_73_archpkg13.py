"""Testes w13-73-archpkg13: reconciliacao desenho x IgnorePkg pendente.

Offline/declarado, NAO-FLASHABLE, HW=0, authorizes=false.
"""
import copy
import glob
import importlib.util
import json
import os
import re
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(RAIZ, "lab", "swarm", "w13-73-archpkg13")
sys.path.insert(0, LANE)


def _carregar(nome):
    caminho = os.path.join(LANE, nome + ".py")
    spec = importlib.util.spec_from_file_location(nome, caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


modelo = _carregar("archpkg13_modelo")
checker = _carregar("archpkg13_checker")
gerador = _carregar("archpkg13_gerador")


def mut(fn):
    spec = modelo.spec_valida()
    fn(spec)
    return spec


class TestArchpkg13(unittest.TestCase):
    def assert_rc(self, spec, rc):
        obtido, erros = checker.validar(copy.deepcopy(spec))
        self.assertEqual(obtido, rc, erros)

    def test_01_valida_passa(self):
        self.assert_rc(modelo.spec_valida(), 0)

    def test_02_fixtures_contagem_e_rc(self):
        arquivos = sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json")))
        self.assertGreaterEqual(len(arquivos), 13)
        negativas = 0
        for caminho in arquivos:
            with open(caminho, encoding="utf-8") as fh:
                spec = json.load(fh)
            rc, _ = checker.validar(spec)
            if os.path.basename(caminho).startswith("01-"):
                self.assertEqual(rc, 0, caminho)
            else:
                negativas += 1
                self.assertNotEqual(rc, 0, caminho)
        self.assertGreaterEqual(negativas, 12)

    def test_03_gerador_delta_zero(self):
        self.assertEqual(gerador.checar(), 0)

    def test_04_authorizes_true_reprova(self):
        self.assert_rc(mut(lambda s: s["intencao"].update(
            authorizes_pacman=True)), 1)

    def test_05_token_comando_rc2(self):
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            motivo="makepkg -si")), 2)

    def test_06_ignorepkg_aplicado_alegado_reprova(self):
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            aplicado_no_aparelho=True)), 1)
        self.assert_rc(mut(lambda s: s["gate_real"].update(
            ignorepkg_aplicado=True)), 1)

    def test_07_desenho_em_ignorepkg_reprova(self):
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            entradas=["linux-rodin-headers",
                      "linux-rodin73-desenho"])), 1)

    def test_08_orfao_headers_reprova(self):
        self.assert_rc(mut(lambda s: s["desenho"].update(
            split=["linux-rodin73-desenho"])), 1)
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            entradas=["linux-rodin"])), 1)

    def test_09_pares_trocados_reprova(self):
        def troca(s):
            s["reconciliacao"]["pares_sucessao"][0]["sucessor_desenho"] = \
                "linux-rodin73-desenho-headers"
        self.assert_rc(mut(troca), 1)

    def test_10_declarado_diverge_do_calculado_reprova(self):
        self.assert_rc(mut(lambda s: s["reconciliacao"].update(
            colisoes_nome=["linux-rodin"])), 1)
        self.assert_rc(mut(lambda s: s["reconciliacao"].update(
            desenho_em_ignorepkg=["linux-rodin73-desenho"])), 1)

    def test_11_glob_reprova(self):
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            entradas=["linux-rodin*", "linux-rodin-headers"])), 1)
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            escopo="glob")), 1)

    def test_12_sufixo_desenho_no_congelado_reprova(self):
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            entradas=["linux-rodin-desenho", "linux-rodin-headers"])), 1)
        self.assert_rc(mut(lambda s: s["desenho"].update(
            pkgbase="linux-rodin73")), 1)

    def test_13_pkgver_e_versao_tbd_reprova(self):
        self.assert_rc(mut(lambda s: s["desenho"].update(
            pkgver="7.3.0")), 1)
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            versao_congelada="TBD_NAO_PUBLICAVEL-0")), 1)

    def test_14_arch_e_license_reprova(self):
        self.assert_rc(mut(lambda s: s["desenho"].update(arch="any")), 1)
        self.assert_rc(mut(lambda s: s["desenho"].update(license="MIT")), 1)

    def test_15_skip_e_url_reprova(self):
        self.assert_rc(mut(lambda s: s["desenho"].update(
            sha256sums="SKIP")), 1)
        self.assert_rc(mut(lambda s: s["desenho"].update(
            source="https://example.invalid/x.tar")), 1)

    def test_16_hw_bool_int_e_nao_zero_reprova(self):
        self.assert_rc(mut(lambda s: s["intencao"].update(
            hw_percent=False)), 1)
        self.assert_rc(mut(lambda s: s["intencao"].update(
            hw_percent=50)), 1)
        self.assert_rc(mut(lambda s: s["desenho"].update(pkgrel=True)), 1)

    def test_17_vazio_extra_faltante_reprova(self):
        self.assert_rc({}, 1)
        self.assert_rc(None, 1)
        self.assert_rc(mut(lambda s: s.update(extra=1)), 1)
        self.assert_rc(mut(lambda s: s["desenho"].pop("split")), 1)

    def test_18_condicao_e_gate_reprova(self):
        self.assert_rc(mut(lambda s: s["ignorepkg_pendente"].update(
            condicao_atendida=True)), 1)
        self.assert_rc(mut(lambda s: s["gate_real"].update(
            deivison_explicit_ok=True)), 1)

    def test_19_travas_e_alegacoes_reprova(self):
        self.assert_rc(mut(lambda s: s["desenho"].update(
            package_trava_return1=False)), 1)
        self.assert_rc(mut(lambda s: s["desenho"].update(
            pkgbuild_real_presente=True)), 1)
        self.assert_rc(mut(lambda s: s["intencao"].update(
            nao_flashable=False)), 1)

    def test_20_doc_marcadores(self):
        caminho = os.path.join(RAIZ, "docs", "swarm",
                               "w13-73-archpkg13.md")
        with open(caminho, encoding="utf-8") as fh:
            doc = fh.read()
        for marcador in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                         "pendente", "reconciliacao"):
            self.assertIn(marcador, doc)

    def test_21_scan_lane_sem_vazamento(self):
        padrao_ip = re.compile(r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
        for caminho in glob.glob(os.path.join(LANE, "**", "*"),
                                 recursive=True):
            if "__pycache__" in caminho:
                continue
            self.assertFalse(caminho.endswith(".pyc"), caminho)
            if os.path.isfile(caminho):
                with open(caminho, encoding="utf-8") as fh:
                    texto = fh.read()
                self.assertIsNone(padrao_ip.search(texto), caminho)
                self.assertNotIn("/ho" + "me/", texto, caminho)


if __name__ == "__main__":
    unittest.main(verbosity=2)
