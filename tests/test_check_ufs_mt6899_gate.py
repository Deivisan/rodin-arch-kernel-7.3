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
       UFS_MT6899_OP_DISCARD, UFS_MT6899_OP_FLUSH };
static inline int ufs_mt6899_op_gate(int op) { return -EPERM; }
static inline int ufs_mt6899_probe_gate(void)
{
\treturn -ENODEV;
}
"""
DRV_C = """\
static int ufs_mt6899_probe(void *pdev)
{
\treturn ufs_mt6899_probe_gate();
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
                         "return ufs_mt6899_probe_gate();",
                         "writel(1, 0); return ufs_mt6899_probe_gate();")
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


    def test_arvore_real_pass(self):
        r = subprocess.run([sys.executable, str(CHECKER), str(ROOT)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
