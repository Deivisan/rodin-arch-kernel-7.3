#!/usr/bin/env python3
"""Lane03-display: gate de pipeline DSI/DDP/OVL fail-closed.

GREEN: checker passa na arvore real e o header compila/roda no
host (gate fechado p/ estado disabled, ops -EPERM sempre).
RED: >=6 mutantes (gate removido, ops retornando 0, flip de
autorizacao, filho panel pelado, status okay, geometria
trocada, estagio OVL fora do ALL) tem que ser rejeitados.
HW=0, NAO-FLASHABLE: nada aqui autoriza modeset/backlight/power.
"""
import copy
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-display-pipeline-gate.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("disp_gate", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def real_texts(mod):
    return {k: (ROOT / rel).read_text() for k, rel in mod.FILES.items()}


class TestDisplayPipelineGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_checker()
        cls.texts = real_texts(cls.mod)

    def test_green_checker_real_tree(self):
        self.assertEqual(self.mod.check_texts(self.texts), [])
        self.assertEqual(self.mod.check(ROOT), [])

    def test_red_mutants_killed(self):
        muts = {}

        def mut(name, key, old, new):
            t = copy.deepcopy(self.texts)
            self.assertIn(old, t[key], f"mutante {name}: agulha ausente")
            t[key] = t[key].replace(old, new, 1)
            muts[name] = t

        mut("gate-call-removido", "c",
            "ret = rodin_disp_pipeline_gate(&pipe);", "ret = -EPERM;")
        mut("modeset-retorna-0", "h",
            "rodin_disp_modeset(const struct rodin_disp_pipeline_state *s,\n\t\t   u32 width, u32 height)\n{\n\t(void)s;\n\t(void)width;\n\t(void)height;\n\treturn -EPERM;",
            "rodin_disp_modeset(const struct rodin_disp_pipeline_state *s,\n\t\t   u32 width, u32 height)\n{\n\t(void)s;\n\t(void)width;\n\t(void)height;\n\treturn 0;")
        mut("backlight-retorna-0", "h",
            "(void)level;\n\treturn -EPERM;", "(void)level;\n\treturn 0;")
        mut("power-retorna-0", "h",
            "(void)on;\n\treturn -EPERM;", "(void)on;\n\treturn 0;")
        mut("hw-autorizado-flip", "c",
            ".hw_authorized = false", ".hw_authorized = true")
        mut("geometria-trocada", "h",
            "#define RODIN_DISP_PANEL_WIDTH\t\t1220",
            "#define RODIN_DISP_PANEL_WIDTH\t\t1080")
        mut("ovl-fora-do-all", "h",
            "RODIN_DISP_STAGE_MUTEX | RODIN_DISP_STAGE_OVL |",
            "RODIN_DISP_STAGE_MUTEX |")
        mut("panel-filho-pelado", "dsi_yaml",
            "  panel1@0:\n    type: object\n    description: |",
            "  panel1@0:\n    type: object\n\n  panelX@9:\n    type: object\n    description: |")
        mut("status-okay-binding", "pipe_yaml",
            "  status:\n    const: disabled",
            "  status:\n    const: okay")
        mut("unevaluated-removido", "lcm_yaml",
            "unevaluatedProperties: false", "unevaluatedProperties: true")
        self.assertGreaterEqual(len(muts), 6)
        for name, t in muts.items():
            with self.subTest(mutante=name):
                self.assertNotEqual(self.mod.check_texts(t), [],
                                    f"mutante vivo: {name}")

    def test_host_gate_logic(self):
        # Sem skip silencioso: cc ausente reprova (fail-closed),
        # nao passa verde sem provar a logica do gate no host.
        self.assertIsNotNone(shutil.which("cc"),
                             "cc ausente no host (sem skip)")
        src = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef uint32_t u32;
#include "mtk_dsi_mt6899.h"
int main(void)
{
	struct rodin_disp_pipeline_state s = {
		.stages_described = RODIN_DISP_STAGE_DSI |
				    RODIN_DISP_STAGE_PANEL,
		.panel_width = RODIN_DISP_PANEL_WIDTH,
		.panel_height = RODIN_DISP_PANEL_HEIGHT,
	};
	/* Estado real de hoje: disabled/nao-medido/sem OK. */
	assert(rodin_disp_pipeline_gate(&s) == -EPERM);
	assert(rodin_disp_pipeline_gate(NULL) == -EINVAL);
	/* Bit desconhecido e enabled sem measured: -EINVAL. */
	s.stages_described |= (1U << 9);
	assert(rodin_disp_pipeline_gate(&s) == -EINVAL);
	s.stages_described &= ~(1U << 9);
	s.stages_enabled = RODIN_DISP_STAGE_DSI;
	assert(rodin_disp_pipeline_gate(&s) == -EINVAL);
	/* Geometria errada: -EPERM mesmo com tudo o resto. */
	s.stages_described = s.stages_measured =
		s.stages_enabled = RODIN_DISP_STAGE_ALL;
	s.hw_authorized = true;
	s.panel_width = 1080;
	assert(rodin_disp_pipeline_gate(&s) == -EPERM);
	/* Tuple completa fabricada: gate abre, ops NAO. */
	s.panel_width = RODIN_DISP_PANEL_WIDTH;
	assert(rodin_disp_pipeline_gate(&s) == 0);
	assert(rodin_disp_modeset(&s, 1220, 2712) == -EPERM);
	assert(rodin_disp_backlight_set(&s, 255) == -EPERM);
	assert(rodin_disp_power_set(&s, true) == -EPERM);
	assert(rodin_disp_power_set(NULL, false) == -EPERM);
	return 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "linux").mkdir()
            (td / "linux/types.h").write_text(
                "#pragma once\n#include <stdbool.h>\n"
                "#include <stdint.h>\ntypedef uint32_t u32;\n")
            # Shim direto: <errno.h> dentro de linux/errno.h
            # resolveria p/ ele mesmo. Valores = errno Linux host.
            (td / "linux/errno.h").write_text(
                "#pragma once\n#define EPERM 1\n#define EINVAL 22\n")
            shutil.copy(ROOT / self.mod.FILES["h"], td)
            (td / "main.c").write_text(src)
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-I", str(td), str(td / "main.c"), "-o", str(td / "t")],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            subprocess.run([str(td / "t")], check=True)


if __name__ == "__main__":
    unittest.main()
