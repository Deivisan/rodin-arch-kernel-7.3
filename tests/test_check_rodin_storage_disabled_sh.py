#!/usr/bin/env python3
"""Negativo do gate DTB MMC/UFS (check-rodin-storage-disabled.sh).

NAO-FLASHABLE, HW=0: DTB sintetico compilado com dtc em tempdir.
Integro (6 nos disabled) PASSA; flip ufshci okay, no mmc@ extra
okay e DTB ausente tem que FALHAR. Ferramenta ausente = FAIL do
teste, nunca skip (anti fail-open).
"""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-storage-disabled.sh"

NODES = (
    ("syscon@112b8000", "mediatek,mt6899-ufscfg"),
    ("syscon@112bb000", "mediatek,mt6899-ufscfg"),
    ("mmc@11240000", "mediatek,mt6899-mmc"),
    ("mmc@11242000", "mediatek,mt6899-mmc"),
    ("ufsphy@112a0000", "mediatek,mt6899-ufsphy"),
    ("ufshci@112b0000", "mediatek,mt6899-ufshci"),
)


def dts(flip=None, extra=""):
    body = "\n".join(
        f'\t\t{name} {{ compatible = "{compat}"; '
        f'status = "{"okay" if name == flip else "disabled"}"; }};'
        for name, compat in NODES)
    return ("/dts-v1/;\n/ {\n\t#address-cells = <2>;\n"
            "\t#size-cells = <2>;\n\tsoc {\n"
            "\t\t#address-cells = <2>;\n\t\t#size-cells = <2>;\n"
            f"{body}\n{extra}\t}};\n}};\n")


class StorageDisabledSh(unittest.TestCase):
    def setUp(self):
        for tool in ("dtc", "fdtget", "fdtdump"):
            self.assertIsNotNone(shutil.which(tool),
                                 f"{tool} ausente: nao da pra provar")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = pathlib.Path(self.tmp.name)

    def run_dts(self, text):
        src = self.d / "x.dts"
        dtb = self.d / "x.dtb"
        src.write_text(text)
        r = subprocess.run(["dtc", "-I", "dts", "-O", "dtb",
                            "-o", str(dtb), str(src)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return subprocess.run(["sh", str(CHECKER), str(dtb)],
                              capture_output=True, text=True, timeout=30)

    def test_integro_pass(self):
        r = self.run_dts(dts())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("verify OK", r.stdout)

    def test_flip_ufshci_okay_fail(self):
        r = self.run_dts(dts(flip="ufshci@112b0000"))
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_flip_mmc_okay_fail(self):
        r = self.run_dts(dts(flip="mmc@11240000"))
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_mmc_extra_okay_fail(self):
        extra = ('\t\tmmc@99990000 { compatible = "mediatek,mt6899-mmc";'
                 ' status = "okay"; };\n')
        r = self.run_dts(dts(extra=extra))
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_dtb_ausente_fail(self):
        r = subprocess.run(["sh", str(CHECKER), str(self.d / "nada.dtb")],
                           capture_output=True, text=True, timeout=30)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
