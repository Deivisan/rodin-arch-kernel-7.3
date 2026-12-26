#!/usr/bin/env python3
import pathlib, re, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
C = (ROOT / "drivers/remoteproc/mtk_scp_mt6899.c").read_text()
H = (ROOT / "drivers/remoteproc/mtk_scp_mt6899.h").read_text()

def define(name):
    m = re.search(rf"#define {name}\s+(0x[0-9a-fA-F]+|\d+)U", H)
    assert m, name
    return int(m.group(1), 0)

class ScpMt6899(unittest.TestCase):
    def test_vendor_values(self):
        self.assertEqual(define("MT6899_SCP_IRQ_FIRST"), 835)
        self.assertEqual(define("MT6899_SCP_IRQ_LAST"), 841)
        self.assertEqual(define("MT6899_SCP_NUM_IRQS"), 7)
        self.assertEqual(define("MT6899_SCP_NUM_MBOX"), 5)
        self.assertEqual(define("MT6899_SCP_CORE_NUMS"), 1)
        self.assertLessEqual(define("MT6899_SCP_FW_SRAM_SIZE"),
                             define("MT6899_SCP_SRAM_SIZE"))

    def test_fail_closed(self):
        self.assertIn("-ENODEV", C)
        self.assertIn(".host_to_scp_reg = 0", C)
        self.assertIn(".ipi_buf_offset = 0", C)
        code = "\n".join(l for l in C.splitlines()
                         if not l.strip().startswith("*"))
        for bad in ("writel", "ioremap", "request_firmware", "scp_ipi"):
            self.assertNotIn(bad, code)

    def test_checker_negative(self):
        with tempfile.TemporaryDirectory() as td:
            import shutil
            dst = pathlib.Path(td)
            shutil.copytree(ROOT / "drivers", dst / "drivers")
            shutil.copytree(ROOT / "arch", dst / "arch")
            shutil.copytree(ROOT / "scripts", dst / "scripts")
            ok = subprocess.run(["sh", str(dst / "scripts/check-scp-mt6899.sh"), str(dst)])
            self.assertEqual(ok.returncode, 0)
            p = dst / "drivers/remoteproc/mtk_scp_mt6899.c"
            p.write_text(p.read_text() + "\nstatic void x(void){ writel(1, 0); }\n")
            bad = subprocess.run(["sh", str(dst / "scripts/check-scp-mt6899.sh"), str(dst)])
            self.assertNotEqual(bad.returncode, 0)

if __name__ == "__main__":
    unittest.main()
