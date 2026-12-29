#!/usr/bin/env python3
"""Lane 01-audio: machine MT6899/MT6363 fail-closed.

NAO-FLASHABLE, HW=0, zero playback.  A machine era o unico
skeleton de audio sem checker/teste da decisao de probe (AFE e
codec/amp tem os seus; o compile-only a deixa fora de
proposito).  Cada mutacao e uma tentativa de sucesso/claim/
aquisicao que o checker novo deve rejeitar; o mock compila a
politica real do header e prova exaustivamente que a decisao
nunca retorna 0 nem autoriza registro.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
CHECK = LANE / "scripts/check-rodin-audio-mt6363-machine.py"
SOC = "sound/soc/mediatek/mt6899"
FILES = [f"{SOC}/rodin-mt6899-mt6363.c",
         f"{SOC}/rodin-mt6899-mt6363.h",
         f"{SOC}/Makefile", f"{SOC}/Kconfig"]
MOCK = r"""
#include <stdio.h>
#include "rodin-mt6899-mt6363.h"
int main(void)
{
	int mask, fails = 0, total = 0;
	for (mask = 0; mask < 64; mask++) {
		struct rodin_audio_probe_facts f = {
			.node_enabled = mask & 1,
			.has_provider = mask & 2,
			.has_reg = mask & 4,
			.has_clocks = mask & 8,
			.has_dai_link = mask & 16,
			.has_audio_routing = mask & 32,
		};
		int r = rodin_audio_probe_decision(&f);
		int want;
		total++;
		/* arming domina disabled (lane8 sens/audio) */
		if (mask & 48)
			want = -EPERM;
		else if (!(mask & 1))
			want = -ENODEV;
		else if ((mask & 15) != 15)
			want = -ENODEV;
		else
			want = -EOPNOTSUPP;
		if (r != want)
			fails++;
		if (r == 0 || rodin_audio_may_register(&f))
			fails++;
		if (rodin_audio_machine_gate(RODIN_AUDIO_OP_PLAYBACK,
					     &f) != -EPERM)
			fails++;
		if (rodin_audio_machine_gate(RODIN_AUDIO_OP_DAPM_POWER,
					     &f) == 0)
			fails++;
	}
	if (rodin_audio_probe_decision(NULL) != -ENODEV)
		fails++;
	if (rodin_audio_may_register(NULL))
		fails++;
	printf("mock: %d combinacoes, %d falhas\n", total, fails);
	return fails ? 1 : 0;
}
"""


def run_check(root):
    return subprocess.run(["python3", str(CHECK), "--root", str(root)],
                          capture_output=True, text=True, timeout=30)


class Mt6363MachineDisabled(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lane01-audio-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        src = LANE / "tree" if (LANE / "tree" / SOC).is_dir() else LANE
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / rel, dst)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text, rel)
        p.write_text(text.replace(old, new, 1))

    def assert_rejected(self, why):
        r = run_check(self.tmp)
        self.assertNotEqual(r.returncode, 0, f"{why}: {r.stdout}")
        self.assertIn("FAIL:", r.stderr, why)

    def test_base_passa(self):
        r = run_check(LANE)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("probe so recusa", r.stdout)
        self.assertEqual(run_check(self.tmp).returncode, 0)

    def test_compatible_extra_reivindica_vizinho(self):
        self.mutate(FILES[0],
                    '{ .compatible = "mediatek,mt6363-codec-rodin" },',
                    '{ .compatible = "mediatek,mt6363-codec-rodin" },\n'
                    '\t{ .compatible = '
                    '"mediatek,mt6899-mt6368-sound" },')
        self.assert_rejected("compatible extra (no sound)")

    def test_return_zero_parentizado(self):
        self.mutate(FILES[0], "\treturn ret;",
                    "\tif (facts.has_clocks)\n\t\treturn (0);\n"
                    "\treturn ret;")
        self.assert_rejected("return (0) no probe")

    def test_sem_guarda_no_habilitado(self):
        self.mutate(FILES[0],
                    "of_device_is_available(dev->of_node)", "true")
        self.assert_rejected("node_enabled sem guarda")

    def test_aquisicao_clock(self):
        self.mutate(FILES[0], "\tret = rodin_audio_probe_decision",
                    "\tclk_enable(NULL);\n"
                    "\tret = rodin_audio_probe_decision")
        self.assert_rejected("clk_enable no probe")

    def test_header_sucesso(self):
        self.mutate(FILES[1], "\treturn -EOPNOTSUPP;",
                    "\treturn (0);")
        self.assert_rejected("header return (0)")

    def test_ret_sobrescrito_apos_decisao(self):
        self.mutate(FILES[0], "\treturn ret;",
                    "\tret = 0;\n\treturn ret;")
        self.assert_rejected("ret = 0 apos decisao")

    def test_header_return_00(self):
        self.mutate(FILES[1], "\treturn -EOPNOTSUPP;",
                    "\tif (facts->has_clocks)\n"
                    "\t\treturn 00;\n"
                    "\treturn -EOPNOTSUPP;")
        self.assert_rejected("header return 00")

    def test_compatible_extra_via_macro(self):
        self.mutate(FILES[0],
                    '{ .compatible = "mediatek,mt6363-codec-rodin" },',
                    '{ .compatible = "mediatek,mt6363-codec-rodin" },\n'
                    '\t{ .compatible = RODIN_EXTRA_COMPAT },')
        self.assert_rejected("compatible extra via macro")

    def test_makefile_obj_y(self):
        self.mutate(FILES[2],
                    "obj-$(CONFIG_SND_SOC_MT6899_MT6363_RODIN)",
                    "obj-y")
        self.assert_rejected("obj-y liga machine")

    def test_dai_link_prop_renomeada(self):
        self.mutate(FILES[0],
                    'device_property_present(dev, "dai-link")',
                    'device_property_present(dev, "dai_link")')
        self.assert_rejected("dai-link fora da inspecao exata")

    def test_header_sem_eperm_arming(self):
        self.mutate(FILES[1], "\treturn -EPERM;",
                    "\treturn -ENODEV;")
        self.assert_rejected("arming sem -EPERM")

    def test_mutantes_lane7(self):
        # Furos provados @5317155: strip ingenuo escondia token
        # entre strings, splice/paste/extern/irq/gpio passavam,
        # fato forcado e *(&ret)=0 nao tocavam as contagens e o
        # Kconfig (default y) era invisivel p/ este checker.
        ret = "\tret = rodin_audio_probe_decision(&facts);"
        casos = [
            ("string esconde clk", FILES[0], ret,
             '\tconst char *s = "/*"; clk_enable(NULL); '
             'const char *t = "*/";\n' + ret),
            ("token paste", FILES[0], ret,
             "\tclk_##enable(NULL);\n" + ret),
            ("line splice return 0", FILES[0], "\treturn ret;",
             "\tret\\\nurn 0;\n\treturn ret;"),
            ("extern arm", FILES[0], ret,
             "\textern int evil_arm(void); evil_arm();\n" + ret),
            ("irq threaded", FILES[0], ret,
             "\trequest_threaded_irq(1, NULL, NULL, 0, \"x\", "
             "NULL);\n" + ret),
            ("gpio set", FILES[0], ret,
             "\tgpio_set_value(3, 1);\n" + ret),
            ("fato forcado", FILES[0], ret,
             "\tfacts.node_enabled = true;\n" + ret),
            ("ret via ponteiro", FILES[0], "\treturn ret;",
             "\t*(&ret) = 0;\n\treturn ret;"),
            ("header string esconde", FILES[1],
             "\treturn -EOPNOTSUPP;",
             '\t{ const char *s = "/*"; if (facts->has_clocks) '
             'return 0; const char *t = "*/"; }\n'
             "\treturn -EOPNOTSUPP;"),
            ("kconfig default y", FILES[3],
             "config SND_SOC_MT6899_MT6363_RODIN\n"
             '\ttristate "Rodin MT6899/MT6363 audio skeleton '
             '(disabled)"\n\tdepends on OF\n'
             "\tdepends on ARM64 || COMPILE_TEST\n\tdefault n",
             "config SND_SOC_MT6899_MT6363_RODIN\n"
             '\ttristate "Rodin MT6899/MT6363 audio skeleton '
             '(disabled)"\n\tdepends on OF\n'
             "\tdepends on ARM64 || COMPILE_TEST\n\tdefault y"),
            ("kconfig select", FILES[3],
             "config SND_SOC_MT6899_MT6363_RODIN\n\ttristate",
             "config SND_SOC_MT6899_MT6363_RODIN\n"
             "\tselect SND_SOC\n\ttristate"),
        ]
        for why, rel, old, new in casos:
            with self.subTest(why=why):
                self.setUp()
                self.mutate(rel, old, new)
                self.assert_rejected(why)

    def test_mock_exaustivo_nunca_sucesso(self):
        src = LANE / "tree" if (LANE / "tree" / SOC).is_dir() else LANE
        hdr_dir = src / SOC
        with tempfile.TemporaryDirectory(
                prefix="lane01-audio-mock-") as td:
            td = Path(td)
            (td / "mock.c").write_text(MOCK)
            cc = os.environ.get("CC", "cc")
            build = subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 f"-I{hdr_dir}", str(td / "mock.c"),
                 "-o", str(td / "mock")],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(td / "mock")],
                                 capture_output=True, text=True,
                                 timeout=30)
            self.assertEqual(run.returncode, 0, run.stdout)
            self.assertIn("64 combinacoes, 0 falhas", run.stdout)


if __name__ == "__main__":
    unittest.main()
