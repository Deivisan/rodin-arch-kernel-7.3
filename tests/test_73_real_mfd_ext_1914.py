"""Lane1914: MFD estrangeiro residual, pin sem espelho (7.3).

NAO-FLASHABLE, HW=0. Anti-Skipped: nome casa o glob do CI
(tests/test_73_real_*.py), sem skip -- arquivo ausente e FAIL, nao
skip. Base 7f75f7fa: defconfig/seed-off com 20 pins MFD_* =n,
failclosed com 19 (faltava MFD_MT6685) e nenhum checker reprovava:
OFF canonico sem MFD_*, OFF_PREFIXES so =y/=m, fragmento so
comparado no simbolo presente, checker defconfig-power orfao fora
do CI e reprovando o MFD_MT6375_RODIN=m canonico pela familia.
MT6375=m preservado (charger-battery + seed fonte-unica).
noite-2242 lane04: MFD_MT6363_RODIN off entra no conjunto exato
(esqueleto SPMI fail-closed, nunca =y/=m sem HW).
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
FONTE = ROOT / "scripts/check-rodin-power-fonte-unica.py"
ORFAO = ROOT / "scripts/check-rodin-defconfig-power.py"
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-power-failclosed.config")
MFD_OFF = frozenset("""
MFD_ACT8945A MFD_ADP5585 MFD_AXP20X_I2C MFD_BD9571MWV MFD_DA9062
MFD_HI6421_PMIC MFD_MAX77620 MFD_MAX77759 MFD_MT6360 MFD_MT6397
MFD_MT6685 MFD_QCOM_PM8008 MFD_RK8XX_I2C MFD_RK8XX_SPI
MFD_ROHM_BD718XX MFD_SEC_I2C MFD_TI_LP873X MFD_TPS65219
MFD_TPS6594_I2C MFD_WCD934X MFD_MT6363 MFD_MT6363_RODIN
""".split())


def parse(path):
    cfg = {}
    for line in path.read_text().splitlines():
        m = re.match(r"(?:# )?CONFIG_([A-Z0-9_]+)(?:=(\S+)| is not set)",
                     line.strip())
        if m:
            cfg[m.group(1)] = m.group(2) or "n"
    return cfg


def mfd(cfg):
    return {k: v for k, v in cfg.items() if k.startswith("MFD_")}


class MfdExt1914(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.cfg = pathlib.Path(self.td.name) / "configs"
        shutil.copytree(CONFIGS, self.cfg)

    def tearDown(self):
        self.td.cleanup()

    def run_fonte(self):
        r = subprocess.run(
            [sys.executable, str(FONTE), "--configs", str(self.cfg),
             "--effective"], capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr

    def edit(self, name, old, new):
        p = self.cfg / name
        t = p.read_text()
        self.assertIn(old, t, f"{name}: {old}")
        p.write_text(t.replace(old, new, 1))

    def test_tres_espelhos_conjunto_exato(self):
        for name in MIRRORS:
            got = mfd(parse(CONFIGS / name))
            self.assertEqual(set(got), MFD_OFF | {"MFD_MT6375_RODIN"}, name)
            self.assertTrue(all(v == "n" for k, v in got.items() if k != "MFD_MT6375_RODIN"), name)

    def test_mt6375_m_preservado(self):
        for name in ("rodin-73-charger-battery.config",
                     "rodin-73-power-fonte-unica.config"):
            self.assertEqual(
                parse(CONFIGS / name).get("MFD_MT6375_RODIN"), "m", name)
        for name in MIRRORS:
            self.assertEqual(parse(CONFIGS / name).get("MFD_MT6375_RODIN"), "m", name)

    def test_fonte_unica_real_passa(self):
        rc, out = self.run_fonte()
        self.assertEqual(rc, 0, out)

    def test_pin_sem_espelho_falha(self):
        # A mutacao que a base 7f75f7fa ja continha e ninguem via.
        self.edit("rodin-73-power-failclosed.config",
                  "# CONFIG_MFD_MT6685 is not set\n", "")
        rc, out = self.run_fonte()
        self.assertEqual(rc, 1, out)
        self.assertIn("MFD_MT6685", out)

    def test_pin_novo_nos_tres_espelhos_falha(self):
        for name in MIRRORS:
            p = self.cfg / name
            p.write_text(p.read_text() +
                         "# CONFIG_MFD_NOVO_ESTRANGEIRO is not set\n")
        rc, out = self.run_fonte()
        self.assertEqual(rc, 1, out)
        self.assertIn("MFD_NOVO_ESTRANGEIRO", out)

    def test_apagar_pin_dos_tres_falha(self):
        for name in MIRRORS:
            self.edit(name, "# CONFIG_MFD_MT6685 is not set\n", "")
        rc, out = self.run_fonte()
        self.assertEqual(rc, 1, out)
        self.assertIn("MFD_MT6685", out)

    def test_flip_estrangeiro_m_falha(self):
        self.edit("rodin_defconfig", "# CONFIG_MFD_RK8XX_I2C is not set",
                  "CONFIG_MFD_RK8XX_I2C=m")
        rc, out = self.run_fonte()
        self.assertEqual(rc, 1, out)

    def test_orfao_aceita_mt6375_m_e_reprova_y(self):
        frags = pathlib.Path(self.td.name) / "frags"
        frags.mkdir()
        shutil.copy(CONFIGS / "rodin-73-charger-battery.config", frags)
        def run_orfao():
            r = subprocess.run(
                [sys.executable, str(ORFAO),
                 str(self.cfg / "rodin_defconfig"),
                 "--fragments", str(frags)],
                capture_output=True, text=True, timeout=30)
            return r.returncode, r.stdout + r.stderr
        rc, out = run_orfao()
        self.assertNotIn("MFD_MT6375_RODIN", out)
        p = frags / "rodin-73-charger-battery.config"
        p.write_text(p.read_text().replace(
            "CONFIG_MFD_MT6375_RODIN=m", "CONFIG_MFD_MT6375_RODIN=y"))
        rc, out = run_orfao()
        self.assertEqual(rc, 1, out)
        self.assertIn("MFD_MT6375_RODIN", out)


if __name__ == "__main__":
    unittest.main()
