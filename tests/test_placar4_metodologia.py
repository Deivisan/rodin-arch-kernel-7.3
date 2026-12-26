#!/usr/bin/env python3
"""Lane27: ledger4 valido + mutacoes BLOCKED + modem negativos."""
import copy
import importlib.util
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HERE = ROOT / "lab/metodologia-73/27-placar4"
sys.path.insert(0, str(HERE))
import check_placar4 as chk  # noqa: E402

LED = json.loads((HERE / "ledger4.json").read_text())
REPO = ROOT
MODEM = ROOT / "scripts/check-rodin-modem-ccci-disabled.py"
_spec = importlib.util.spec_from_file_location("modemchk", MODEM)
MCHK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MCHK)
MFILES = [MCHK.DTSI, MCHK.RODIN, MCHK.DEFCONFIG]
MGOOD = {rel: (REPO / rel).read_text() for rel in MFILES} \
    if REPO.is_dir() else {}


def mut(fn):
    led = copy.deepcopy(LED)
    fn(led)
    return chk.check(led)


class TestPlacar4(unittest.TestCase):
    def test_valido(self):
        self.assertEqual(chk.check(LED), [])

    def test_repo_provas_rc0(self):
        if REPO.is_dir():
            self.assertEqual(chk.check(LED, str(REPO)), [])

    def test_score_sobe_bloqueia(self):
        self.assertTrue(mut(
            lambda l: l["score"].update(offline_numerator=55)))

    def test_hw_bloqueia(self):
        self.assertTrue(mut(lambda l: l["score"].update(hw_numerator=1)))

    def test_decomposed_inflado_bloqueia(self):
        self.assertTrue(mut(
            lambda l: l.update(decomposed=44, unattributed=10)))

    def test_delta_removido_bloqueia(self):
        self.assertTrue(mut(lambda l: l.update(
            delta_cells=l["delta_cells"][:-1])))

    def test_delta_extra_bloqueia(self):
        def f(l):
            extra = copy.deepcopy(l["delta_cells"][0])
            extra["cell_id"] = "boot-dt/doc"
            l["delta_cells"].append(extra)
        self.assertTrue(mut(f))

    def test_rc_nao_zero_bloqueia(self):
        self.assertTrue(mut(
            lambda l: l["delta_cells"][0]["evidence"].update(rc=1)))

    def test_ref_creditada_reusada_bloqueia(self):
        # wifi-bt/checker ja creditada no ledger2: double-count
        self.assertTrue(mut(lambda l: l["delta_cells"][2]["evidence"]
                            .update(ref="scripts/"
                                    "check-rodin-connsys-disabled.py")))

    def test_ref_swarm_bloqueia(self):
        self.assertTrue(mut(lambda l: l["delta_cells"][2]["evidence"]
                            .update(ref="lab/swarm/x/check.py")))

    def test_sha_adulterado_bloqueia(self):
        self.assertTrue(mut(lambda l: l["delta_cells"][1]["evidence"]
                            .update(sha256="0" * 64)))

    def test_base_sha_bloqueia(self):
        self.assertTrue(mut(
            lambda l: l["base_ledger"].update(sha256="0" * 64)))

    def test_checker_test_aberto_bloqueia(self):
        self.assertTrue(mut(
            lambda l: l.update(checker_test_cells_open=["clocks/test"])))

    def test_flashable_bloqueia(self):
        self.assertTrue(mut(lambda l: l.update(flashable=True)))


@unittest.skipUnless(MGOOD, "repo consolidado ausente")
class TestModemNegativos(unittest.TestCase):
    def mmut(self, rel, old, new):
        self.assertIn(old, MGOOD[rel])
        txt = dict(MGOOD)
        txt[rel] = MGOOD[rel].replace(old, new, 1)
        return MCHK.check_texts(txt)

    def test_positivo(self):
        self.assertEqual(MCHK.check_texts(MGOOD), [])

    def test_flip_ccif_dtsi(self):
        txt = dict(MGOOD)
        txt[MCHK.DTSI] = MGOOD[MCHK.DTSI].replace(
            'mediatek,sram-size = <512>;\n\tstatus = "disabled";',
            'mediatek,sram-size = <512>;\n\tstatus = "okay";', 1)
        self.assertTrue(MCHK.check_texts(txt))

    def test_flip_override_rodin(self):
        self.assertTrue(self.mmut(
            MCHK.RODIN, '&dpmaif {\n\tstatus = "disabled";',
            '&dpmaif {\n\tstatus = "okay";'))

    def test_clocks_pendurado(self):
        self.assertTrue(self.mmut(
            MCHK.DTSI, 'mediatek,sram-size = <512>;',
            'mediatek,sram-size = <512>;\n\tclocks = <&infracfg 1>;'))

    def test_dpmaif_size_inventado(self):
        self.assertTrue(self.mmut(
            MCHK.DTSI, "reg = <0 0x10014000 0 0>;",
            "reg = <0 0x10014000 0 0x10000>;"))

    def test_slbc_descrito(self):
        txt = dict(MGOOD)
        txt[MCHK.DTSI] = MGOOD[MCHK.DTSI] + \
            '\nslbc@117800 { status = "disabled"; };\n'
        self.assertTrue(MCHK.check_texts(txt))

    def test_config_ccci_on(self):
        txt = dict(MGOOD)
        txt[MCHK.DEFCONFIG] = MGOOD[MCHK.DEFCONFIG] + \
            "\nCONFIG_MTK_CCCI_DEVICES=m\n"
        self.assertTrue(MCHK.check_texts(txt))

    def test_arquivo_ausente(self):
        txt = dict(MGOOD)
        del txt[MCHK.DTSI]
        self.assertTrue(MCHK.check_texts(txt))


if __name__ == "__main__":
    unittest.main()
