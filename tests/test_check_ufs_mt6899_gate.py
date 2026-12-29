#!/usr/bin/env python3
"""Negativo do gate UFS MT6899 (check-ufs-mt6899-gate.py).

NAO-FLASHABLE, HW=0. Fixture sintetica integra PASSA; cada mutacao
que arma device/write tem que FALHAR: lock 0->1, token de acesso a
hardware, status okay, Kconfig default y, arquivo ausente.

Checker corrigido p/ o no real em mt6899-storage.dtsi
(mt6899-storage.dtsi nunca existiu); positivo sobre a arvore
real incluido abaixo.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-ufs-mt6899-gate.py"

GATE_H = """\
#define UFS_MT6899_WRITE_ENABLED 0
#if UFS_MT6899_WRITE_ENABLED
#error write proibido
#endif
#define UFS_MT6899_DEVICE_ENABLED 0
#if UFS_MT6899_DEVICE_ENABLED
#error device proibido
#endif
enum { UFS_MT6899_OP_WRITE, UFS_MT6899_OP_FORMAT, UFS_MT6899_OP_ERASE,
       UFS_MT6899_OP_DISCARD, UFS_MT6899_OP_FLUSH,
       UFS_MT6899_OP_POWER_MODE, UFS_MT6899_OP_LINK_START,
       UFS_MT6899_OP_PROVISION };
enum { UFS_MT6899_MISSING_NODE_AVAILABLE = 1U << 0,
       UFS_MT6899_MISSING_REG = 1U << 1,
       UFS_MT6899_MISSING_IRQS = 1U << 2,
       UFS_MT6899_MISSING_PHYS = 1U << 3,
       UFS_MT6899_MISSING_PHY_NAME = 1U << 4,
       UFS_MT6899_MISSING_CLOCKS = 1U << 5,
       UFS_MT6899_MISSING_RESETS = 1U << 6,
       UFS_MT6899_MISSING_PHY_PROVIDER = 1U << 7,
       UFS_MT6899_MISSING_CLOCK_PROVIDER = 1U << 8,
       UFS_MT6899_MISSING_RESET_PROVIDER = 1U << 9,
       UFS_MT6899_MISSING_SUPPLY_PROVIDER = 1U << 10 };
static const unsigned int spis[] = { 707, 716, 717, 718, 719, 720, 721, 722, 723 };
static int exact(void) { return reg_addr != 0x112b0000 || reg_size != 0x2a00 || clock_names != 13; }
static inline int ufs_mt6899_op_gate(int op) { return -EPERM; }
static inline int ufs_mt6899_probe_gate(void)
{
\treturn -ENODEV;
}
static inline int ufs_mt6899_probe_gate_ctx(const void *ctx)
{
\treturn ufs_mt6899_validate_probe_ctx(ctx) ? -EINVAL : -ENODEV;
}
"""
DRV_C = """\
static int ufs_mt6899_probe(void *pdev)
{
\tstruct ufs_mt6899_probe_ctx ctx = { };
\tof_property_read_u32_array(node, "reg", reg, 4);
\tof_property_read_u32_array(node, "interrupts", irqs, 27);
\tof_property_count_strings(node, "clock-names");
\treturn ufs_mt6899_probe_gate_ctx(&ctx);
}
"""
DTSI = """\
/ {
\tsoc {
\t\tufshci: ufshci@112b0000 {
\t\t\tcompatible = "mediatek,mt6899-ufshci";
\t\t\treg = <0 0x112b0000 0 0x2a00>;
\t\t\tstatus = "disabled";
\t\t};
\t};
};
"""
KCFG = """\
config SCSI_UFS_MT6899_GATE
\tbool "UFS MT6899 gate"
\tdefault n
"""
FILES = {
    "drivers/ufs/host/ufs-mt6899-gate.h": GATE_H,
    "drivers/ufs/host/ufs-mt6899.c": DRV_C,
    "arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi": DTSI,
    "drivers/ufs/host/Kconfig.ufs-mt6899": KCFG,
}


class UfsGate(unittest.TestCase):
    def run_tree(self, files):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for rel, text in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text)
            return subprocess.run(
                [sys.executable, str(CHECKER), str(root)],
                capture_output=True, text=True, timeout=30)

    def mutated(self, rel, old, new):
        files = dict(FILES)
        self.assertIn(old, files[rel], f"ancora ausente em {rel}")
        files[rel] = files[rel].replace(old, new, 1)
        return self.run_tree(files)

    def test_fixture_integra_pass(self):
        r = self.run_tree(FILES)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("RESULT PASS", r.stdout)

    def test_lock_write_1_fail(self):
        r = self.mutated("drivers/ufs/host/ufs-mt6899-gate.h",
                         "#define UFS_MT6899_WRITE_ENABLED 0",
                         "#define UFS_MT6899_WRITE_ENABLED 1")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_token_writel_fail(self):
        r = self.mutated("drivers/ufs/host/ufs-mt6899.c",
                         "return ufs_mt6899_probe_gate_ctx(&ctx);",
                         "writel(1, 0); return ufs_mt6899_probe_gate_ctx(&ctx);")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_status_okay_fail(self):
        r = self.mutated(
            "arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi",
            'status = "disabled";', 'status = "okay";')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_kconfig_default_y_fail(self):
        r = self.mutated("drivers/ufs/host/Kconfig.ufs-mt6899",
                         "default n", "default y")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_arquivo_ausente_fail(self):
        files = dict(FILES)
        del files["arch/arm64/boot/dts/mediatek/mt6899-storage.dtsi"]
        r = self.run_tree(files)
        self.assertNotEqual(r.returncode, 0, r.stdout)


    def test_reg_addr_phy_window_fail(self):
        r = self.mutated("drivers/ufs/host/ufs-mt6899-gate.h",
                         "reg_addr != 0x112b0000",
                         "reg_addr != 0x112a0000")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_spi_foreign_fail(self):
        r = self.mutated("drivers/ufs/host/ufs-mt6899-gate.h",
                         "721, 722, 723", "721, 722, 724")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_clock_names_12_fail(self):
        r = self.mutated("drivers/ufs/host/ufs-mt6899-gate.h",
                         "clock_names != 13", "clock_names != 12")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_arvore_real_pass(self):
        r = subprocess.run([sys.executable, str(CHECKER), str(ROOT)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
