#!/usr/bin/env python3
"""Wifi/BT MT6899 fail-closed: arvore honesta PASS; mutacao FAIL.

noite-0650 lane06: checker movido p/ scripts/check-rodin-wifi-bt.py
(ratchet de orfaos enxerga), DTS real mt6899-connsys.dtsi, mutacoes
copiam so os 6 arquivos lidos (antes copytree da raiz inteira 14x =
hang/orfao). NAO-FLASHABLE, HW=0, authorizes=False sempre.
"""
import importlib.util, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-wifi-bt.py"
spec = importlib.util.spec_from_file_location("check_rodin_wifi_bt", CHECKER)
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
check = mod.check

C_REL = "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.c"
H_REL = "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.h"
KC_REL = "drivers/net/wireless/mediatek/mt6899-wifi-bt/Kconfig"
MK_REL = "drivers/net/wireless/mediatek/mt6899-wifi-bt/Makefile"
DTS_REL = "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi"
CFG_REL = "arch/arm64/configs/rodin-73-wifi-bt.config"
DEF_REL = "arch/arm64/configs/rodin_defconfig"
MINI_REL = "scripts/ci/mini-build.sh"
INJECT_REL = "scripts/ci/inject_mt6899_overlay.py"
SERIES_REL = "patches/rodin/series"
NEEDED = (C_REL, H_REL, KC_REL, MK_REL, DTS_REL, CFG_REL, DEF_REL,
          MINI_REL, INJECT_REL, SERIES_REL)

