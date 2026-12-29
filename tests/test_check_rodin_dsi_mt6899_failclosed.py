#!/usr/bin/env python3
"""Teste + mutacao da lane Onda2/3 display/DSI (rodin 7.3).

Prova na VM, sem build de kernel/HW/flash:
 1. checker PASS na arvore limpa (com DTS/defconfig sinteticos disabled);
 2. cada mutacao (flip DTS, CONFIG=y/m, writel, remover validacao,
    offset fora do bloco, bubble_rate) faz o checker FAIL;
 3. validador C real compilado em userspace aceita a tupla vendor e
    rejeita mutacao de cada campo;
 4. stub-compile do .c inteiro (sintaxe/tipos/static_asserts).
Rodar: python3 tests/test_check_rodin_dsi_mt6899_failclosed.py
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-dsi-mt6899-failclosed.py"
FAIL = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" {extra}" if extra else ""))
    if not cond:
        FAIL.append(name)


def make_tree(dst):
    shutil.copytree(ROOT / "drivers", dst / "drivers",
                    copy_function=shutil.copyfile)
    dts = dst / "arch/arm64/boot/dts/mediatek"
    dts.mkdir(parents=True)
    (dts / "mt6899-rodin.dts").write_text(
        '/ { soc { dsi0: dsi@1420a000 {\n'
        '\tcompatible = "mediatek,mt6899-dsi";\n'
        '\tstatus = "disabled";\n\t\t}; }; };\n')
    cfg = dst / "arch/arm64/configs"
    cfg.mkdir(parents=True)
    for n in ("rodin_defconfig", "rodin-73-display-touch.config"):
        (cfg / n).write_text(
            "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set\n")


def run_checker(root):
    return subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                          capture_output=True, text=True).returncode


# --- Mutacoes em memoria (sempre rodam, mesmo sem tmp gravavel) ---
sys.path.insert(0, str(ROOT / "scripts"))
import importlib.util
_spec = importlib.util.spec_from_file_location("chk", CHECKER)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)
_drv = ROOT / "drivers/gpu/drm/mediatek"
_c, _h = (_drv / "mtk_dsi_mt6899.c").read_text(), (_drv / "mtk_dsi_mt6899.h").read_text()
_dts = 'dsi0: dsi@1420a000 {\n\tstatus = "disabled";\n\t\t};\n'
_cfg = {"rodin_defconfig": "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set\n"}
check("memoria: limpo PASS", chk.check_texts(_c, _h, _dts, _cfg) == [])
# Noite-1050 lane04: retorno final do probe e o ultimo -ENODEV;
# trocar so ele p/ return 0 bindava o esqueleto e passava.
_i = _c.rfind("return -ENODEV;")
_probe_bind = _c[:_i] + "return 0;" + _c[_i + len("return -ENODEV;"):]
for _name, _args in [
    ("flip DTS", (_c, _h, _dts.replace("disabled", "okay"), _cfg)),
    ("CONFIG=y", (_c, _h, _dts, {"x": "CONFIG_DRM_MEDIATEK_DSI_MT6899=y\n"})),
    ("writel", (_c.replace("return -ENODEV;", "writel(1,0);\n\treturn -ENODEV;", 1), _h, _dts, _cfg)),
    ("sem validacao", (_c.replace("mtk_dsi_mt6899_data_valid(dsi->data)", "true"), _h, _dts, _cfg)),
    ("offset fora bloco", (_c, _h.replace("0xd00", "0x1000"), _dts, _cfg)),
    ("bubble alterado", (_c, _h.replace("d->bubble_rate != 115", "d->bubble_rate != 116"), _dts, _cfg)),
    ("clock opcional", (_c.replace('devm_clk_get(dev, "hs")', 'devm_clk_get_optional(dev, "hs")'), _h, _dts, _cfg)),
    ("validacao depois do clock", (_c.replace(
        "mtk_dsi_mt6899_data_valid(dsi->data)", "true").replace(
        'devm_clk_get(dev, "engine")',
        'devm_clk_get(dev, "engine"); mtk_dsi_mt6899_data_valid(dsi->data)'), _h, _dts, _cfg)),
    ("probe final return 0 (bind esqueleto)", (_probe_bind, _h, _dts, _cfg)),
    ("validacao so em comentario", (
        "/* mtk_dsi_mt6899_data_valid(dsi->data) */\n" + _c.replace(
            "mtk_dsi_mt6899_data_valid(dsi->data)", "true"), _h, _dts, _cfg)),
    ("clock engine so em comentario", (
        _c.replace('devm_clk_get(dev, "engine")',
                   'devm_clk_get(dev, "eng")')
        + '\n/* devm_clk_get(dev, "engine") */\n', _h, _dts, _cfg)),
    ("buffer_unit 320 (prefixo 32)", (
        _c, _h.replace("d->buffer_unit != 32", "d->buffer_unit != 320"),
        _dts, _cfg)),
    ("bubble 1150 (prefixo 115)", (
        _c, _h.replace("d->bubble_rate != 115", "d->bubble_rate != 1150"),
        _dts, _cfg)),
]:
    check(f"memoria mutacao FAIL: {_name}", chk.check_texts(*_args) != [])

# Stub-compile via stdin (sem escrever arquivo): .c inteiro + validador.
_stub = (
    "#define static_assert _Static_assert\n"
    "typedef unsigned int u32; struct clk; struct phy; struct device;\n")
# (compilacao completa com stubs fica na parte com tmp abaixo)

try:
    (ROOT / ".tmp-test").mkdir(exist_ok=True)
    _probe = ROOT / ".tmp-test" / ".probe"
    _probe.write_text("x")
    _probe.unlink()
    _fs_ok = True
except OSError as _e:
    _fs_ok = False
    print(f"SKIP parte com tmp (fs nao gravavel nesta VM: {_e}); "
          "mutacoes em memoria acima sao a prova local")

if _fs_ok:
  with tempfile.TemporaryDirectory(dir=ROOT / ".tmp-test") as td:
    td = pathlib.Path(td)
    clean = td / "clean"
    make_tree(clean)
    check("checker PASS arvore limpa", run_checker(clean) == 0)

    mutations = [
        ("flip DTS disabled->okay", "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
         'status = "disabled"', 'status = "okay"'),
        ("CONFIG DSI =y", "arch/arm64/configs/rodin_defconfig",
         "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set",
         "CONFIG_DRM_MEDIATEK_DSI_MT6899=y"),
        ("CONFIG DSI =m fragmento", "arch/arm64/configs/rodin-73-display-touch.config",
         "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set",
         "CONFIG_DRM_MEDIATEK_DSI_MT6899=m"),
        ("writel no driver", "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c",
         "return -ENODEV;\n}\n\nstatic const struct of_device_id",
         "writel(1, NULL);\n\treturn -ENODEV;\n}\n\nstatic const struct of_device_id"),
        ("clk_enable no driver", "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c",
         "return -ENODEV;\n}\n\nstatic const struct of_device_id",
         "clk_enable(dsi->engine_clk);\n\treturn -ENODEV;\n}\n\nstatic const struct of_device_id"),
        ("remover validacao driver_data", "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c",
         "mtk_dsi_mt6899_data_valid(dsi->data)", "true"),
        ("offset CMDQ0 fora do bloco", "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.h",
         "#define MT6899_DSI_REG_CMDQ0\t\t0xd00",
         "#define MT6899_DSI_REG_CMDQ0\t\t0x1000"),
        ("bubble_rate vendor alterado", "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.h",
         "d->bubble_rate != 115", "d->bubble_rate != 116"),
        ("clock opcional (fail-open)", "drivers/gpu/drm/mediatek/mtk_dsi_mt6899.c",
         'devm_clk_get(dev, "hs")', 'devm_clk_get_optional(dev, "hs")'),
    ]
    for i, (name, rel, old, new) in enumerate(mutations):
        tree = td / f"mut{i}"
        make_tree(tree)
        p = tree / rel
        txt = p.read_text()
        assert old in txt, (name, rel)
        p.write_text(txt.replace(old, new, 1))
        check(f"mutacao FAIL: {name}", run_checker(tree) != 0)

    # --- Validador C real em userspace + mutacao por campo ---
    inc = td / "inc/linux"
    inc.mkdir(parents=True)
    (inc / "types.h").write_text(
        "#pragma once\n#include <stdbool.h>\n#include <stdint.h>\n"
        "typedef uint32_t u32;\n")
    unit = td / "unit.c"
    unit.write_text(r'''
#include <stdio.h>
#include <string.h>
#include "mtk_dsi_mt6899.h"
static struct mtk_dsi_mt6899_data good = {
    .reg_cmdq0_ofs = MT6899_DSI_REG_CMDQ0,
    .reg_cmdq1_ofs = MT6899_DSI_REG_CMDQ1,
    .reg_vm_cmd_con_ofs = MT6899_DSI_REG_VM_CMD_CON,
    .reg_vm_cmd_data_ofs = { MT6899_DSI_REG_VM_CMD_DATA0,
        MT6899_DSI_REG_VM_CMD_DATA10, MT6899_DSI_REG_VM_CMD_DATA20,
        MT6899_DSI_REG_VM_CMD_DATA30 },
    .dsi_buffer = true, .smi_dbg_disable = true,
    .support_shadow = false, .need_bypass_shadow = false,
    .need_wait_fifo = false, .require_phy_reset = true,
    .buffer_unit = 32, .sram_unit = 32,
    .urgent_lo_fifo_us = 14, .urgent_hi_fifo_us = 15,
    .max_vfp = 0x7ffe, .bubble_rate = 115,
};
static int fails;
#define REJECT(name, expr) do { struct mtk_dsi_mt6899_data d = good; \
    expr; if (mtk_dsi_mt6899_data_valid(&d)) { \
    printf("FAIL aceitou %s\n", name); fails++; } \
    else printf("PASS rejeita %s\n", name); } while (0)
int main(void) {
    if (!mtk_dsi_mt6899_data_valid(&good)) { puts("FAIL vendor"); fails++; }
    else puts("PASS aceita tupla vendor");
    if (mtk_dsi_mt6899_data_valid(NULL)) { puts("FAIL NULL"); fails++; }
    else puts("PASS rejeita NULL");
    REJECT("cmdq0 desalinhado", d.reg_cmdq0_ofs = 0xd01);
    REJECT("cmdq1 stride", d.reg_cmdq1_ofs = 0xd08);
    REJECT("vm_con", d.reg_vm_cmd_con_ofs = 0x204);
    REJECT("vm_data stride", d.reg_vm_cmd_data_ofs[2] = 0x22c);
    REJECT("vm_data fora bloco", d.reg_vm_cmd_data_ofs[3] = 0x1000);
    REJECT("dsi_buffer off", d.dsi_buffer = false);
    REJECT("shadow on", d.support_shadow = true);
    REJECT("phy_reset off", d.require_phy_reset = false);
    REJECT("buffer_unit 0", d.buffer_unit = 0);
    REJECT("sram_unit 33", d.sram_unit = 33);
    REJECT("urgent swap", d.urgent_lo_fifo_us = 15);
    REJECT("max_vfp 0", d.max_vfp = 0);
    REJECT("bubble 0", d.bubble_rate = 0);
    return fails;
}
''')
    drv = ROOT / "drivers/gpu/drm/mediatek"
    r = subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        f"-I{td/'inc'}", f"-I{drv}", str(unit),
                        "-o", str(td / "unit")],
                       capture_output=True, text=True)
    check("unit compile validador", r.returncode == 0, r.stderr[:400])
    if r.returncode == 0:
        r = subprocess.run([str(td / "unit")], capture_output=True, text=True)
        print(r.stdout, end="")
        check("unit validador vendor+14 mutacoes", r.returncode == 0)

    # --- Stub-compile do .c inteiro ---
    stubs = {
        "build_bug.h": "#pragma once\n#define static_assert _Static_assert\n",
        "clk.h": "#pragma once\nstruct clk; struct device;\n"
                 "struct clk *devm_clk_get(struct device *, const char *);\n",
        "err.h": "#pragma once\n#include <stdint.h>\n"
                 "#define IS_ERR(p) ((uintptr_t)(p) > (uintptr_t)-4096)\n"
                 "#define PTR_ERR(p) ((long)(uintptr_t)(p))\n",
        "ioport.h": "#pragma once\n#include <stdint.h>\n"
                    "struct resource { uint64_t start, end; };\n"
                    "#define IORESOURCE_MEM 0x200\n"
                    "static inline uint64_t resource_size("
                    "const struct resource *r)"
                    "{ return r->end - r->start + 1; }\n",
        "module.h": "#pragma once\n#define MODULE_DEVICE_TABLE(a,b)\n"
                    "#define module_platform_driver(d)\n"
                    "#define MODULE_DESCRIPTION(x)\n#define MODULE_LICENSE(x)\n",
        "of.h": "#pragma once\n#include <stdbool.h>\n"
                "#include \"types.h\"\nstruct device;\n"
                "struct device_node { int x; };\n"
                "struct of_device_id { const char *compatible;"
                " const void *data; };\n"
                "const void *of_device_get_match_data(const struct device *);\n"
                "#define for_each_child_of_node(parent, child) "
                "for ((child) = (parent) ? (struct device_node *)0 : (struct device_node *)0; (child); "
                "(child) = (struct device_node *)0)\n"
                "bool of_node_name_eq(const struct device_node *,"
                " const char *);\n"
                "bool of_device_is_compatible(const struct device_node *,"
                " const char *);\n"
                "bool of_device_is_available(const struct device_node *);\n"
                "int of_property_read_u32(const struct device_node *,"
                " const char *, u32 *);\n"
                "void of_node_put(struct device_node *);\n",
        "string.h": "#pragma once\n#include <string.h>\n",
        "phy/phy.h": "#pragma once\nstruct phy; struct device;\n"
                     "struct phy *devm_phy_get(struct device *, const char *);\n",
        "platform_device.h":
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
    for rel, txt in stubs.items():
        p = inc / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt)
    r = subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-fsyntax-only", f"-I{td/'inc'}", f"-I{drv}",
                        str(drv / "mtk_dsi_mt6899.c")],
                       capture_output=True, text=True)
    check("stub-compile mtk_dsi_mt6899.c", r.returncode == 0, r.stderr[:600])

print("RESULTADO:", "FAIL " + ",".join(FAIL) if FAIL else "PASS tudo")
sys.exit(1 if FAIL else 0)
