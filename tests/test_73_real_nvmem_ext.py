"""Lane1856: nvmem/efuse estrangeiro residual fail-closed (HW=0).

NAO-FLASHABLE. O defconfig pina NVMEM/NVMEM_MTK_EFUSE/NVMEM_RMEM/
EEPROM_AT24/AT25 off, mas os dois checkers so conheciam simbolos
exatos: provider estrangeiro ausente do defconfig (QFPROM/OCOTP/
EEPROM_93CX6/SYSFS) ligado =y/=m no defconfig ou so num fragmento
passava nos dois, e nenhum deles era chamado pelo mini-build/CI.
Este teste roda no CI (tests/test_73_real_*.py) e exige FAIL.
"""
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
POWER = ROOT / "scripts/check-rodin-defconfig-power.py"
PERIGOSO = ROOT / "scripts/check_defconfig_perigoso.py"
MINI_BUILD = ROOT / "scripts/ci/mini-build.sh"
FOREIGN = ("CONFIG_NVMEM_QCOM_QFPROM=y", "CONFIG_NVMEM_IMX_OCOTP=m",
           "CONFIG_EEPROM_93CX6=y", "CONFIG_NVMEM_SYSFS=y")


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)],
                          capture_output=True, text=True, timeout=30)


class TestNvmemExt(unittest.TestCase):
    def test_baseline_defconfig_passa_nos_dois(self):
        self.assertEqual(run(POWER, DEFCONFIG).returncode, 0)
        self.assertEqual(run(PERIGOSO, "--seed", DEFCONFIG).returncode, 0)

    def test_estrangeiro_no_defconfig_falha_nos_dois(self):
        text = DEFCONFIG.read_text()
        with tempfile.TemporaryDirectory() as td:
            for line in FOREIGN:
                mut = pathlib.Path(td) / "rodin_defconfig"
                mut.write_text(text + line + "\n")
                self.assertEqual(run(POWER, mut).returncode, 1, line)
                self.assertEqual(
                    run(PERIGOSO, "--seed", mut).returncode, 1, line)

    def test_estrangeiro_so_no_fragmento_falha(self):
        with tempfile.TemporaryDirectory() as td:
            frag = pathlib.Path(td) / "rodin-73-foreign.config"
            frag.write_text("CONFIG_NVMEM_IMX_OCOTP=m\n")
            self.assertEqual(
                run(POWER, DEFCONFIG, "--fragments", td).returncode, 1)
            self.assertEqual(
                run(PERIGOSO, "--seed", DEFCONFIG,
                    "--fragments", td).returncode, 1)

    def test_nvmem_pai_ligado_falha_no_perigoso(self):
        text = DEFCONFIG.read_text().replace(
            "# CONFIG_NVMEM is not set", "CONFIG_NVMEM=y", 1)
        with tempfile.TemporaryDirectory() as td:
            mut = pathlib.Path(td) / "rodin_defconfig"
            mut.write_text(text)
            self.assertEqual(run(PERIGOSO, "--seed", mut).returncode, 1)
            self.assertEqual(run(POWER, mut).returncode, 1)

    def test_mini_build_chama_os_dois_checkers(self):
        text = MINI_BUILD.read_text()
        self.assertIn("check-rodin-defconfig-power.py", text)
        self.assertIn("check_defconfig_perigoso.py", text)

    def test_dtb_otp_mt6899_efuse_casa_no_grep(self):
        # reposicao-1742/08: no otp@ com compatible
        # mediatek,mt6899-efuse + #nvmem-cell-cells passava no grep
        # antigo (so efuse@/mediatek,devinfo/nvmem-cells): provider
        # descrito sem status = implicitamente okay, HW=0.
        text = MINI_BUILD.read_text()
        m = re.search(r"grep -qE '([^']*lvts_e_data[^']*)'", text)
        self.assertIsNotNone(m)
        pat = m.group(1)
        mutantes = (
            'otp@11f10000 { compatible = "mediatek,mt6899-efuse"; '
            "#nvmem-cell-cells = <0x01>; };",
            'compatible = "mediatek,mt6899-efuse";',
            "#nvmem-cell-cells = <0x01>;",
            "otp@11f10000 {",
            "efuse@11f10000 {",
        )
        for mut in mutantes:
            self.assertRegex(mut, pat, mut)
        limpo = 'chosen { bootargs = "console=tty0"; };'
        self.assertNotRegex(limpo, pat)


if __name__ == "__main__":
    unittest.main()