MUTATIONS = [
    ("wifi-okay", DTS_REL, 'emi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";',
     'emi-max-addr = <0xc0000000>;\n\t\tstatus = "okay";'),
    ("bt-okay", DTS_REL, 'GIC_SPI 441 IRQ_TYPE_LEVEL_HIGH>; /* conn2ap */\n\tstatus = "disabled";',
     'GIC_SPI 441 IRQ_TYPE_LEVEL_HIGH>; /* conn2ap */\n\tstatus = "okay";'),
    ("config-y", CFG_REL, "# CONFIG_MTK_WIFI_BT_MT6899 is not set", "CONFIG_MTK_WIFI_BT_MT6899=y"),
    ("kconfig-default-y", KC_REL, "\tdepends on OF\n", "\tdepends on OF\n\tdefault y\n"),
    ("probe-bind", C_REL, "return -EOPNOTSUPP;", "return 0;"),
    # noite-1109-c3 lane09: early return antes da recusa (passava)
    ("probe-early-return-0", C_REL, "\treturn -EOPNOTSUPP;",
     "\tif (data)\n\t\treturn 0;\n\treturn -EOPNOTSUPP;"),
    ("probe-return-paren-0", C_REL, "\treturn -EOPNOTSUPP;",
     "\tif (data)\n\t\treturn (0);\n\treturn -EOPNOTSUPP;"),
    ("ioremap", C_REL, "return -EOPNOTSUPP;", "ioremap(0x18000000, 0x1000);\n\treturn -EOPNOTSUPP;"),
    ("firmware", C_REL, "return -EOPNOTSUPP;", "request_firmware(NULL, NULL, NULL);\n\treturn -EOPNOTSUPP;"),
    ("irq-drift", C_REL, ".irqs = { 437, 430 }", ".irqs = { 438, 430 }"),
    ("bt-irq-dup", DTS_REL, "GIC_SPI 441", "GIC_SPI 437"),
    ("reg-size-drift", C_REL, '{ "wifi", 0x18000000, 0x700000 }', '{ "wifi", 0x18000000, 0x600000 }'),
    ("bt-reg-drift", DTS_REL, "<0 0x10001000 0 0x1000>;\t/* coninfra cfg ao */",
     "<0 0x10001000 0 0x2000>;\t/* coninfra cfg ao */"),
    ("emi-drift", C_REL, ".emi_size = 0x1400000", ".emi_size = 0x1200000"),
    ("emi-dts-consys", DTS_REL, "emi-size = <0x1400000>;", "emi-size = <0x0c00000>;"),
    ("bt-emi-claim", C_REL, ".emi_size = 0,", ".emi_size = 0x100000,"),
    ("sem-marcador", DTS_REL, "NAO-FLASHABLE", "FLASHABLE"),
    ("bd-addr", C_REL, "MODULE_LICENSE", "static const char *bd_addr;\nMODULE_LICENSE"),
    # noite-1035 lane06: build gate exato (passavam antes)
    ("makefile-obj-y-extra", MK_REL,
     "obj-$(CONFIG_MTK_WIFI_BT_MT6899) += mtk-wifi-bt-mt6899.o\n",
     "obj-$(CONFIG_MTK_WIFI_BT_MT6899) += mtk-wifi-bt-mt6899.o\n"
     "obj-y += mtk-wifi-bt-mt6899.o\n"),
    ("defconfig-y", DEF_REL, "# CONFIG_MTK_WIFI_BT_MT6899 is not set",
     "CONFIG_MTK_WIFI_BT_MT6899=y"),
    ("kconfig-select", KC_REL, "\tdepends on OF\n",
     "\tdepends on OF\n\tselect MTK_WIFI_BT_MT6899\n"),
    # lane19: guard/objeto/primario/pins (passavam antes)
    ("guard-removido", C_REL, "of_device_is_available(np)",
     "of_device_is_available(NULL)"),
    ("objeto-ausente", MINI_REL,
     "\tdrivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.o\n",
     ""),
    ("primario-fora-series", SERIES_REL,
     "0133-net-wireless-mediatek-add-MT6899-wifi-bt-skeleton.patch\n", ""),
    ("guard-fora-series", SERIES_REL,
     "0136-net-wireless-mediatek-mt6899-wifi-bt-firmware-wmt-guard.patch\n",
     ""),
    ("cfg80211-y", DEF_REL, "# CONFIG_CFG80211 is not set",
     "CONFIG_CFG80211=y"),
    ("kconfig-depends-drop", KC_REL,
     "\tdepends on ARCH_MEDIATEK || COMPILE_TEST\n", ""),
    # lanes-1149 lane05: guardas runtime do probe (IRQ/reg-names/EMI)
    ("sem-guarda-irq-count", C_REL,
     "of_irq_count(np) != ARRAY_SIZE(data->irqs)",
     "of_irq_count(np) < 0"),
    ("sem-guarda-irq-defer", C_REL, "virq == -EPROBE_DEFER",
     "virq == -EAGAIN"),
    ("sem-guarda-irq-hwirq", C_REL,
     "irqd_to_hwirq(irq_data) != data->irqs[i] + 32",
     "irqd_to_hwirq(irq_data) < 0"),
    ("sem-guarda-reg-names", C_REL,
     "strcmp(res->name, data->regs[i].name)",
     "res->name == data->regs[i].name"),
    ("sem-guarda-emi-addr", C_REL,
     'of_property_read_u32(np, "emi-addr", &val)',
     'of_property_read_u32(np, "emi-size", &val)'),
    ("sem-guarda-bt-emi", C_REL, 'of_property_present(np, "emi-size")',
     'of_property_present(np, "emi-addr-x")'),
    # caca-fix-1302: bypasses caca-1253 (passavam no checker velho)
    ("makefile-eval-obj-y", MK_REL,
     "obj-$(CONFIG_MTK_WIFI_BT_MT6899) += mtk-wifi-bt-mt6899.o\n",
     "obj-$(CONFIG_MTK_WIFI_BT_MT6899) += mtk-wifi-bt-mt6899.o\n"
     "$(eval obj-y += mtk-wifi-bt-mt6899.o)\n"),
    ("guarda-irq-invertida", C_REL,
     "if (of_irq_count(np) != ARRAY_SIZE(data->irqs))",
     "if (!(of_irq_count(np) != ARRAY_SIZE(data->irqs)))"),
    ("guarda-regnames-invertida", C_REL,
     "strcmp(res->name, data->regs[i].name) ||",
     "!strcmp(res->name, data->regs[i].name) ||"),
    ("api-proibida-alternativa", C_REL, "\treturn -EOPNOTSUPP;",
     "\tof_iomap(np, 0);\n"
     "\tdevm_request_threaded_irq(&pdev->dev, 1, NULL, NULL, 0, "
     "\"x\", NULL);\n\twiphy_register(NULL);\n\treturn -EOPNOTSUPP;"),
    ("dts-delete-property-status", DTS_REL,
     'status = "disabled";\n};\n',
     'status = "disabled";\n};\n'
     "&wifi { /delete-property/ status; };\n"
     "&bt { /delete-property/ status; };\n"),
    ("dts-emi-addr-nao-zero", DTS_REL,
     "\t\temi-addr = <0>;\n\t\temi-size = <0x1400000>;",
     "\t\temi-addr = <0x80000000>;\n\t\temi-size = <0x1400000>;"),
    ("dts-reg-names-drift", DTS_REL,
     'reg-names = "wifi";', 'reg-names = "wifx";'),
    ("dts-compatible-drift", DTS_REL,
     'compatible = "mediatek,wifi";',
     'compatible = "mediatek,wifi-x";'),
    ("kconfig-def-tristate-y", KC_REL,
     '\ttristate "MediaTek', '\tdef_tristate y\n\ttristate "MediaTek'),
    ("kconfig-source", KC_REL, "config MTK_WIFI_BT_MT6899",
     'source "drivers/net/wireless/mediatek/mt6899-wifi-bt/'
     'Kconfig.evil"\nconfig MTK_WIFI_BT_MT6899'),
    ("module-init-extra", C_REL, "MODULE_LICENSE",
     "static int __init evil_init(void) { return 0; }\n"
     "module_init(evil_init);\nMODULE_LICENSE"),
    ("troca-module-platform-driver", C_REL,
     "module_platform_driver(mtk_wifi_bt_mt6899_driver);",
     "static int __init evil_init(void) { return 0; }\n"
     "module_init(evil_init);"),
    ("guarda-emi-morta", C_REL,
     'if (of_property_read_u32(np, "emi-addr", &val) || val)',
     'if (0 && of_property_read_u32(np, "emi-addr", &val))'),
    ("firmware-path-errado", C_REL, "MODULE_DESCRIPTION",
     'static const char *fw_path = "mediatek/mt6899/WRONG.bin";\n'
     "MODULE_DESCRIPTION"),
    ("dts-irq-type-edge", DTS_REL,
     "GIC_SPI 437 IRQ_TYPE_LEVEL_HIGH",
     "GIC_SPI 437 IRQ_TYPE_EDGE_RISING"),
    ("probe-renomeado", C_REL,
     "mtk_wifi_bt_mt6899_probe", "mtk_wifi_bt_mt6899_probe_x"),
    # lane2-2246: forma exata wifi (allowlist fechada); passavam
    ("wifi-clocks-power-resets", DTS_REL,
     '\t\temi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";',
     '\t\temi-max-addr = <0xc0000000>;\n\t\tclocks = <&topckgen 1>;\n'
     '\t\tpower-domains = <&scpsys 1>;\n\t\tresets = <&topckgen 2>;\n'
     '\t\tstatus = "disabled";'),
    ("wifi-flavor-bin-apos-status", DTS_REL,
     '\t\temi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";',
     '\t\temi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";\n'
     '\t\tmediatek,flavor-bin = "dx3";'),
    ("wifi-filho-extra", DTS_REL,
     '\t\temi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";',
     '\t\temi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";\n'
     '\t\textra {\n\t\t\tcompatible = "mediatek,wifi";\n'
     '\t\t\tstatus = "disabled";\n\t\t};'),
    ("wifi-prop-generica-bool-dup-compat", DTS_REL,
     '\t\temi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";',
     '\t\temi-max-addr = <0xc0000000>;\n\t\tstatus = "disabled";\n'
     '\t\tfoo = <1>;\n\t\tmediatek,wifi-enabled;\n'
     '\t\tcompatible = "mediatek,evil";'),
    ("includes-fora-whitelist", C_REL, "#include <linux/err.h>",
     "#include <linux/err.h>\n#include <linux/interrupt.h>\n"
     "#include <linux/of_address.h>\n#include <net/cfg80211.h>"),
]

