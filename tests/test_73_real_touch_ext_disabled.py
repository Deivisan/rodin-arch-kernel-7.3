"""Lane1877: touchscreen estrangeiro residual fail-closed (NAO-FLASHABLE).

Peca do rodin: Goodix GT9916R SPI1 (BERLIN_SPI=m) + 2a fonte local
FT3683G=m no fragmento. ATMEL_MXT/ILI210X/ELAN/EDT_FT5X06/
HIMAX_HX83112B eram heranca do seed (=m nos 2 espelhos, sem pin no
fragmento, sem checker no mini-build). Mutacao tem que derrubar.
HW=0, placar intacto.
"""
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
FOREIGN = ("ATMEL_MXT", "ILI210X", "ELAN", "EDT_FT5X06",
           "HIMAX_HX83112B")
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-display-touch.config")


def load(name):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "scripts" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestTouchExtDisabled(unittest.TestCase):
    def test_pins_off_nos_3_espelhos(self):
        for name in MIRRORS:
            lines = (CFG / name).read_text().splitlines()
            for sym in FOREIGN:
                pin = f"# CONFIG_TOUCHSCREEN_{sym} is not set"
                self.assertEqual(lines.count(pin), 1, f"{name}: {pin}")
                self.assertNotIn(f"CONFIG_TOUCHSCREEN_{sym}=m", lines)
                self.assertNotIn(f"CONFIG_TOUCHSCREEN_{sym}=y", lines)
            self.assertEqual(
                lines.count("CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=m"), 1)

    def test_checker_real_e_wiring_mini_build(self):
        r = subprocess.run(
            [sys.executable,
             str(ROOT / "scripts/check_defconfig_display_touch.py"),
             "--root", str(ROOT)],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        fetch = mini.index('git -C "$TREE" fetch')
        for call in ('python3 "$ROOT/scripts/'
                     'check_defconfig_display_touch.py" --root "$ROOT"',
                     'python3 "$ROOT/scripts/'
                     'check_display_touch_disabled.py"'):
            self.assertIn(call, mini)
            self.assertLess(mini.index(call), fetch,
                            "checker tem que rodar antes do fetch")
        # default/select no .config resolvido: allowlist BERLIN only.
        self.assertIn("CONFIG_TOUCHSCREEN_(GOODIX_BERLIN_(SPI|CORE)|FOCALTECH_FT3683G)=m",
                      mini)

    def _mutant(self, name, old, new):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "arch/arm64/configs").mkdir(parents=True)
        for n in MIRRORS:
            shutil.copy(CFG / n, tmp / "arch/arm64/configs" / n)
        p = tmp / "arch/arm64/configs" / name
        t = p.read_text()
        self.assertIn(old, t)
        p.write_text(t.replace(old, new, 1))
        chk = load("check_defconfig_display_touch")
        self.assertTrue(chk.check(tmp), f"mutacao passou: {name} {new}")

    def test_mutacoes_config(self):
        for name in MIRRORS:  # religar estrangeiro em qualquer espelho
            self._mutant(name, "# CONFIG_TOUCHSCREEN_ELAN is not set",
                         "CONFIG_TOUCHSCREEN_ELAN=m")
        # pin so em comentario + ligado: substring nao conta
        self._mutant("rodin_defconfig",
                     "# CONFIG_TOUCHSCREEN_ATMEL_MXT is not set",
                     "# # CONFIG_TOUCHSCREEN_ATMEL_MXT is not set\n"
                     "CONFIG_TOUCHSCREEN_ATMEL_MXT=m")
        # estrangeiro novo via seed/default/select (fora da lista)
        self._mutant("seed-off.config", "CONFIG_INPUT_TOUCHSCREEN=y",
                     "CONFIG_INPUT_TOUCHSCREEN=y\n"
                     "CONFIG_TOUCHSCREEN_SYNAPTICS_I2C=m")
        # duplicado
        self._mutant("rodin-73-display-touch.config",
                     "# CONFIG_TOUCHSCREEN_HIMAX_HX83112B is not set",
                     "# CONFIG_TOUCHSCREEN_HIMAX_HX83112B is not set\n"
                     "# CONFIG_TOUCHSCREEN_HIMAX_HX83112B is not set")
        # marcador fora do cabecalho: substring em comentario nao basta
        chk = load("check_defconfig_display_touch")
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "arch/arm64/configs").mkdir(parents=True)
        for n in MIRRORS:
            t = (CFG / n).read_text()
            if n == "rodin-73-display-touch.config":
                head, _, tail = t.partition("\n")
                t = "# fragmento\n" + "\n".join(
                    t.splitlines()[5:]) + "\n# NAO-FLASHABLE HW=0\n"
            (tmp / "arch/arm64/configs" / n).write_text(t)
        self.assertTrue(chk.check(tmp), "marcador tardio passou")

    def test_no_touch_sem_status_eh_okay_implicito(self):
        dchk = load("check_display_touch_disabled")
        base = """
/ {
 uart0: serial@11001000 { status = "okay"; };
 dsi0: dsi@1420a000 { status = "disabled"; };
 rodin_42_02_0a_dsc_vdo: panel1@0 { status = "disabled"; };
 rodin_36_02_0b_dsc_vdo: panel2@1 { status = "disabled"; };
 dispsys_config_clk: syscon@14000000 { status = "disabled"; };
 dispsys1_config_clk: syscon@14200000 { status = "disabled"; };
 ovlsys_config_clk: syscon@14400000 { status = "disabled"; };
 disp_dsc_wrap0: disp1-dsc-wrap0@14206000 { status = "disabled"; };
 smi_disp_common: smi-disp-comm@1e801000 { status = "disabled"; };
 disp_iommu: iommu@1e816000 { status = "disabled"; };
 mipi_tx_config0: mipi-tx-config0@11e90000 { status = "disabled"; };
 mipi_tx_config1: mipi-tx-config0@11ea0000 { status = "disabled"; };
 goodix_touch: touch@0 { status = "disabled"; };
 spi1: spi@11011800 { status = "disabled"; };
};
"""
        def run(text):
            clean = dchk.strip_comments(text, "mut.dts")
            lines = [(pathlib.Path("mt6899-rodin.dts"), n, l)
                     for n, l in enumerate(clean.splitlines(), 1)]
            return dchk.check(lines)[0]
        self.assertEqual(run(base), [])
        foreign = ('\n&spi1 { atmel_touch: touchscreen@4a { '
                   'compatible = "atmel,maxtouch"; reg = <0x4a>; }; };\n')
        # sem status: escapa da contagem okay==1, tem que falhar
        self.assertTrue(run(base + foreign))
        # status so em comentario idem
        commented = foreign.replace(
            "reg =", '/* status = "disabled"; */ reg =')
        self.assertTrue(run(base + commented))
        # okay explicito idem
        self.assertTrue(run(base + foreign.replace(
            "reg =", 'status = "okay"; reg =')))


if __name__ == "__main__":
    unittest.main()
