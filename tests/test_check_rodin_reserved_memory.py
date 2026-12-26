#!/usr/bin/env python3
"""Tests lane 06. RODIN_TREE env or argv[1] = tree root (read-only);
patched ramoops config from this staging dir overlays the phantom-ref fix."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SCRIPTS = HERE / "scripts"
TREE = Path(os.environ.get("RODIN_TREE", HERE))

def build(tmp, mutate=None):
    root = Path(tmp)
    (root / "arch/arm64/boot/dts/mediatek").mkdir(parents=True)
    (root / "arch/arm64/configs").mkdir(parents=True)
    for f in (TREE / "arch/arm64/boot/dts/mediatek").glob("*.dts*"):
        shutil.copy(f, root / "arch/arm64/boot/dts/mediatek")
    for cfg in ("rodin-73-ramoops.config", "rodin-73-reserved-memory.config"):
        src = HERE / "arch/arm64/configs" / cfg
        shutil.copy(src if src.exists() else TREE / "arch/arm64/configs" / cfg,
                    root / "arch/arm64/configs")
    if mutate:
        p = root / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        p.write_text(mutate(p.read_text()))
    return root

def run(root):
    return subprocess.run([sys.executable, str(SCRIPTS / "check-rodin-reserved-memory.py"),
                           str(root)], capture_output=True, text=True)

class T(unittest.TestCase):
    def check(self, mutate=None):
        with tempfile.TemporaryDirectory() as tmp:
            return run(build(tmp, mutate))

    def test_positive_patched(self):
        r = self.check(); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("alloc-overlaps-pmsg(disabled)=['ccci-dpmaif-cache-memory', "
                      "'ccci-dpmaif-nocache-memory']", r.stdout)

    def test_neg_enable_pool(self):
        r = self.check(lambda t: t.replace(
            'compatible = "shared-dma-pool";\n\t\t\treusable;',
            'compatible = "shared-dma-pool";\n\t\t\treusable;\n\t\t\tstatus = "okay";')
            .replace('alignment = <0x0 0x1000000>;\n\t\t\tstatus = "disabled";',
                     'alignment = <0x0 0x1000000>;'))
        self.assertNotEqual(r.returncode, 0)

    def test_neg_lk_child(self):
        r = self.check(lambda t: t.replace(
            "pmsg@6ec00000 {",
            "scp_share@0 { reg = <0x0 0x0 0x0 0x1000>; no-map; };\n\t\tpmsg@6ec00000 {"))
        self.assertNotEqual(r.returncode, 0)

    def test_neg_pmsg_ramoops_claim(self):
        r = self.check(lambda t: t.replace(
            "pmsg@6ec00000 {\n\t\t\treg",
            'pmsg@6ec00000 {\n\t\t\tcompatible = "ramoops";\n\t\t\treg'))
        self.assertNotEqual(r.returncode, 0)

    def test_neg_pmsg_moved(self):
        r = self.check(lambda t: t.replace("0x6ec00000 0x0 0x410000",
                                           "0x6ec00000 0x0 0x420000"))
        self.assertNotEqual(r.returncode, 0)

    def test_neg_memory_region_consumer(self):
        r = self.check(lambda t: t + "\n&gpu { memory-region = <&ssmr_cma_mem>; };\n")
        self.assertNotEqual(r.returncode, 0)

    def test_neg_ssmr_no_map(self):
        r = self.check(lambda t: t.replace("\t\t\treusable;\n",
                                           "\t\t\treusable;\n\t\t\tno-map;\n"))
        self.assertNotEqual(r.returncode, 0)

if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