# Drift conjunto C+DTS: igualdade cruzada sozinha nao pega, golden pega.
MUTATIONS_MULTI = [
    ("irq-trocada-c-e-dts", [(C_REL, ".irqs = { 437, 430 }",
                              ".irqs = { 438, 430 }"),
                             (DTS_REL, "GIC_SPI 437", "GIC_SPI 438")]),
    ("emi-size-c-e-dts", [(C_REL, ".emi_size = 0x1400000",
                           ".emi_size = 0x1000000"),
                          (DTS_REL, "emi-size = <0x1400000>;",
                           "emi-size = <0x1000000>;")]),
]

class WifiBt(unittest.TestCase):
    def test_honesto_pass(self):
        self.assertEqual(check(ROOT), [])

    def test_cli_pass(self):
        r = subprocess.run([sys.executable, "-B", str(CHECKER), str(ROOT)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS_OFFLINE", r.stdout)
        self.assertIn("hw=0", r.stdout)
        self.assertIn("authorizes=False", r.stdout)

    def test_mutacoes_todas_falham(self):
        for name, rel, old, new in MUTATIONS:
            with tempfile.TemporaryDirectory() as td:
                tree = Path(td)
                for need in NEEDED:
                    dst = tree / need
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / need, dst)
                p = tree / rel
                txt = p.read_text()
                self.assertIn(old, txt, f"{name}: ancora ausente")
                p.write_text(txt.replace(old, new, 1))
                self.assertTrue(check(tree), f"mutacao nao detectada: {name}")

    def test_mutacoes_multi_todas_falham(self):
        for name, edits in MUTATIONS_MULTI:
            with tempfile.TemporaryDirectory() as td:
                tree = Path(td)
                for need in NEEDED:
                    dst = tree / need
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / need, dst)
                for rel, old, new in edits:
                    p = tree / rel
                    txt = p.read_text()
                    self.assertIn(old, txt, f"{name}: ancora ausente")
                    p.write_text(txt.replace(old, new, 1))
                self.assertTrue(check(tree), f"mutacao nao detectada: {name}")

    def test_arvore_ausente_falha(self):
        self.assertTrue(check(Path("/nonexistent-wifi-bt")))

if __name__ == "__main__":
    unittest.main()
