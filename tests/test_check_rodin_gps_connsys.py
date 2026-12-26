"""Lane 25 gps-connsys checker: pristine rc0 + mutacoes fail-closed.

Adaptado na integracao p/ layout do repo (checker em scripts/, raiz
do repo como argumento). Placar nao sobe: 54/190 offline, HW=0,
NAO-FLASHABLE; so decompoe gps-connsys/checker (38/54, 16 opacas).
"""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GPS = ROOT / "scripts/check-rodin-gps-connsys.py"
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c",
    "arch/arm64/configs/rodin-73-connsys.config",
]


class TestGpsConnsysChecker(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("gps_chk", GPS)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.txt = {rel: (ROOT / rel).read_text() for rel in FILES}

    def mutate(self, rel, old, new):
        self.assertIn(old, self.txt[rel])
        self.txt[rel] = self.txt[rel].replace(old, new, 1)
        return self.mod.check_texts(self.txt)

    def test_pristine_rc0(self):
        self.assertEqual(self.mod.check_texts(self.txt), [])
        r = subprocess.run([sys.executable, "-B", str(GPS), str(ROOT)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_ro_gps_drift_rejeita(self):
        self.assertTrue(self.mutate(
            FILES[0], "ro-gps-emi-size = <0x0a0000>;",
            "ro-gps-emi-size = <0x0b0000>;"))

    def test_no_gps_inventado_rejeita(self):
        self.assertTrue(self.mutate(
            FILES[0], "bt: bt@18800000 {",
            'gps: gps@18810000 { compatible = "mediatek,gps"; };\n'
            "bt: bt@18800000 {"))

    def test_combo_habilitado_rejeita(self):
        self.assertTrue(self.mutate(
            FILES[3], "# CONFIG_MTK_COMBO is not set", "CONFIG_MTK_COMBO=y"))


if __name__ == "__main__":
    unittest.main()
