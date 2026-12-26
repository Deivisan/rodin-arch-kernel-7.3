#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Crypto/HWRNG MT6899 fail-closed: positivo no repo + negativos."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK = "scripts/check-rodin-crypto-hwrng-disabled.py"


def run(root):
    return subprocess.run(
        [sys.executable, str(root / CHECK), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class CryptoHwrng(unittest.TestCase):
    def make_root(self):
        tmp = tempfile.mkdtemp(prefix="l1788-")
        self.addCleanup(shutil.rmtree, tmp, True)
        root = pathlib.Path(tmp)
        for rel in ("arch/arm64/configs", "arch/arm64/boot/dts/mediatek",
                    "scripts"):
            (root / rel).mkdir(parents=True)
        for f in (ROOT / "arch/arm64/configs").glob("*.config"):
            shutil.copy(f, root / "arch/arm64/configs" / f.name)
        shutil.copy(ROOT / "arch/arm64/configs/rodin_defconfig",
                    root / "arch/arm64/configs/rodin_defconfig")
        for pat in ("mt6899*.dts", "mt6899*.dtsi"):
            for f in (ROOT / "arch/arm64/boot/dts/mediatek").glob(pat):
                shutil.copy(f, root / "arch/arm64/boot/dts/mediatek" / f.name)
        shutil.copy(ROOT / CHECK, root / CHECK)
        return root

    def mutate(self, root, rel, old, new):
        p = root / rel
        t = p.read_text()
        self.assertIn(old, t)
        p.write_text(t.replace(old, new, 1))

    def test_repo_real_passa(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_negativos(self):
        casos = [
            ("religa hisi trng", "arch/arm64/configs/rodin_defconfig",
             "# CONFIG_HW_RANDOM_HISI_TRNG is not set",
             "CONFIG_HW_RANDOM_HISI_TRNG=m"),
            ("remove pin optee", "arch/arm64/configs/seed-off.config",
             "# CONFIG_OPTEE is not set\n", ""),
            ("duplica simbolo", "arch/arm64/configs/rodin_defconfig",
             "CONFIG_HW_RANDOM=y\n",
             "CONFIG_HW_RANDOM=y\nCONFIG_HW_RANDOM=y\n"),
            ("derruba virtio rng", "arch/arm64/configs/rodin_defconfig",
             "CONFIG_HW_RANDOM_VIRTIO=y",
             "# CONFIG_HW_RANDOM_VIRTIO is not set"),
            ("fragmento religa ccree",
             "arch/arm64/configs/rodin-73-usb.config", None,
             "CONFIG_CRYPTO_DEV_CCREE=m\n"),
            ("no tee inventado", "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
             None, '\ntee { compatible = "linaro,optee-tz"; };\n'),
            ("seed fixa chosen", "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
             "chosen {", "chosen {\n\t\tkaslr-seed = <1 2>;"),
        ]
        for nome, rel, old, new in casos:
            with self.subTest(nome):
                root = self.make_root()
                if old is None:
                    p = root / rel
                    p.write_text(p.read_text() + new)
                else:
                    self.mutate(root, rel, old, new)
                r = run(root)
                self.assertNotEqual(r.returncode, 0,
                                    f"{nome} passou: {r.stdout}")


if __name__ == "__main__":
    unittest.main()
