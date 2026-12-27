#!/usr/bin/env python3
# Caca8-06: hwspinlock core orfao fail-closed (NAO-FLASHABLE, HW=0).
# Positivo na arvore real (pos-patch) + negativos mutando copia
# temp: cada mutacao tem que fazer o checker falhar (rc != 0).
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEEP = (
    "arch/arm64/boot/dts/mediatek", "arch/arm64/configs",
    "scripts/check-rodin-hwspinlock-disabled.py",
    "scripts/ci/resolved-config-allowlist.txt",
    "scripts/ci/check_resolved_config.py",
)


def run(root):
    return subprocess.run(
        [sys.executable,
         str(root / "scripts/check-rodin-hwspinlock-disabled.py"),
         "--root", str(root)], capture_output=True, text=True,
        timeout=30)


class HwspinlockDisabled(unittest.TestCase):
    def copy(self):
        tmp = Path(tempfile.mkdtemp(prefix="caca8-06-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for rel in KEEP:
            src, dst = ROOT / rel, tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
        return tmp

    def mutate(self, rel, old, new):
        tmp = self.copy()
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"ancora ausente em {rel}: {old!r}")
        p.write_text(text.replace(old, new, 1))
        return tmp

    def append(self, rel, extra):
        tmp = self.copy()
        with open(tmp / rel, "a") as f:
            f.write(extra)
        return tmp

    def test_positivo_arvore_real(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_neg_core_y_defconfig(self):
        tmp = self.mutate("arch/arm64/configs/rodin_defconfig",
                          "# CONFIG_HWSPINLOCK is not set",
                          "CONFIG_HWSPINLOCK=y")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_pin_removido_seed(self):
        tmp = self.mutate("arch/arm64/configs/seed-off.config",
                          "# CONFIG_HWSPINLOCK is not set\n", "")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_provider_estrangeiro(self):
        tmp = self.append("arch/arm64/configs/rodin_defconfig",
                          "CONFIG_HWSPINLOCK_OMAP=y\n")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_consumidor_hwlocks_id_fora_de_faixa(self):
        tmp = self.append(
            "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
            "\n/ { x { hwlocks = <&soc 999>; }; };\n")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_provider_hwlock_cells(self):
        tmp = self.append(
            "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
            "\n/ { hwspinlock@0 { #hwlock-cells = <1>; }; };\n")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_allowlist_religa(self):
        tmp = self.append("scripts/ci/resolved-config-allowlist.txt",
                          "CONFIG_HWSPINLOCK=y\n")
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_deny_removido(self):
        tmp = self.mutate("scripts/ci/check_resolved_config.py",
                          '"CONFIG_HWSPINLOCK":', '"CONFIG_HWSPINLOCK_X":')
        self.assertNotEqual(run(tmp).returncode, 0)

    def test_neg_deny_comentado(self):
        # substring antiga passava: chave comentada nao e DENY real
        tmp = self.mutate("scripts/ci/check_resolved_config.py",
                          '    "CONFIG_HWSPINLOCK":',
                          '    # "CONFIG_HWSPINLOCK":')
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("chave real do DENY", r.stderr)

    def test_neg_pin_fragmento_removido(self):
        tmp = self.mutate(
            "arch/arm64/configs/rodin-73-hwspinlock.config",
            "# CONFIG_HWSPINLOCK is not set\n", "")
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("rodin-73-hwspinlock.config", r.stderr)

    def test_neg_fragmento_apagado(self):
        tmp = self.copy()
        (tmp / "arch/arm64/configs/rodin-73-hwspinlock.config").unlink()
        self.assertNotEqual(run(tmp).returncode, 0)


if __name__ == "__main__":
    unittest.main()
