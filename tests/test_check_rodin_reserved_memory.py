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
    for cfg in ("rodin-73-ramoops.config", "rodin-73-reserved-memory.config",
                "rodin_defconfig", "seed-off.config"):
        src = HERE / "arch/arm64/configs" / cfg
        shutil.copy(src if src.exists() else TREE / "arch/arm64/configs" / cfg,
                    root / "arch/arm64/configs")
    if mutate:
        rel, fn = mutate if isinstance(mutate, tuple) else \
            ("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts", mutate)
        p = root / rel
        p.write_text(fn(p.read_text()))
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

    # --- lane08 noite-0912: boolean shape (no-map/reusable) ---
    def test_neg_nocache_reusable(self):
        r = self.check(lambda t: t.replace(
            'compatible = "mediatek,dpmaif-resv-nocache-mem";\n\t\t\tno-map;',
            'compatible = "mediatek,dpmaif-resv-nocache-mem";'
            '\n\t\t\tno-map;\n\t\t\treusable;'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_mkp_booleans(self):
        r = self.check(lambda t: t.replace(
            'compatible = "mkp-kernel-protection";',
            'compatible = "mkp-kernel-protection";'
            '\n\t\t\tno-map;\n\t\t\treusable;'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_cache_no_map(self):
        r = self.check(lambda t: t.replace(
            'compatible = "mediatek,dpmaif-resv-cache-mem";',
            'compatible = "mediatek,dpmaif-resv-cache-mem";'
            '\n\t\t\tno-map;'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    # --- lane06 coord: holes that PASSed the previous checker ---
    def test_neg_flip_pmsg_label(self):
        # pmsg_mem (lane1753): &pmsg_mem tambem e flip/consumer
        # proibido hoje; sem este mutante o label novo escapava.
        r = self.check(lambda t: t +
            '\n&pmsg_mem { status = "disabled"; };\n')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_flip_via_label_override(self):
        r = self.check(lambda t: t + '\n&ssmr_cma_mem { status = "okay"; };\n')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_duplicate_status_last_wins(self):
        r = self.check(lambda t: t.replace(
            'alignment = <0x0 0x1000000>;\n\t\t\tstatus = "disabled";',
            'alignment = <0x0 0x1000000>;\n\t\t\tstatus = "disabled";'
            '\n\t\t\tstatus = "okay";'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_lk_atf_node_outside_reserved(self):
        r = self.check(lambda t: t +
            '\n/ { atf@0 { compatible = "arm,atf";'
            ' reg = <0 0 0 0x1000>; }; };\n')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_ramoops_node_outside_reserved(self):
        r = self.check(lambda t: t +
            '\n/ { ramoops@6ec00000 { compatible = "ramoops";'
            ' reg = <0 0x6ec00000 0 0x410000>; }; };\n')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_dynamic_pool_with_reg(self):
        r = self.check(lambda t: t.replace(
            'size = <0x0 0x10000>;',
            'reg = <0x0 0x40000000 0x0 0x10000>;\n\t\t\tsize = <0x0 0x10000>;'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pool_resized(self):
        r = self.check(lambda t: t.replace("size = <0x0 0x10000000>;",
                                           "size = <0x0 0x20000000>;"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pmsg_ramoops_props(self):
        r = self.check(lambda t: t.replace(
            "reg = <0x0 0x6ec00000 0x0 0x410000>;",
            "reg = <0x0 0x6ec00000 0x0 0x410000>;\n\t\t\trecord-size = <0x10000>;"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_bootargs_memmap(self):
        r = self.check(lambda t: t.replace(
            'console=ttyS0,921600n8"', 'console=ttyS0,921600n8 memmap=4M$0x6ec00000"'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_fragment_module(self):
        r = self.check(("arch/arm64/configs/rodin-73-ramoops.config",
                        lambda t: t + "CONFIG_PSTORE_RAM=m\n"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_defconfig_pstore_on(self):
        r = self.check(("arch/arm64/configs/rodin_defconfig",
                        lambda t: t.replace("# CONFIG_PSTORE_RAM is not set",
                                            "CONFIG_PSTORE_RAM=y")))
        self.assertNotEqual(r.returncode, 0, r.stdout)


    # --- vigia-1833 lane8: furos provados no checker @5ba6784 ---
    def test_neg_ssmr_linux_cma_default_valued(self):
        r = self.check(lambda t: t.replace(
            'compatible = "shared-dma-pool";',
            'compatible = "shared-dma-pool";\n\t\t\tlinux,cma-default = <1>;'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_bootargs_cma(self):
        r = self.check(lambda t: t.replace(
            'console=ttyS0,921600n8"', 'console=ttyS0,921600n8 cma=256M"'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_fragment_cma_size_numeric(self):
        r = self.check(("arch/arm64/configs/rodin-73-reserved-memory.config",
                        lambda t: t + "CONFIG_CMA_SIZE_MBYTES=256\n"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_defconfig_cma_areas_numeric(self):
        r = self.check(("arch/arm64/configs/rodin_defconfig",
                        lambda t: t + "\nCONFIG_CMA_AREAS=7\n"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_defconfig_cma_debugfs_on(self):
        r = self.check(("arch/arm64/configs/rodin_defconfig",
                        lambda t: t.replace("# CONFIG_CMA_DEBUGFS is not set",
                                            "CONFIG_CMA_DEBUGFS=y")))
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
