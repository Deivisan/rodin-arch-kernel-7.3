#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Negativos CLI dos 3 checkers A-M mais criticos (lane 05, HW=0).

NAO-FLASHABLE. Cada caso roda o checker como subprocess (exit code
real, nao so funcao em memoria): baseline PASS (rc=0) e mutante
FAIL (rc=1). Cobre os gaps do inventario 05-sem-neg-am:
  1. check-mt6363-lane.py -- teste negativo existia orfao
     (tests/test_mt6363_lane.py fora de explicitos/glob do CI e
     script-style sem TestCase) e o checker estava defasado vs DTS.
  2. check-defconfig-fonte-unica.py -- unico A-M sem negativo em
     tests/test_*.py (so scripts/test_check_defconfig_fonte_unica.py).
  3. check-mt6899-clk-spi-hwv.py -- mutantes so em memoria
     (assertIsNotNone); CLI negativo (rc=1) nunca exercitado.
Plugavel: adicionar tests/test_check_negativos_am_criticos.py aos
explicitos de scripts/ci/run-lane-tests.sh (unittest discover).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def run(argv, timeout=30):
    return subprocess.run([sys.executable] + [str(a) for a in argv],
                          capture_output=True, text=True,
                          timeout=timeout)


class Mt6363LaneNegativo(unittest.TestCase):
    CHECK = ROOT / "scripts/check-mt6363-lane.py"
    DTS = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi"
    GUARD = (ROOT / "lab/metodologia-73/04-mt6363/drivers/mfd/"
             "mt6363-rodin-guard.c")
    BINDING = (ROOT / "lab/metodologia-73/04-mt6363/Documentation/"
               "devicetree/bindings/mfd/mediatek,mt6363.yaml")

    def run_mutant(self, dts_text=None, guard_text=None):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            d, g = td / "x.dtsi", td / "x.c"
            d.write_text(self.DTS.read_text()
                         if dts_text is None else dts_text)
            g.write_text(self.GUARD.read_text()
                         if guard_text is None else guard_text)
            return run([self.CHECK, d, g, self.BINDING])

    def test_baseline_real_pass(self):
        r = self.run_mutant()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_negativo_always_on(self):
        dts = self.DTS.read_text()
        bad = dts.replace('regulator-name = "mt6363_vemc";',
                          'regulator-name = "mt6363_vemc";\n'
                          "\t\t\t\tregulator-always-on;", 1)
        self.assertNotEqual(bad, dts)
        r = self.run_mutant(dts_text=bad)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("regulator-always-on", r.stdout)

    def test_negativo_guard_probe_sucesso(self):
        guard = self.GUARD.read_text()
        bad = guard.replace("return -ENODEV;", "return 0;")
        self.assertNotEqual(bad, guard)
        r = self.run_mutant(guard_text=bad)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_negativo_interrupts_vendor(self):
        dts = self.DTS.read_text()
        bad = dts.replace("interrupts = <4 0 4>;",
                          "interrupts = <4>;", 1)
        self.assertNotEqual(bad, dts)
        r = self.run_mutant(dts_text=bad)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


class DefconfigFonteUnicaNegativo(unittest.TestCase):
    CHECK = ROOT / "scripts/check-defconfig-fonte-unica.py"

    def run_cfg(self, defconfig, fragment=None):
        with tempfile.TemporaryDirectory() as td:
            cfg = pathlib.Path(td) / "arch/arm64/configs"
            cfg.mkdir(parents=True)
            (cfg / "rodin_defconfig").write_text(defconfig)
            (cfg / "rodin-73-usb.config").write_text(
                fragment if fragment is not None
                else "# fragmento sintetico\n")
            # piso anti-truncamento (noite-0556 lane05): scan exige
            # >=10 fragmentos; so-comentario e legitimo.
            for i in range(9):
                (cfg / f"rodin-73-sintetico{i}.config").write_text(
                    "# fragmento sintetico\n")
            # caca6/07: baseline exato so-no-fragmento espelhado.
            (cfg / "rodin-73-connsys.config").write_text(
                "# CONFIG_WLAN is not set\n")
            (cfg / "rodin-73-modem-ccci-skeleton.config").write_text(
                "# CONFIG_MTK_CCCI_MT6899 is not set\n")
            (cfg / "rodin-73-display-touch.config").write_text(
                "# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set\n")
            (cfg / "rodin-73-touch-dual.config").write_text(
                "# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set\n")
            return run([self.CHECK, "--root", td])

    def test_baseline_sintetico_pass(self):
        # baseline acima do piso anti-truncamento: >=1000 simbolos
        # + ancora CONFIG_ARCH_MEDIATEK=y (lane05 noite-0556).
        defconfig = ("CONFIG_ARCH_MEDIATEK=y\nCONFIG_INPUT=y\n"
                     + "".join(f"CONFIG_SINTETICO_{i}=y\n"
                               for i in range(1000))
                     + "# CONFIG_X is not set\n")
        r = self.run_cfg(defconfig)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_negativo_duplicado_e_conflito(self):
        for bad in ("CONFIG_INPUT=y\nCONFIG_INPUT=y\n",
                    "CONFIG_INPUT=y\n# CONFIG_INPUT is not set\n",
                    "CONFIG_X=n\n",
                    "CONFIG_X\n"):
            r = self.run_cfg(bad)
            self.assertEqual(r.returncode, 1, bad + r.stdout)

    def test_negativo_fragmento_vs_defconfig(self):
        r = self.run_cfg("CONFIG_INPUT=y\n",
                         fragment="# CONFIG_INPUT is not set\n")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


class ClkSpiHwvNegativoCli(unittest.TestCase):
    """CLI negativo via arvore tmp com o layout que o checker espera
    (ROOT = pai de scripts/): mutar o driver copiado tem que dar
    rc=1, provando o wiring main()->exit, nao so check_texts()."""

    def run_tree(self, mutate_driver=None):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            layout = {
                "scripts/check-mt6899-clk-spi-hwv.py":
                    ROOT / "scripts/check-mt6899-clk-spi-hwv.py",
                "drivers/clk/mediatek/clk-mt6899.c":
                    ROOT / "drivers/clk/mediatek/clk-mt6899.c",
                "include/dt-bindings/clock/mt6899-clk.h":
                    ROOT / "include/dt-bindings/clock/mt6899-clk.h",
            }
            for pat in ("0009*", "0010*", "0057*"):
                for hit in (ROOT / "patches/rodin").glob(pat):
                    layout[f"patches/rodin/{hit.name}"] = hit
            for rel, src in layout.items():
                dst = td / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
            if mutate_driver is not None:
                drv = td / "drivers/clk/mediatek/clk-mt6899.c"
                text = drv.read_text()
                bad = mutate_driver(text)
                self.assertNotEqual(bad, text)
                drv.write_text(bad)
            return run([td / "scripts/check-mt6899-clk-spi-hwv.py"])

    def test_baseline_cli_pass(self):
        r = self.run_tree()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_negativo_divisor_cli(self):
        r = self.run_tree(lambda t: t.replace(
            '"univpll_d6_d4", "univpll", 1, 24',
            '"univpll_d6_d4", "univpll", 1, 25'))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main()
