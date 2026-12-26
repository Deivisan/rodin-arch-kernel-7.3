#!/usr/bin/env python3
"""ATA/SATA estrangeiro off fail-closed (rodin MT6899, NAO-FLASHABLE, HW=0).

O rodin nao tem controlador ATA/SATA/PATA (storage = UFS/MMC, nos DTS
disabled) e nenhum no ahci/sata no DTS. Mesmo assim o defconfig herdado
ligava ATA=y + AHCI/SIL24/PATA built-in. O checker roundtrip so cobria
o prefixo SATA_ como DEBT: ATA, AHCI_DWC/CEVA, PATA_OF_PLATFORM e
SCSI_SAS_ATA escapavam sem finding, e o checker nem roda no CI.
Este teste roda no CI (glob tests/test_73_real_*.py do mini-build.yml).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
OFF = ("ATA", "SATA_AHCI", "SATA_AHCI_PLATFORM", "AHCI_DWC",
       "AHCI_CEVA", "SATA_SIL24", "PATA_OF_PLATFORM", "SCSI_SAS_ATA")
FAMILY = re.compile(
    r"^CONFIG_(ATA(_[A-Z0-9_]+)?|SATA_[A-Z0-9_]+|AHCI_[A-Z0-9_]+|"
    r"PATA_[A-Z0-9_]+|SCSI_SAS_ATA)=[ym]$")


def errors(text, label):
    """Pin exato ancorado 1x por simbolo; comentario nao conta como pin."""
    errs = []
    lines = text.splitlines()
    for sym in OFF:
        pin = f"# CONFIG_{sym} is not set"
        if lines.count(pin) != 1:
            errs.append(f"{label}: pin off exato ausente/duplicado: {pin}")
    for line in lines:
        if FAMILY.match(line):
            errs.append(f"{label}: ATA/SATA estrangeiro ligado: {line}")
    return errs


class AtaSataEstrangeiro(unittest.TestCase):
    def read(self, rel):
        p = ROOT / rel
        self.assertTrue(p.is_file(), f"ausente: {rel}")
        return p.read_text()

    def test_defconfig_e_seed_off(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/seed-off.config"):
            self.assertEqual(errors(self.read(rel), rel), [])

    def test_fragmentos_sem_ata_ligado(self):
        frags = sorted((ROOT / "arch/arm64/configs").glob("rodin-73-*.config"))
        self.assertTrue(frags, "nenhum fragmento: varredura vazia = FAIL")
        for frag in frags:
            for line in frag.read_text().splitlines():
                self.assertIsNone(FAMILY.match(line),
                                  f"{frag.name}: {line}")

    def test_checker_cobre_familia_sem_debt(self):
        chk = self.read("scripts/check-rodin-defconfig-roundtrip.py")
        for token in ('"ATA_"', '"AHCI_"', '"PATA_"', '"SATA_"',
                      '"ATA"', '"SCSI_SAS_ATA"'):
            self.assertIn(token, chk, f"checker sem cobertura {token}")
        self.assertNotIn("FOREIGN-DRIVER:SATA_", chk,
                         "DEBT SATA residual: divida quitada nao volta")

    def test_dts_sem_no_ahci_sata(self):
        dts = sorted((ROOT / "arch/arm64/boot/dts/mediatek").glob("mt6899*.dts*"))
        self.assertTrue(dts, "nenhum DTS: varredura vazia = FAIL")
        for f in dts:
            for line in f.read_text().splitlines():
                if "compatible" in line:
                    self.assertIsNone(
                        re.search(r"ahci|sata|pata", line, re.I),
                        f"{f.name}: no ATA/SATA inventado: {line.strip()}")

    def test_mutacoes_falham(self):
        good = "\n".join(f"# CONFIG_{s} is not set" for s in OFF) + "\n"
        self.assertEqual(errors(good, "mut"), [])
        for bad in (good.replace("# CONFIG_ATA is not set", "CONFIG_ATA=y"),
                    good.replace("# CONFIG_AHCI_CEVA is not set",
                                 "CONFIG_AHCI_CEVA=y"),
                    good.replace("# CONFIG_PATA_OF_PLATFORM is not set",
                                 "CONFIG_PATA_OF_PLATFORM=m"),
                    # pin falso em comentario nao satisfaz o pin exato
                    good.replace("# CONFIG_ATA is not set",
                                 "# nota: CONFIG_ATA is not set aqui"),
                    # duplicar pin tambem e FAIL (fonte ambigua)
                    good + "# CONFIG_ATA is not set\n"):
            self.assertTrue(errors(bad, "mut"), f"mutacao passou: {bad!r}")


if __name__ == "__main__":
    unittest.main()
