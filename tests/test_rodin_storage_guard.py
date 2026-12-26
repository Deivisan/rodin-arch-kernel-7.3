"""Guard MMC/UFS MT6899 fail-closed (NAO-FLASHABLE, HW=0).

Negativos: flip okay/ok, status ausente/duplicado, no extra, overlay,
alias, config MTD/UBI/overlay/BSG, driver sem prova DTS, script com
flash_erase/ubiformat/dd em bloco. Nada aqui escreve em dispositivo.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUARD = ROOT / "scripts/check-rodin-storage-guard.py"

GOOD_DTS = """
/dts-v1/;
/ {
\tsoc {
\t\tufscfg_ao_clk: syscon@112b8000 {
\t\t\tcompatible = "mediatek,mt6899-ufscfg_ao", "syscon";
\t\t\tstatus = "disabled";
\t\t};
\t\tufscfg_pdn_clk: syscon@112bb000 {
\t\t\tcompatible = "mediatek,mt6899-ufscfg_pdn", "syscon";
\t\t\tstatus = "disabled";
\t\t};
\t\tmmc1: mmc@11240000 {
\t\t\tcompatible = "mediatek,mt6899-mmc";
\t\t\tstatus = "disabled";
\t\t};
\t\tmmc2: mmc@11242000 {
\t\t\tcompatible = "mediatek,mt6899-mmc";
\t\t\tstatus = "disabled";
\t\t};
\t\tufsphy: ufsphy@112a0000 {
\t\t\tcompatible = "mediatek,mt6899-ufsphy";
\t\t\tstatus = "disabled";
\t\t};
\t\tufshci: ufshci@112b0000 {
\t\t\tcompatible = "mediatek,mt6899-ufshci";
\t\t\tstatus = "disabled";
\t\t};
\t};
};
&ufshci { status = "disabled"; };
"""
GOOD_CONFIG = ("CONFIG_MMC_MTK=y\nCONFIG_SCSI_UFS_MEDIATEK=y\n"
               "# CONFIG_MTD_UBI is not set\n# CONFIG_OF_OVERLAY is not set\n")


class Guard(unittest.TestCase):
    def run_guard(self, dts=GOOD_DTS, config=None, script=None, extra=()):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            args = [sys.executable, str(GUARD)]
            if dts is not None:
                (td / "a.dtsi").write_text(dts)
                args += ["--dts", str(td / "a.dtsi")]
            if config is not None:
                (td / "defconfig").write_text(config)
                args += ["--defconfig", str(td / "defconfig")]
            if script is not None:
                (td / "s.sh").write_text(script)
                args += ["--scan-scripts", str(td / "s.sh")]
            args += list(extra)
            return subprocess.run(args, capture_output=True, text=True,
                                  timeout=30).returncode

    def test_positivo(self):
        self.assertEqual(self.run_guard(config=GOOD_CONFIG,
                                        script="echo ok\n"), 0)

    def test_flip_okay_e_ok(self):
        for st in ("okay", "ok"):
            bad = GOOD_DTS.replace(
                '&ufshci { status = "disabled"; };',
                f'&ufshci {{ status = "{st}"; }};')
            self.assertNotEqual(self.run_guard(dts=bad), 0, st)
            bad2 = GOOD_DTS.replace('mmc1: mmc@11240000 {\n\t\t\tcompatible'
                                    ' = "mediatek,mt6899-mmc";\n\t\t\tstatus'
                                    ' = "disabled";',
                                    'mmc1: mmc@11240000 {\n\t\t\tcompatible'
                                    f' = "mediatek,mt6899-mmc";\n\t\t\tstatus'
                                    f' = "{st}";')
            self.assertNotEqual(self.run_guard(dts=bad2), 0, st)

    def test_status_ausente_e_duplicado(self):
        bad = GOOD_DTS.replace('&ufshci { status = "disabled"; };',
                               "&ufshci { };")
        self.assertNotEqual(self.run_guard(dts=bad), 0)
        bad = GOOD_DTS.replace('&ufshci { status = "disabled"; };',
                               '&ufshci { status = "disabled";'
                               ' status = "okay"; };')
        self.assertNotEqual(self.run_guard(dts=bad), 0)

    def test_no_extra_enabled_e_label_ausente(self):
        bad = GOOD_DTS + ('\n/ { soc { ufshci@112c0000 { compatible ='
                          ' "mediatek,mt8183-ufshci"; status = "okay";'
                          ' }; }; };\n')
        self.assertNotEqual(self.run_guard(dts=bad), 0)
        bad = GOOD_DTS.replace("ufsphy: ufsphy@112a0000",
                               "ufsphyx: ufsphy@112a0000")
        self.assertNotEqual(self.run_guard(dts=bad), 0)

    def test_overlay_alias_bootargs(self):
        for frag in (
                '\n/ { fragment@0 { target = <&ufshci>; __overlay__ {'
                ' status = "okay"; }; }; };\n',
                '\n/ { aliases { mmc0 = &mmc1; }; };\n',
                '\n/ { chosen { bootargs = "root=/dev/mmcblk0p1"; }; };\n'):
            self.assertNotEqual(self.run_guard(dts=GOOD_DTS + frag), 0, frag)

    def test_config_perigosa(self):
        for sym in ("CONFIG_MTD_BLOCK=y", "CONFIG_MTD_UBI=m",
                    "CONFIG_UBIFS_FS=m", "CONFIG_OF_OVERLAY=y",
                    "CONFIG_OF_CONFIGFS=m", "CONFIG_SCSI_UFS_BSG=y"):
            self.assertNotEqual(
                self.run_guard(config=GOOD_CONFIG + sym + "\n"), 0, sym)
        # Driver storage sem prova DTS no mesmo run: fail-closed.
        self.assertNotEqual(self.run_guard(dts=None, config=GOOD_CONFIG), 0)
        # Simbolo conflitante.
        self.assertNotEqual(self.run_guard(
            config=GOOD_CONFIG + "CONFIG_MTD_UBI=y\n"), 0)

    def test_script_mtd_bloco(self):
        for cmd in ("flash_erase /dev/mtd0 0 0\n", "ubiformat /dev/sda\n",
                    "ubiattach -p /dev/mtd1\n", "dd if=x.img of=/dev/sda\n",
                    "dd if=x.img of=/dev/mmcblk0\n", "mkfs.ext4 /dev/sdb1\n",
                    "fastboot flash boot boot.img\n"):
            self.assertNotEqual(self.run_guard(script=cmd), 0, cmd)

    def test_sem_prova_e_arquivo_ausente(self):
        self.assertNotEqual(self.run_guard(dts=None), 0)
        self.assertNotEqual(self.run_guard(
            dts=None, extra=("--dts", "/nonexistent/x.dtsi")), 0)

    def test_arvore_real_quando_presente(self):
        dts_dir = pathlib.Path(os.environ.get(
            "RODIN_DTS_DIR",
            ROOT / "arch/arm64/boot/dts/mediatek"))
        defconfig = pathlib.Path(os.environ.get(
            "RODIN_DEFCONFIG", ROOT / "arch/arm64/configs/rodin_defconfig"))
        files = [dts_dir / n for n in ("mt6899-storage.dtsi",
                                       "mt6899-rodin.dts", "mt6899.dtsi")]
        if not all(f.is_file() for f in files) or not defconfig.is_file():
            self.skipTest("arvore real ausente neste layout")
        rc = subprocess.run(
            [sys.executable, str(GUARD), "--dts", *map(str, files),
             "--defconfig", str(defconfig)],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(rc.returncode, 0, rc.stderr)


if __name__ == "__main__":
    unittest.main()
