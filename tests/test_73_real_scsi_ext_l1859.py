"""SCSI/ATA estrangeiro residual fora do checker (lane1859).

NAO-FLASHABLE, HW=0. Rodin (MT6899) nao tem SAS/RAID/SATA/PATA: o
storage e UFS (disabled no DTS). MEGARAID_SAS=y, SCSI_MPT3SAS=m,
SCSI_SAS_ATA=y, AHCI_DWC=m, AHCI_CEVA=y e PATA_OF_PLATFORM=y vinham
do seed generico e escapavam de FOREIGN_PREFIXES (que so tinha
SCSI_HISI_/SATA_): checker PASS com driver RAID built-in no Image.
Pin off explicito nos dois espelhos + prefixo no checker; o
mini-build reprova se o pin resolver =y/=m no .config.
"""
import importlib.util
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = (ROOT / "arch/arm64/configs/rodin_defconfig",
           ROOT / "arch/arm64/configs/seed-off.config")
RESIDUAL = ("MEGARAID_SAS", "SCSI_MPT3SAS", "SCSI_SAS_ATA",
            "AHCI_DWC", "AHCI_CEVA", "PATA_OF_PLATFORM")


def load_checker():
    path = ROOT / "scripts/check-rodin-defconfig-roundtrip.py"
    spec = importlib.util.spec_from_file_location("roundtrip", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestScsiExtL1859(unittest.TestCase):
    def test_residual_off_explicito_nos_espelhos(self):
        for cfg in CONFIGS:
            lines = cfg.read_text().splitlines()
            for sym in RESIDUAL:
                # Linha exata ancorada: comentario/substring nao conta.
                self.assertEqual(
                    lines.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{cfg.name}: pin off de {sym} ausente/duplicado")
                self.assertFalse(
                    [ln for ln in lines
                     if re.match(rf"CONFIG_{sym}=[ym]$", ln)],
                    f"{cfg.name}: {sym} ligado")

    def test_checker_enxerga_residual(self):
        mod = load_checker()
        for sym in RESIDUAL:
            findings = set()
            mod.check_actuation({sym: "y"}, "mut", findings)
            self.assertEqual(
                findings, {f"FOREIGN-DRIVER:{sym}=y@mut"},
                f"{sym}=y escapou de FOREIGN_PREFIXES")
            findings = set()
            mod.check_actuation({sym: "n"}, "mut", findings)
            self.assertEqual(findings, set(), f"{sym}=n gerou finding")


if __name__ == "__main__":
    unittest.main()
