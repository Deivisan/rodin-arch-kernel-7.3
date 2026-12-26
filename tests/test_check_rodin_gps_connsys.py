#!/usr/bin/env python3
"""Negativos do checker GPS-connsys (lane 25) em memoria.

NAO-FLASHABLE, HW=0. Positivo le a arvore real; negativos mutam
os textos em memoria via check_texts() -- sem tempfile/copytree.
Roda: python3 -B -m unittest tests.test_check_rodin_gps_connsys
"""
import importlib.util
import os
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve()
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c",
    "arch/arm64/configs/rodin-73-connsys.config",
    "arch/arm64/configs/rodin_defconfig",
]


def _root():
    cands = [os.environ.get("RODIN73_ROOT"), str(HERE.parents[1]),
             str(HERE.parents[4] / "73-consolidado-local" / "repo")]
    for c in cands:
        if c and (pathlib.Path(c) / FILES[0]).is_file():
            return pathlib.Path(c)
    raise AssertionError(f"arvore rodin nao achada: {cands}")


def _checker():
    cands = [_root() / "scripts/check-rodin-gps-connsys.py",
             HERE.parents[3] / "25-placar3/path-final/scripts"
             "/check-rodin-gps-connsys.py"]
    for c in cands:
        if c.is_file():
            spec = importlib.util.spec_from_file_location("gpschk", c)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise AssertionError(f"checker gps nao achado: {cands}")


ROOT = _root()
CHK = _checker()
GOOD = {rel: (ROOT / rel).read_text() for rel in FILES}
DTSI, RODIN, DRIVER, FRAG, DEFCONFIG = FILES


def mut(rel, old, new):
    assert old in GOOD[rel], (rel, old)
    txt = dict(GOOD)
    txt[rel] = GOOD[rel].replace(old, new, 1)
    return CHK.check_texts(txt)


class TestGpsConnsys(unittest.TestCase):
    def test_positivo_arvore_real(self):
        self.assertEqual(CHK.check_texts(GOOD), [])

    def test_ro_gps_drift_dtsi(self):
        self.assertTrue(mut(DTSI, "ro-gps-emi-size = <0x0a0000>",
                            "ro-gps-emi-size = <0x090000>"))

    def test_ro_gps_drift_c(self):
        self.assertTrue(mut(DRIVER, ".ro_gps_size = 0x0a0000",
                            ".ro_gps_size = 0x090000"))

    def test_soma_ro_quebrada(self):
        self.assertTrue(mut(DTSI, "ro-bt-emi-size = <0x2e0000>",
                            "ro-bt-emi-size = <0x2f0000>"))

    def test_no_gps_inventado(self):
        txt = dict(GOOD)
        txt[DTSI] = GOOD[DTSI] + '\ngps@0 { compatible = "mediatek,gps"; };\n'
        self.assertTrue(CHK.check_texts(txt))

    def test_consys_flip_rodin(self):
        self.assertTrue(mut(RODIN, "&consys {\n\tstatus = \"disabled\";",
                            "&consys {\n\tstatus = \"okay\";"))

    def test_combo_habilitado(self):
        self.assertTrue(mut(FRAG, "# CONFIG_MTK_COMBO is not set",
                            "CONFIG_MTK_COMBO=m"))

    def test_probe_sem_recusa(self):
        self.assertTrue(mut(DRIVER, "return -EOPNOTSUPP;",
                            "return 0;"))

    def test_firmware_call(self):
        txt = dict(GOOD)
        txt[DRIVER] = GOOD[DRIVER] + "\nrequest_firmware();\n"
        self.assertTrue(CHK.check_texts(txt))

    def test_gnss_habilitado_defconfig(self):
        self.assertTrue(mut(DEFCONFIG, "# CONFIG_GNSS is not set",
                            "CONFIG_GNSS=y"))

    def test_gnss_mtk_serial_modulo_defconfig(self):
        self.assertTrue(mut(DEFCONFIG,
                            "# CONFIG_GNSS_MTK_SERIAL is not set",
                            "CONFIG_GNSS_MTK_SERIAL=m"))

    def test_gnss_sem_pin_fragmento(self):
        self.assertTrue(mut(FRAG, "# CONFIG_GNSS is not set\n", ""))

    def test_arquivo_ausente(self):
        txt = dict(GOOD)
        del txt[DTSI]
        self.assertTrue(CHK.check_texts(txt))


if __name__ == "__main__":
    unittest.main()
