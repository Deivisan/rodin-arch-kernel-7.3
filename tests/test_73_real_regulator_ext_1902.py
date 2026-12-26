#!/usr/bin/env python3
"""Lane1902 regulator estrangeiro residual: NAO-FLASHABLE, HW=0.

Anti-Skipped: nome casa o glob do CI (tests/test_73_real_*.py) e
nenhum teste usa skip; config/checker ausente e FAIL, nao skip.
Mutacoes rodam sobre copia temporaria dos configs reais e chamam
o checker fonte-unica --effective como subprocesso.
"""
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-power-fonte-unica.py"
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-power-failclosed.config")


class RegulatorExt1902(unittest.TestCase):
    def run_checker(self, mutate=None):
        with tempfile.TemporaryDirectory() as td:
            cfg = pathlib.Path(td) / "configs"
            shutil.copytree(CONFIGS, cfg)
            if mutate:
                mutate(cfg)
            proc = subprocess.run(
                [sys.executable, "-B", str(CHECKER), "--effective",
                 "--configs", str(cfg)],
                capture_output=True, text=True, timeout=120)
            return proc.returncode, proc.stdout + proc.stderr

    @staticmethod
    def edit(cfg, name, old, new):
        path = cfg / name
        text = path.read_text()
        assert old in text, f"{name}: ancora ausente {old!r}"
        path.write_text(text.replace(old, new, 1))

    def test_base_pass_e_mt6375_m_preservado(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        seed = (CONFIGS / "rodin-73-power-fonte-unica.config") \
            .read_text()
        self.assertIn("CONFIG_MFD_MT6375_RODIN=m", seed)

    def test_apaga_pin_so_do_failclosed_falha(self):
        def mut(cfg):
            self.edit(cfg, "rodin-73-power-failclosed.config",
                      "# CONFIG_REGULATOR_MT6359 is not set\n", "")
        rc, out = self.run_checker(mut)
        self.assertEqual(rc, 1, out)
        self.assertIn("REGULATOR_MT6359", out)

    def test_apaga_pin_dos_tres_espelhos_falha(self):
        def mut(cfg):
            for name in MIRRORS:
                self.edit(cfg, name,
                          "# CONFIG_REGULATOR_QCOM_SPMI is not set\n",
                          "")
        rc, out = self.run_checker(mut)
        self.assertEqual(rc, 1, out)
        self.assertIn("REGULATOR_QCOM_SPMI", out)

    def test_pin_estrangeiro_novo_nos_tres_falha(self):
        def mut(cfg):
            for name in MIRRORS:
                path = cfg / name
                path.write_text(path.read_text() +
                                "# CONFIG_REGULATOR_NOVO1902 "
                                "is not set\n")
        rc, out = self.run_checker(mut)
        self.assertEqual(rc, 1, out)
        self.assertIn("REGULATOR_NOVO1902", out)

    def test_flip_estrangeiro_m_falha(self):
        def mut(cfg):
            self.edit(cfg, "rodin_defconfig",
                      "# CONFIG_REGULATOR_RK808 is not set",
                      "CONFIG_REGULATOR_RK808=m")
        rc, out = self.run_checker(mut)
        self.assertEqual(rc, 1, out)

    def test_mt6375_y_no_seed_falha(self):
        def mut(cfg):
            self.edit(cfg, "rodin-73-power-fonte-unica.config",
                      "CONFIG_MFD_MT6375_RODIN=m",
                      "CONFIG_MFD_MT6375_RODIN=y")
        rc, out = self.run_checker(mut)
        self.assertEqual(rc, 1, out)

    def test_checker_orfao_alinhado(self):
        spec = importlib.util.spec_from_file_location(
            "defconfig_power",
            ROOT / "scripts/check-rodin-defconfig-power.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIn("REGULATOR_QCOM_SPMI", mod.HARD_OFF)
        errors = []
        cfg = {s: "n" for s in mod.HARD_OFF}
        cfg["MFD_MT6375_RODIN"] = "m"
        mod.check_cfg(cfg, "t", errors, require_explicit_off=True)
        self.assertEqual(errors, [])
        cfg["MFD_MT6375_RODIN"] = "y"
        errors = []
        mod.check_cfg(cfg, "t", errors, require_explicit_off=True)
        self.assertTrue(errors)
        del cfg["REGULATOR_MT6359"]
        cfg["MFD_MT6375_RODIN"] = "m"
        errors = []
        mod.check_cfg(cfg, "t", errors, require_explicit_off=True)
        self.assertTrue(any("REGULATOR_MT6359" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
