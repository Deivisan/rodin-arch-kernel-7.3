#!/usr/bin/env python3
"""MT6899 AFE driver skeleton fail-closed: probe only refuses.

NAO-FLASHABLE, HW=0, zero dai-link/DL0/FS19xx.  Mutations are
attempts to arm audio behind the disabled DTS nodes; the
checker must reject every one.  Host compiles prove the guard
returns -ENODEV for every input and the driver parses as C.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = "scripts/check-rodin-audio-afe-driver.py"
DRV = "sound/soc/mediatek/mt6899/mt6899-afe.c"
HDR = "sound/soc/mediatek/mt6899/mt6899-afe.h"
KCFG = "sound/soc/mediatek/Kconfig.mt6899-afe"
MK = "sound/soc/mediatek/Makefile.mt6899-afe"
DTS = "arch/arm64/boot/dts/mediatek"
CFG = "arch/arm64/configs/rodin_defconfig"
FILES = (CHECK, DRV, HDR, KCFG, MK, CFG)


def run_check(root):
    return subprocess.run(
        ["python3", str(root / CHECK), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class AudioAfeDriver(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="audio-afe-drv-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, dst)
        (self.tmp / DTS).mkdir(parents=True)
        for f in (ROOT / DTS).glob("mt6899*.dts*"):
            shutil.copy(f, self.tmp / DTS / f.name)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text, rel)
        p.write_text(text.replace(old, new, 1))

    def assert_rejected(self, why):
        r = run_check(self.tmp)
        self.assertNotEqual(r.returncode, 0, f"{why}: {r.stdout}")
        self.assertIn("FAIL:", r.stderr, why)

    def test_base_real_passa(self):
        r = run_check(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("zero dai-link/DL0/FS19xx", r.stdout)
        self.assertEqual(run_check(self.tmp).returncode, 0)

    def test_gate_flip(self):
        for old, new in (
                (".hw_validated = false", ".hw_validated = true"),
                (".providers_described = false",
                 ".providers_described = true"),
                (".links_allowed = false", ".links_allowed = true"),
                (".amp_allowed = false", ".amp_allowed = true"),
                (".num_links = 0", ".num_links = 1")):
            with self.subTest(old=old):
                orig = (self.tmp / HDR).read_text()
                self.mutate(HDR, old, new)
                self.assert_rejected(old)
                (self.tmp / HDR).write_text(orig)

    def test_mmio_clock_irq_asoc(self):
        for snippet in (
                "\tdevm_ioremap_resource(pdev, NULL);\n",
                "\twritel(1, NULL);\n",
                "\tclk_prepare_enable(NULL);\n",
                "\trequest_irq(701, NULL, 0, \"afe\", NULL);\n",
                "\tsnd_soc_register_component(dev, NULL, NULL, 0);\n",
                "\tsnd_pcm_new(NULL, \"x\", 0, 1, 0, NULL);\n"):
            with self.subTest(snippet=snippet.strip()):
                orig = (self.tmp / DRV).read_text()
                self.mutate(DRV, "\tdata = of_device_get_match_data(dev);",
                            snippet +
                            "\tdata = of_device_get_match_data(dev);")
                self.assert_rejected(snippet)
                (self.tmp / DRV).write_text(orig)

    def test_dai_link_e_forbidden_tokens(self):
        self.mutate(DRV, '.name = "mt6899-afe",',
                    '.name = "mt6899-afe-dai-link-DL0-FS19xx",')
        self.assert_rejected("dai-link/DL0/FS19xx no driver")
        shutil.copy(ROOT / DRV, self.tmp / DRV)
        board = self.tmp / DTS / "mt6899-rodin.dts"
        board.write_text(board.read_text() +
                         '\n&sound { dai-link@0 { reg = <0>; }; };\n')
        self.assert_rejected("dai-link no DTS")

    def test_probe_return_zero_e_guard(self):
        self.mutate(DRV, "return mt6899_afe_probe_guard(data, &dt);",
                    "return 0;")
        self.assert_rejected("probe return 0")
        shutil.copy(ROOT / DRV, self.tmp / DRV)
        self.mutate(HDR, "/* No proven register map or routing: "
                    "still refuse. */\n\treturn -ENODEV;",
                    "return 0;")
        self.assert_rejected("guard final return 0")

    def test_kconfig_makefile_defconfig(self):
        self.mutate(KCFG, "\tdepends on SND_SOC && OF\n",
                    "\tdepends on SND_SOC && OF\n\tdefault m\n")
        self.assert_rejected("Kconfig default m")
        shutil.copy(ROOT / KCFG, self.tmp / KCFG)
        self.mutate(MK, "obj-$(CONFIG_SND_SOC_MT6899_AFE)",
                    "obj-y")
        self.assert_rejected("Makefile obj-y")
        shutil.copy(ROOT / MK, self.tmp / MK)
        cfg = self.tmp / CFG
        cfg.write_text(cfg.read_text() +
                       "CONFIG_SND_SOC_MT6899_AFE=m\n")
        self.assert_rejected("defconfig =m")

    def test_presence_extra_e_compatible_dup(self):
        self.mutate(DRV, 'of_property_present(dev->of_node, "dmas")',
                    'of_property_present(dev->of_node, "dmas") ||\n'
                    '\t\t\tof_property_present(dev->of_node, '
                    '"mediatek,ipic")')
        self.assert_rejected("presence prop extra/ipic")
        shutil.copy(ROOT / DRV, self.tmp / DRV)
        self.mutate(DRV, "{ }", '{ .compatible = '
                    '"mediatek,mt6899-sound" },\n\t{ }')
        self.assert_rejected("compatible duplicado")

    def test_arquivo_ausente(self):
        (self.tmp / HDR).unlink()
        self.assert_rejected("header ausente")

    def test_guard_host_todas_combinacoes(self):
        cc = shutil.which("cc") or shutil.which("gcc")
        self.assertIsNotNone(cc, "cc necessario p/ prova do guard")
        src = self.tmp / "guard_test.c"
        src.write_text(
            '#include <assert.h>\n#include <errno.h>\n#include <stddef.h>\n'
            f'#include "{ROOT / HDR}"\n'
            "int main(void) {\n"
            "  struct mt6899_afe_data d = mt6899_afe_data;\n"
            "  assert(mt6899_afe_probe_guard(NULL, NULL) == -ENODEV);\n"
            "  for (int m = 0; m < 16; m++) {\n"
            "    struct mt6899_afe_dt_presence dt = {\n"
            "      .has_clocks = m & 1, .has_power_domains = m & 2,\n"
            "      .has_dmas = m & 4, .has_pinctrl = m & 8 };\n"
            "    assert(mt6899_afe_probe_guard(&d, &dt) == -ENODEV);\n"
            "    assert(mt6899_afe_probe_guard(NULL, &dt) == -ENODEV);\n"
            "    assert(mt6899_afe_probe_guard(&d, NULL) == -ENODEV);\n"
            "  }\n"
            "  /* Even all gates flipped open: still refuse. */\n"
            "  d.hw_validated = true; d.providers_described = true;\n"
            "  struct mt6899_afe_dt_presence full = {1, 1, 1, 1};\n"
            "  assert(mt6899_afe_probe_guard(&d, &full) == -ENODEV);\n"
            "  d.links_allowed = true; d.amp_allowed = true;\n"
            "  d.num_links = 1;\n"
            "  assert(mt6899_afe_probe_guard(&d, &full) == -ENODEV);\n"
            "  return 0;\n}\n")
        exe = self.tmp / "guard_test"
        r = subprocess.run([cc, "-std=c11", "-Wall", "-Wextra",
                            "-Werror", str(src), "-o", str(exe)],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([str(exe)], capture_output=True,
                           text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_driver_syntax_host_stubs(self):
        cc = shutil.which("cc") or shutil.which("gcc")
        self.assertIsNotNone(cc, "cc necessario p/ syntax do driver")
        stubs = self.tmp / "stubs" / "linux"
        stubs.mkdir(parents=True)
        (stubs / "errno.h").write_text("#pragma once\n#define ENODEV 19\n")
        (stubs / "types.h").write_text("#include <stdbool.h>\n")
        (stubs / "of.h").write_text(
            "#pragma once\n#include <stdbool.h>\n"
            "struct device_node;\n"
            "struct device { struct device_node *of_node; };\n"
            "struct of_device_id { const char *compatible;\n"
            "  const void *data; };\n"
            "static inline bool of_property_present(\n"
            "  const struct device_node *n, const char *p)\n"
            "  { (void)n; (void)p; return false; }\n"
            "static inline const void *of_device_get_match_data(\n"
            "  const struct device *d) { (void)d; return 0; }\n")
        (stubs / "platform_device.h").write_text(
            "#pragma once\n#include <linux/of.h>\n"
            "struct platform_device { struct device dev; };\n"
            "struct device_driver { const char *name;\n"
            "  const struct of_device_id *of_match_table; };\n"
            "struct platform_driver {\n"
            "  int (*probe)(struct platform_device *);\n"
            "  struct device_driver driver; };\n"
            "#define dev_err(dev, fmt, ...) do { } while (0)\n")
        (stubs / "module.h").write_text(
            "#pragma once\n"
            "#define MODULE_DEVICE_TABLE(t, n) "
            "struct __mt_##n { int x; }\n"
            "#define module_platform_driver(d) "
            "struct __md_##d { int x; }\n"
            "#define MODULE_DESCRIPTION(x)\n"
            "#define MODULE_AUTHOR(x)\n"
            "#define MODULE_LICENSE(x)\n")
        r = subprocess.run(
            [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
             "-fsyntax-only", "-D__KERNEL__",
             "-I", str(self.tmp / "stubs"),
             "-I", str((ROOT / DRV).parent), str(ROOT / DRV)],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
