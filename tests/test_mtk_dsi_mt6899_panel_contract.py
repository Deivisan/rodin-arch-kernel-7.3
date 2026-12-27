#!/usr/bin/env python3
"""Host test: contrato dos paineis O10 filhos do DSI MT6899.

Compila o validador puro real do header (mtk_dsi_mt6899_panels_valid)
em userspace e muta cada campo; tambem fixa que o probe chama a
checagem antes dos clocks e que o DTS descreve exatamente o par
medido disabled. NAO-FLASHABLE, HW=0: nenhum painel e ligado.
"""
import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DRV = ROOT / "drivers/gpu/drm/mediatek"


class PanelContract(unittest.TestCase):
    def test_validador_c_real_e_mutacoes(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            inc = td / "inc/linux"
            inc.mkdir(parents=True)
            (inc / "types.h").write_text(
                "#pragma once\n#include <stdbool.h>\n#include <stdint.h>\n"
                "typedef uint32_t u32;\n")
            unit = td / "unit.c"
            unit.write_text(r'''
#include <stdio.h>
#include "mtk_dsi_mt6899.h"
static struct mtk_dsi_mt6899_panel_desc good[2] = {
    { .reg = 0, .compat_id = MT6899_DSI_PANEL_COMPAT_42_02_0A,
      .gate_ic = MT6899_DSI_PANEL_GATE_IC, .disabled = true },
    { .reg = 1, .compat_id = MT6899_DSI_PANEL_COMPAT_36_02_0B,
      .gate_ic = MT6899_DSI_PANEL_GATE_IC, .disabled = true },
};
static int fails;
#define REJECT(name, expr) do { \
    struct mtk_dsi_mt6899_panel_desc p[2] = { good[0], good[1] }; \
    expr; if (mtk_dsi_mt6899_panels_valid(p, 2)) { \
    printf("FAIL aceitou %s\n", name); fails++; } \
    else printf("PASS rejeita %s\n", name); } while (0)
int main(void) {
    struct mtk_dsi_mt6899_panel_desc swapped[2] = { good[1], good[0] };
    if (!mtk_dsi_mt6899_panels_valid(good, 2)) { puts("FAIL par"); fails++; }
    if (!mtk_dsi_mt6899_panels_valid(swapped, 2)) { puts("FAIL ordem"); fails++; }
    if (mtk_dsi_mt6899_panels_valid(NULL, 2)) { puts("FAIL NULL"); fails++; }
    if (mtk_dsi_mt6899_panels_valid(good, 1)) { puts("FAIL count1"); fails++; }
    if (mtk_dsi_mt6899_panels_valid(good, 3)) { puts("FAIL count3"); fails++; }
    REJECT("compat cruzado", p[0].compat_id = 1);
    REJECT("reg duplicado", p[1].reg = 0; p[1].compat_id = 0);
    REJECT("reg fora", p[1].reg = 2; p[1].compat_id = 2);
    REJECT("gate-ic errado", p[0].gate_ic = 4830);
    REJECT("gate-ic zero", p[1].gate_ic = 0);
    REJECT("painel enabled", p[0].disabled = false);
    REJECT("segundo enabled", p[1].disabled = false);
    return fails;
}
''')
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 f"-I{td / 'inc'}", f"-I{DRV}", str(unit), "-o", str(td / "unit")],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(td / "unit")], capture_output=True,
                               text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_probe_checa_paineis_antes_dos_clocks_e_recusa(self):
        c = (DRV / "mtk_dsi_mt6899.c").read_text()
        self.assertIn("mtk_dsi_mt6899_check_panels(dev)", c)
        self.assertLess(c.index("mtk_dsi_mt6899_check_panels(dev)"),
                        c.index('devm_clk_get(dev, "engine")'))
        for compat in ("o10_42_02_0a_dsc_vdo,lcm",
                       "o10_36_02_0b_dsc_vdo,lcm"):
            self.assertIn(f'"{compat}"', c)
        self.assertIn("return -ENODEV;", c)
        for bad in ("writel", "clk_enable", "phy_power_on", "mipi_dsi_"):
            self.assertNotIn(bad, c)

    def test_dts_par_medido_disabled(self):
        dts = (ROOT / "arch/arm64/boot/dts/mediatek/"
               "mt6899-rodin.dts").read_text()
        dts = re.sub(r"/\*.*?\*/", "", dts, flags=re.S)
        for node, compat, reg in (
                ("panel1@0", "o10_42_02_0a_dsc_vdo,lcm", 0),
                ("panel2@1", "o10_36_02_0b_dsc_vdo,lcm", 1)):
            m = re.search(re.escape(node) + r"\s*\{(.*?)\n\t\t\t\};",
                          dts, re.S)
            self.assertIsNotNone(m, node)
            body = m.group(1)
            self.assertIn(f'compatible = "{compat}";', body)
            self.assertIn(f"reg = <{reg}>;", body)
            self.assertIn("gate-ic = <4831>;", body)
            self.assertIn('status = "disabled";', body)


if __name__ == "__main__":
    unittest.main()
