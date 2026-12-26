#!/usr/bin/env python3
"""TPM estrangeiro/HWRNG fail-closed: pin OFF + checker chamado no CI."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-tpm-hwrng-disabled.py"
OFF = [
    "CONFIG_TCG_TPM", "CONFIG_TCG_TIS", "CONFIG_TCG_TIS_SPI",
    "CONFIG_TCG_TIS_SPI_CR50", "CONFIG_TCG_TIS_I2C_CR50",
    "CONFIG_TCG_TIS_I2C_INFINEON", "CONFIG_HW_RANDOM_TPM",
]


def run_checker(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class TpmHwrngTest(unittest.TestCase):
    def make_root(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        cfg = tmp / "arch/arm64/configs"
        dts = tmp / "arch/arm64/boot/dts/mediatek"
        cfg.mkdir(parents=True)
        dts.mkdir(parents=True)
        body = "CONFIG_HW_RANDOM=y\nCONFIG_HW_RANDOM_VIRTIO=y\n" + "".join(
            f"# {s} is not set\n" for s in OFF)
        (cfg / "rodin_defconfig").write_text(body)
        (cfg / "seed-off.config").write_text(body)
        (cfg / "rodin-73-usb.config").write_text("CONFIG_USB=y\n")
        (dts / "mt6899-rodin.dts").write_text(
            '/dts-v1/;\n/ { compatible = "mediatek,mt6899"; };\n')
        return tmp

    def test_real_tree_passes_and_ci_calls_checker(self):
        r = run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-tpm-hwrng-disabled.py", mini)

    def test_mutations_fail(self):
        cases = [
            ("religa TCG_TPM (default y do HW_RANDOM_TPM)",
             "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_TCG_TPM is not set", "CONFIG_TCG_TPM=y"),
            ("remove pin HW_RANDOM_TPM (volta o default invisivel)",
             "arch/arm64/configs/seed-off.config",
             "# CONFIG_HW_RANDOM_TPM is not set\n", ""),
            ("pin falso em comentario nao conta",
             "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_TCG_TIS_I2C_INFINEON is not set",
             "# CONFIG_TCG_TIS_I2C_INFINEON is not set (talvez)"),
            ("duplicado religa CR50",
             "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_TCG_TIS_SPI_CR50 is not set",
             "# CONFIG_TCG_TIS_SPI_CR50 is not set\n"
             "CONFIG_TCG_TIS_SPI_CR50=y"),
            ("derruba HW_RANDOM_VIRTIO (QEMU)",
             "arch/arm64/configs/rodin_defconfig",
             "CONFIG_HW_RANDOM_VIRTIO=y",
             "# CONFIG_HW_RANDOM_VIRTIO is not set"),
            ("fragmento religa Infineon",
             "arch/arm64/configs/rodin-73-usb.config",
             "CONFIG_USB=y",
             "CONFIG_USB=y\nCONFIG_TCG_TIS_I2C_INFINEON=y"),
            ("no cr50 inventado no DTS",
             "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
             'compatible = "mediatek,mt6899";',
             'compatible = "google,cr50";'),
        ]
        for name, rel, old, new in cases:
            with self.subTest(name=name):
                root = self.make_root()
                p = root / rel
                p.write_text(p.read_text().replace(old, new, 1))
                r = run_checker(root)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
