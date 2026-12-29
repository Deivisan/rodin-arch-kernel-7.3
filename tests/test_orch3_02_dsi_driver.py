#!/usr/bin/env python3
"""Lane orch3-2 DSI: contrato/fail-closed do staging vs patches 0119-0122.

Leitura apenas da worktree compartilhada; staging e a copia path-final
nesta lane. Sem push/merge/flash. Rodar: python3 este arquivo.
"""
import os
import pathlib
import re
import subprocess
import sys
import tempfile

LANE = pathlib.Path(__file__).resolve().parents[1]
SRC = pathlib.Path(os.environ.get(
    "ORCH3_SRC", LANE))
DRV = LANE / "drivers/gpu/drm/mediatek"
C = (DRV / "mtk_dsi_mt6899.c").read_text()
H = (DRV / "mtk_dsi_mt6899.h").read_text()
K = (DRV / "Kconfig.mt6899-dsi").read_text()
FAIL = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAIL.append(name)


def patch(n):
    hits = sorted((SRC / "patches/rodin").glob(f"0{n}-*.patch"))
    assert len(hits) == 1, (n, hits)
    return hits[0].read_text()


p119, p120, p121, p122 = (patch(n) for n in (119, 120, 121, 122))
dts = (SRC / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts").read_text()
dphy = (SRC / "arch/arm64/boot/dts/mediatek/mt6899-mipi-dphy.dtsi").read_text()

# Contrato 0121 <-> driver: compatible/reg/irq/clock-names/phy-names
check("compatible 0121+DTS+driver",
      '"mediatek,mt6899-dsi"' in p121 and '"mediatek,mt6899-dsi"' in dts
      and '"mediatek,mt6899-dsi"' in C)
check("reg base+size 0121/DTS", "0x1420a000 0x0 0x1000" in p121
      and "0x1420a000 0 0x1000" in dts)
check("driver valida base E size (bug original: so size)",
      "res->start != MT6899_DSI_REG_BASE" in C
      and "#define MT6899_DSI_REG_BASE\t\t0x1420a000" in H
      and "resource_size(res) != MT6899_DSI_REG_SIZE" in C)
check("dev_err nao dereferencia res (pode ser NULL)",
      "&res->start" not in C)
check("irq 488 em 0121 e DTS", "interrupts = <0 488 4>" in p121
      and "GIC_SPI 488" in dts)
check("irq<=0 recusado", "dsi->irq <= 0" in C and "-ENXIO" in C)
for name in ("engine", "digital", "hs"):
    check(f"clock {name}: 0121 clock-names + devm_clk_get nao-opcional",
          f'"{name}"' in p121 and f'devm_clk_get(dev, "{name}")' in C
          and f'devm_clk_get_optional(dev, "{name}")' not in C)
check("phy dphy: 0121 phy-names + devm_phy_get nao-opcional",
      'phy-names = "dphy"' in p121 and 'devm_phy_get(dev, "dphy")' in C
      and "devm_phy_optional_get" not in C)
check("providers 0119/0121 disabled (defer/fail esperado)",
      "dispsys1_config_clk" in p119 and 'status = "disabled"' in p119
      and "dsiphy0" in p121)
check("pipeline 0120 disabled, gate 0122 sem flip",
      p120.count('status = "disabled"') >= 3 and "BLOQUEADO" in p122)
check("DTS consolidado dsi0 disabled, sem clocks/phys (so comentario)",
      bool(re.search(r"dsi0: dsi@1420a000 \{[^}]*status = \"disabled\"",
                     dts, re.S)))

# Fail-closed: probe sempre recusa; zero escrita/clock/PHY/IRQ/regulator
check("probe termina -ENODEV apos validar", C.rstrip().endswith(
      'MODULE_LICENSE("GPL");') and "return -ENODEV;" in C)
for bad in ("writel", "writeb", "writew", "ioremap", "clk_prepare",
            "clk_enable", "clk_set_rate", "phy_init", "phy_power_on",
            "phy_configure", "regulator_", "gpio", "request_irq",
            "devm_request", "pm_runtime", "reset_control",
            "mipi_dsi_", "EXPORT_SYMBOL"):
    check(f"zero {bad}", bad not in C)
check("sem select DRM_MIPI_DSI sem uso", "select DRM_MIPI_DSI" not in K)
check("data file-local (zero consumidor na arvore)",
      "static const struct mtk_dsi_mt6899_data" in C
      and "extern const struct mtk_dsi_mt6899_data" not in H)

# Offsets vendor dentro do bloco 0x1000, alinhados a 4
offs = {m.group(1): int(m.group(2), 16) for m in re.finditer(
    r"#define (MT6899_DSI_REG_\w+)\s+(0x[0-9a-f]+)", H)}
check("offsets presentes", len(offs) == 9)
for name, val in offs.items():
    if name.endswith(("_BASE", "_SIZE")):
        continue
    check(f"{name}=0x{val:x} alinhado e no bloco",
          val % 4 == 0 and val + 4 <= offs["MT6899_DSI_REG_SIZE"])
check("static_assert de bounds", C.count("static_assert(") >= 2)

# Gap conhecido (documentado, nao corrigido nesta lane): labels divergem
check("GAP label dsiphy0(0121) != mipi_tx_config0(consolidado)",
      "dsiphy0" in p121 and "mipi_tx_config0:" in dphy
      and "dsiphy0:" not in dphy)
check("GAP compatible dphy divergente 0121 vs consolidado",
      "mediatek,mt6899-mipi-dphy" in p121
      and "mediatek,mt6899-mipi-tx" in dphy)
check("GAP cpu-num citado no header, ausente DTS/patches/driver",
      "cpu-num" in H and "cpu-num" not in dts and "cpu-num" not in p121)

# Stub-compile (sintaxe/tipos) do .c do staging, sem arvore de kernel
STUBS = {
    "linux/types.h": "#pragma once\n#include <stdbool.h>\n"
                     "#include <stdint.h>\ntypedef uint32_t u32;\n",
    "linux/build_bug.h": "#pragma once\n#define static_assert _Static_assert\n",
    "linux/clk.h": "#pragma once\nstruct clk; struct device;\n"
                   "struct clk *devm_clk_get(struct device *, const char *);\n",
    "linux/err.h": "#pragma once\n#include <stdint.h>\n"
                   "#define IS_ERR(p) ((uintptr_t)(p) > (uintptr_t)-4096)\n"
                   "#define PTR_ERR(p) ((long)(uintptr_t)(p))\n",
    "linux/ioport.h": "#pragma once\n#include <stdint.h>\n"
                      "struct resource { uint64_t start, end; };\n"
                      "#define IORESOURCE_MEM 0x200\n"
                      "static inline uint64_t resource_size("
                      "const struct resource *r)"
                      "{ return r->end - r->start + 1; }\n",
    "linux/module.h": "#pragma once\n#define MODULE_DEVICE_TABLE(a,b)\n"
                      "#define module_platform_driver(d)\n"
                      "#define MODULE_DESCRIPTION(x)\n"
                      "#define MODULE_LICENSE(x)\n",
    "linux/of.h": "#pragma once\n#include <stdbool.h>\n"
                  "#include \"types.h\"\nstruct device;\n"
                  "struct device_node { int x; };\n"
                  "struct of_device_id { const char *compatible;"
                  " const void *data; };\n"
                  "const void *of_device_get_match_data("
                  "const struct device *);\n"
                  "#define for_each_child_of_node(parent, child) "
                  "for ((child) = (parent) ? (struct device_node *)0 "
                  ": (struct device_node *)0; (child); "
                  "(child) = (struct device_node *)0)\n"
                  "bool of_node_name_eq(const struct device_node *,"
                  " const char *);\n"
                  "bool of_device_is_compatible("
                  "const struct device_node *, const char *);\n"
                  "bool of_device_is_available("
                  "const struct device_node *);\n"
                  "int of_property_read_u32(const struct device_node *,"
                  " const char *, u32 *);\n"
                  "void of_node_put(struct device_node *);\n",
    "linux/string.h": "#pragma once\n#include <string.h>\n",
    "linux/phy/phy.h": "#pragma once\nstruct phy; struct device;\n"
                       "struct phy *devm_phy_get(struct device *,"
                       " const char *);\n",
    "linux/platform_device.h":
        "#pragma once\n#include <stddef.h>\n#include <errno.h>\n"
        "struct device_node;\n"
        "struct device { struct device_node *of_node; };\n"
        "struct device_driver { const char *name;"
        " const struct of_device_id *of_match_table; };\n"
        "struct platform_device { struct device dev; };\n"
        "struct platform_driver { int (*probe)(struct platform_device *);"
        " struct device_driver driver; };\n"
        "#define GFP_KERNEL 0\n"
        "void *devm_kzalloc(struct device *, size_t, int);\n"
        "struct resource *platform_get_resource("
        "struct platform_device *, unsigned int, unsigned int);\n"
        "int platform_get_irq(struct platform_device *, unsigned int);\n"
        "int platform_irq_count(struct platform_device *);\n"
        "#define dev_err(dev, fmt, ...) do { } while (0)\n",
}
with tempfile.TemporaryDirectory() as td:
    td = pathlib.Path(td)
    for rel, body in STUBS.items():
        p = td / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    r = subprocess.run(
        ["gcc", "-fsyntax-only", "-std=gnu11", "-Wall", "-Wextra",
         "-Werror", f"-I{td}", f"-I{DRV}", str(DRV / "mtk_dsi_mt6899.c")],
        capture_output=True, text=True, timeout=60)
    check("stub-compile gcc -Wall -Wextra -Werror", r.returncode == 0)
    if r.returncode:
        print(r.stdout, r.stderr)

print(f"\n{len(FAIL)} FAIL" if FAIL else "\nALL PASS")
sys.exit(1 if FAIL else 0)
