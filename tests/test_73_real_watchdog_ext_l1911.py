#!/usr/bin/env python3
# Lane1911: watchdog estrangeiro residual, NAO-FLASHABLE, HW=0.
# Furo provado na base 7f75f7fa: CONFIG_WATCHDOG_CORE/SYSFS=y +
# OPEN_TIMEOUT=30 (prefixo WATCHDOG_*, orfao sob WATCHDOG=n) passava
# em defconfig-power e watchdog-rtc; apagar os 6 pins estrangeiros
# passava nos tres espelhos; apagar NOWAYOUT/HANDLE passava em
# defconfig-power. Nome test_73_real_* = entra no glob do CI
# mini-build (checker/teste orfao nao roda); sem skip: arquivo
# ausente e FAIL, nunca Skipped.
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXT = ("ARM_SBSA_WATCHDOG", "ARM_SMC_WATCHDOG", "ARM_SP805_WATCHDOG",
       "DW_WATCHDOG", "XILINX_WATCHDOG", "XILINX_WINDOW_WATCHDOG")
NOWAYOUT = ("WATCHDOG_NOWAYOUT", "WATCHDOG_HANDLE_BOOT_ENABLED")
TARGETS = ("rodin_defconfig", "rodin-73-power-failclosed.config",
           "seed-off.config")


def build(tmp):
    root = pathlib.Path(tmp) / "root"
    (root / "arch/arm64/configs").mkdir(parents=True)
    (root / "arch/arm64/boot/dts/mediatek").mkdir(parents=True)
    for p in (ROOT / "arch/arm64/configs").iterdir():
        if p.is_file():
            shutil.copy(p, root / "arch/arm64/configs" / p.name)
    for rel in ("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"):
        shutil.copy(ROOT / rel, root / rel)
    return root


def mutate(root, case):
    cfg = root / "arch/arm64/configs"
    for name in TARGETS:
        p = cfg / name
        text = p.read_text()
        if case == "prefixo":
            text += ("CONFIG_WATCHDOG_CORE=y\n"
                     "CONFIG_WATCHDOG_SYSFS=y\n"
                     "CONFIG_WATCHDOG_OPEN_TIMEOUT=30\n")
        else:
            drop = EXT if case == "sem-pin-ext" else NOWAYOUT
            text = "\n".join(
                ln for ln in text.splitlines()
                if not any(f"CONFIG_{s} " in ln for s in drop)) + "\n"
        p.write_text(text)


def run_all(root):
    cfg = root / "arch/arm64/configs"
    cmds = {
        "defconfig-power": [
            sys.executable, "-B",
            str(ROOT / "scripts/check-rodin-defconfig-power.py"),
            str(cfg / "rodin_defconfig")],
        "watchdog-rtc": [
            sys.executable, "-B",
            str(ROOT / "scripts/check-rodin-watchdog-rtc-suspend.py"),
            "--root", str(root)],
        "fonte-unica": [
            sys.executable, "-B",
            str(ROOT / "scripts/check-rodin-power-fonte-unica.py"),
            "--configs", str(cfg), "--effective"],
    }
    return {name: subprocess.run(cmd, capture_output=True, text=True,
                                 timeout=60).returncode
            for name, cmd in cmds.items()}


class WatchdogExtL1911(unittest.TestCase):
    def test_ci_glob_cobre_este_teste(self):
        wf = ROOT / ".github/workflows/mini-build.yml"
        self.assertTrue(wf.is_file(), "mini-build.yml ausente")
        self.assertIn("tests/test_73_real_*.py", wf.read_text())

    def test_base_passa_nos_tres_espelhos(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(run_all(build(td)),
                             {"defconfig-power": 0, "watchdog-rtc": 0,
                              "fonte-unica": 0})

    def test_mutacoes_falham_nos_tres_espelhos(self):
        for case in ("prefixo", "sem-pin-ext", "sem-pin-nowayout"):
            with self.subTest(case=case), \
                    tempfile.TemporaryDirectory() as td:
                root = build(td)
                mutate(root, case)
                for name, rc in run_all(root).items():
                    self.assertEqual(
                        rc, 1, f"{case}: {name} rc={rc}, quer FAIL")


if __name__ == "__main__":
    unittest.main()
