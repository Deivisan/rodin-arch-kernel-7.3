#!/usr/bin/env python3
"""Testes + mutacao: arvore honesta PASS; cada mutacao deve FAIL."""
import shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TREE = ROOT / "tree" if (ROOT / "tree").is_dir() else ROOT
sys.path.insert(0, str(ROOT))
try:
    from checker import check
except ImportError:
    import importlib.util
    spec = importlib.util.spec_from_file_location("wbc", ROOT / "wifi-bt-checker.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    check = mod.check

C_REL = "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.c"
DTS_REL = "arch/arm64/boot/dts/mediatek/mt6899-wifi-bt.dtsi"
CFG_REL = "arch/arm64/configs/rodin-73-wifi-bt.config"
KC_REL = "drivers/net/wireless/mediatek/mt6899-wifi-bt/Kconfig"

MUTATIONS = [
    ("dts-okay", DTS_REL, 'status = "disabled";\n};\n\nbt:', 'status = "okay";\n};\n\nbt:'),
    ("config-y", CFG_REL, "# CONFIG_MTK_WIFI_BT_MT6899 is not set", "CONFIG_MTK_WIFI_BT_MT6899=y"),
    ("kconfig-default-y", KC_REL, "\tdepends on OF\n", "\tdepends on OF\n\tdefault y\n"),
    ("probe-bind", C_REL, "return -EOPNOTSUPP;", "return 0;"),
    ("ioremap", C_REL, "return -EOPNOTSUPP;", "ioremap(0x18000000, 0x1000);\n\treturn -EOPNOTSUPP;"),
    ("firmware", C_REL, "return -EOPNOTSUPP;", "request_firmware(NULL, NULL, NULL);\n\treturn -EOPNOTSUPP;"),
    ("irq-drift", C_REL, ".irqs = { 437, 430 }", ".irqs = { 438, 430 }"),
    ("bt-irq-dup", DTS_REL, "GIC_SPI 441", "GIC_SPI 437"),
    ("reg-size-drift", C_REL, '{ "wifi", 0x18000000, 0x700000 }', '{ "wifi", 0x18000000, 0x600000 }'),
    ("bt-reg-drop", DTS_REL, "	      <0 0x10001000 0 0x1000>;\n", "	      <0 0x10001000 0 0x2000>;\n"),
    ("emi-drift", C_REL, ".emi_size = 0x1400000", ".emi_size = 0x1200000"),
    ("bt-emi-claim", C_REL, ".emi_size = 0,", ".emi_size = 0x100000,"),
    ("sem-marcador", DTS_REL, "NAO-FLASHABLE", "FLASHABLE"),
    ("bd-addr", C_REL, "MODULE_LICENSE", "static const char *bd_addr;\nMODULE_LICENSE"),
]

class WifiBt(unittest.TestCase):
    def test_honesto_pass(self):
        self.assertEqual(check(TREE), [])

    def test_cli_pass(self):
        chk = ROOT / "checker.py" if (ROOT / "checker.py").exists() else ROOT / "wifi-bt-checker.py"
        r = subprocess.run([sys.executable, str(chk), str(TREE)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("PASS_OFFLINE", r.stdout)
        self.assertIn("hw=0", r.stdout)

    def test_mutacoes_todas_falham(self):
        for name, rel, old, new in MUTATIONS:
            with tempfile.TemporaryDirectory() as td:
                tree = Path(td) / "tree"
                shutil.copytree(TREE, tree, ignore=shutil.ignore_patterns(
                    "tests", "checker.py", "wifi-bt-checker.py", "__pycache__"))
                p = tree / rel
                txt = p.read_text()
                self.assertIn(old, txt, f"{name}: ancora ausente")
                p.write_text(txt.replace(old, new, 1))
                self.assertTrue(check(tree), f"mutacao nao detectada: {name}")

    def test_arvore_ausente_falha(self):
        self.assertTrue(check(Path("/nonexistent-wifi-bt")))

if __name__ == "__main__":
    unittest.main()
