#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Testes do fechamento config UFS (NAO-FLASHABLE, HW=0)."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "scripts/check-rodin-ufs-config-closure.py"
OFF7 = ("SCSI_UFS_MEDIATEK", "SCSI_UFS_BSG", "PHY_MTK_UFS",
        "BLK_DEV_SD", "SCSI_UFS_MT6899_GATE",
        "SCSI_UFS_CDNS_PLATFORM", "SCSI_UFS_DWC_TC_PLATFORM")


def fixture(root, allow_extra="", frag_drop=None):
    cfg = root / "arch/arm64/configs"
    ci = root / "scripts/ci"
    cfg.mkdir(parents=True)
    ci.mkdir(parents=True)
    off = "".join(f"# CONFIG_{s} is not set\n" for s in OFF7)
    (cfg / "rodin_defconfig").write_text(off)
    (cfg / "seed-off.config").write_text(off)
    frag = off.replace(f"# CONFIG_{frag_drop} is not set\n", "") \
        if frag_drop else off
    (cfg / "rodin-73-ufs-mt6899.config").write_text(frag)
    (ci / "resolved-config-allowlist.txt").write_text(
        "CONFIG_SCSI_UFSHCD=y\n" + allow_extra)


def run(root):
    return subprocess.run(
        [sys.executable, str(GATE), "--root", str(root)],
        capture_output=True, text=True).returncode


class UfsConfigClosure(unittest.TestCase):
    def test_limpo(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(pathlib.Path(d))
            self.assertEqual(run(d), 0)

    def test_allowlist_mediatek_y_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(pathlib.Path(d),
                    allow_extra="CONFIG_SCSI_UFS_MEDIATEK=y\n")
            self.assertEqual(run(d), 1)

    def test_fragmento_sem_cdns_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(pathlib.Path(d), frag_drop="SCSI_UFS_CDNS_PLATFORM")
            self.assertEqual(run(d), 1)

    def test_decoy_pin_exotico_reprova(self):
        # Pin \f-joined: splitlines creditava, kconfig nao casa.
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            cfg = root / "arch/arm64/configs/rodin_defconfig"
            cfg.write_text(cfg.read_text().replace(
                "# CONFIG_SCSI_UFS_MEDIATEK is not set\n",
                "# CONFIG_SCSI_UFS_MEDIATEK is not set\x0c"
                "# CONFIG_X is not set\n"))
            self.assertEqual(run(d), 1)

    def test_decoy_espaco_antes_do_pin_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            cfg = root / "arch/arm64/configs/rodin_defconfig"
            cfg.write_text(cfg.read_text().replace(
                "# CONFIG_SCSI_UFS_MEDIATEK is not set\n",
                " # CONFIG_SCSI_UFS_MEDIATEK is not set\n"))
            self.assertEqual(run(d), 1)

    def test_decoy_flip_espaco_igual_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            cfg = root / "arch/arm64/configs/rodin_defconfig"
            cfg.write_text(cfg.read_text() +
                           "CONFIG_SCSI_UFS_MEDIATEK =y\n")
            self.assertEqual(run(d), 1)

    def test_decoy_eq_n_literal_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            cfg = root / "arch/arm64/configs/rodin_defconfig"
            cfg.write_text(cfg.read_text().replace(
                "# CONFIG_SCSI_UFS_MEDIATEK is not set\n",
                "CONFIG_SCSI_UFS_MEDIATEK=n\n"))
            self.assertEqual(run(d), 1)

    def test_flip_outro_fragmento_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            (root / "arch/arm64/configs"
             / "rodin-73-touch-dual.config").write_text(
                "CONFIG_SCSI_UFS_MEDIATEK=y\n")
            self.assertEqual(run(d), 1)

    def test_flip_seed_off_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            seed = root / "arch/arm64/configs/seed-off.config"
            seed.write_text(seed.read_text().replace(
                "# CONFIG_SCSI_UFS_MEDIATEK is not set\n",
                "CONFIG_SCSI_UFS_MEDIATEK=y\n"))
            self.assertEqual(run(d), 1)

    def test_fonte_desconhecida_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            (root / "arch/arm64/configs/extra.config").write_text(
                "CONFIG_SCSI_UFS_MEDIATEK=y\n")
            self.assertEqual(run(d), 1)

    def test_decoy_pin_crlf_reprova(self):
        # read_text traduziria CRLF e creditaria pin invisivel.
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            cfg = root / "arch/arm64/configs/rodin_defconfig"
            cfg.write_bytes(cfg.read_bytes().replace(
                b"# CONFIG_SCSI_UFS_MEDIATEK is not set\n",
                b"# CONFIG_SCSI_UFS_MEDIATEK is not set\r\n"))
            self.assertEqual(run(d), 1)

    def test_sg_ligado_reprova(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(pathlib.Path(d),
                    allow_extra="CONFIG_CHR_DEV_SG=m\n")
            self.assertEqual(run(d), 1)


if __name__ == "__main__":
    unittest.main()
