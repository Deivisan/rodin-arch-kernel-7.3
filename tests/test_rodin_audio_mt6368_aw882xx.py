#!/usr/bin/env python3
"""Lane04: MT6368/AW882xx disabled — checker, mutacoes e mock C.

NAO-FLASHABLE, HW=0, zero playback.  Cada mutacao e uma tentativa
de flip/playback que o checker deve rejeitar; o mock compila a
politica real do header e prova exaustivamente que probe nunca
retorna 0 (nem registra) para nenhuma combinacao de fatos.
"""
import itertools
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
# na lane: scripts/ irmao de tests/; no repo integrado idem
CHECK = LANE / "scripts/check-rodin-audio-mt6368-aw882xx.py"
SOC = "sound/soc/mediatek/mt6899"
MOCK = r"""
#include <stdio.h>
#include "rodin-mt6368-aw882xx.h"
int main(void)
{
	int part, mask, fails = 0, total = 0;
	for (part = -1; part <= 2; part++)
		for (mask = 0; mask < 16; mask++) {
			struct rodin_audio_part_facts f = {
				.part = (enum rodin_audio_part)part,
				.node_enabled = mask & 1,
				.has_provider = mask & 2,
				.has_reg = mask & 4,
				.has_supply = mask & 8,
			};
			int r = rodin_audio_part_decision(&f);
			total++;
			if (r == 0 || rodin_audio_part_may_register(&f))
				fails++;
			if (mask == 15 && (part == 0 || part == 1) &&
			    r != -EOPNOTSUPP)
				fails++;
			if ((mask != 15 || part < 0 || part > 1) &&
			    r != -ENODEV)
				fails++;
		}
	if (rodin_audio_part_decision(NULL) != -ENODEV)
		fails++;
	printf("mock: %d combinacoes, %d falhas\n", total, fails);
	return fails ? 1 : 0;
}
"""


def run_check(root):
    return subprocess.run(["python3", str(CHECK), "--root", str(root)],
                          capture_output=True, text=True, timeout=30)


class Mt6368Aw882xxDisabled(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lane04-audio-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        src = LANE / "tree" if (LANE / "tree" / SOC).is_dir() else LANE
        for rel in [f"{SOC}/rodin-mt6368-codec.c", f"{SOC}/rodin-aw882xx-amp.c",
                    f"{SOC}/rodin-mt6368-aw882xx.h", f"{SOC}/Kconfig", f"{SOC}/Makefile",
                    "arch/arm64/boot/dts/mediatek/mt6899-audio-codec-amp.dtsi",
                    "arch/arm64/configs/rodin-73-audio-mt6368-aw882xx.config",
                    "Documentation/devicetree/bindings/sound/rodin,mt6368-aw882xx.yaml"]:
            dst = self.tmp / "tree" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / rel, dst)

    def mutate(self, rel, old, new):
        p = self.tmp / "tree" / rel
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
        self.assertIn("zero dai-link/DL0/FS19xx/playback", r.stdout)
        self.assertEqual(run_check(self.tmp).returncode, 0)

    def test_flip_codec_okay(self):
        self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                    'compatible = "mediatek,mt6368-codec-rodin";\n'
                    '\t\tstatus = "disabled";',
                    'compatible = "mediatek,mt6368-codec-rodin";\n'
                    '\t\tstatus = "okay";')
        self.assert_rejected("flip codec")

    def test_flip_amp_okay(self):
        self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                    'compatible = "awinic,aw882xx-rodin";\n'
                    '\t\tstatus = "disabled";',
                    'compatible = "awinic,aw882xx-rodin";\n'
                    '\t\tstatus = "okay";')
        self.assert_rejected("flip amp")

    def test_dai_link_inventado(self):
        self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                    'status = "disabled";\n\t};\n\n\taw882xx_amp',
                    'status = "disabled";\n\t\tdai-link { };\n\t};\n\n'
                    '\taw882xx_amp')
        self.assert_rejected("dai-link")

    def test_supply_fiado(self):
        self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                    'compatible = "awinic,aw882xx-rodin";',
                    'compatible = "awinic,aw882xx-rodin";\n'
                    '\t\tvbat-supply = <&mt6368_vaud18>;')
        self.assert_rejected("supply")

    def test_no_extra_okay_implicito(self):
        # Sem status = okay por semantica DT; substring nao via.
        self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                    'status = "disabled";\n\t};\n};',
                    'status = "disabled";\n\t};\n\n'
                    '\tspeaker_amp: audio-amplifier {\n'
                    '\t\tcompatible = "awinic,aw88261";\n\t};\n};')
        self.assert_rejected("no extra okay implicito")

    def test_no_extra_status_okay_sem_espaco(self):
        self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                    'status = "disabled";\n\t};\n};',
                    'status = "disabled";\n\t};\n\n'
                    '\tamp2: audio-amplifier-2 {\n'
                    '\t\tcompatible = "awinic,aw882xx";\n'
                    '\t\tstatus="okay";\n\t};\n};')
        self.assert_rejected("no extra status okay sem espaco")

    def test_reg_sem_espaco(self):
        self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                    'compatible = "awinic,aw882xx-rodin";',
                    'compatible = "awinic,aw882xx-rodin";\n'
                    '\t\treg=<0x34>;')
        self.assert_rejected("reg sem espaco")

    def test_arming_props_no_no_disabled(self):
        for prop in ("interrupts = <1 2>;",
                     "enable-gpios = <&pio 3 0>;",
                     "pinctrl-0 = <&aud_pins>;",
                     "dmas = <&dma 4>;",
                     "power-domains = <&scpsys 5>;"):
            with self.subTest(prop=prop):
                self.setUp()
                self.mutate("arch/arm64/boot/dts/mediatek/"
                    "mt6899-audio-codec-amp.dtsi",
                            'compatible = "awinic,aw882xx-rodin";',
                            'compatible = "awinic,aw882xx-rodin";\n'
                            f'\t\t{prop}')
                self.assert_rejected(f"arming {prop}")

    def test_simbolo_ligado(self):
        self.mutate("arch/arm64/configs/"
                    "rodin-73-audio-mt6368-aw882xx.config",
                    "# CONFIG_SND_SOC_AW882XX_AMP_RODIN is not set",
                    "CONFIG_SND_SOC_AW882XX_AMP_RODIN=y")
        self.assert_rejected("simbolo ligado")

    def test_default_y(self):
        self.mutate(f"{SOC}/Kconfig",
                    'config SND_SOC_MT6368_CODEC_RODIN\n'
                    '\ttristate "Rodin MT6368 codec skeleton (disabled)"\n'
                    '\tdepends on OF\n'
                    '\tdepends on ARM64 || COMPILE_TEST\n\tdefault n',
                    'config SND_SOC_MT6368_CODEC_RODIN\n'
                    '\ttristate "Rodin MT6368 codec skeleton (disabled)"\n'
                    '\tdepends on OF\n'
                    '\tdepends on ARM64 || COMPILE_TEST\n\tdefault y')
        self.assert_rejected("default y")

    def test_registro_asoc(self):
        self.mutate(f"{SOC}/rodin-aw882xx-amp.c",
                    "\tret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &facts);",
                    "\tsnd_soc_register_component(dev, NULL, NULL, 0);\n"
                    "\tret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &facts);")
        self.assert_rejected("registro ASoC")

    def test_i2c_transfer(self):
        self.mutate(f"{SOC}/rodin-aw882xx-amp.c",
                    "\tret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &facts);",
                    "\ti2c_transfer(client->adapter, NULL, 0);\n"
                    "\tret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &facts);")
        self.assert_rejected("i2c transfer")

    def test_politica_sucesso(self):
        self.mutate(f"{SOC}/rodin-mt6368-aw882xx.h",
                    "\treturn -EOPNOTSUPP;", "\treturn 0;")
        self.assert_rejected("return 0 na politica")

    def test_mutantes_lane7(self):
        # Furos provados @5317155: so "return 0;" literal e
        # presenca de default n eram checados; return (0)/!1,
        # ret = 0, compatible extra, clk/regulator/irq/ioread,
        # string "/*" escondendo registro, default y extra,
        # select, obj-y extra, fato forcado e extern passavam.
        codec = f"{SOC}/rodin-mt6368-codec.c"
        amp = f"{SOC}/rodin-aw882xx-amp.c"
        hdr = f"{SOC}/rodin-mt6368-aw882xx.h"
        ret = ("\tret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, "
               "&facts);")
        casos = [
            ("return (0) codec", codec, "\treturn ret;",
             "\tif (facts.has_reg)\n\t\treturn (0);\n"
             "\treturn ret;"),
            ("ret = 0 codec", codec, "\treturn ret;",
             "\tret = 0;\n\treturn ret;"),
            ("compatible extra", codec,
             '{ .compatible = "mediatek,mt6368-codec-rodin" },',
             '{ .compatible = "mediatek,mt6368-codec-rodin" },\n'
             '\t{ .compatible = "mediatek,mt6899-sound" },'),
            ("clk_enable", codec, ret,
             "\tclk_enable(NULL);\n" + ret),
            ("regulator_get", amp, ret,
             "\tregulator_get(dev, \"vbat\");\n" + ret),
            ("request_irq", codec, ret,
             "\trequest_irq(1, NULL, 0, \"x\", NULL);\n" + ret),
            ("ioread32", codec, ret, "\tioread32(NULL);\n" + ret),
            ("string esconde registro", codec, ret,
             '\tconst char *s = "/*"; '
             'snd_soc_register_component(dev, 0, 0, 0); '
             'const char *t = "*/";\n' + ret),
            ("fato forcado", codec, ret,
             "\tfacts.node_enabled = true;\n" + ret),
            ("extern arm", amp, ret,
             "\textern int evil_arm(void); evil_arm();\n" + ret),
            ("header return (0)", hdr,
             "\treturn -EOPNOTSUPP;\n}\n\n/*\n * The gate",
             "\treturn (0);\n}\n\n/*\n * The gate"),
            ("header return !1", hdr,
             "\treturn -EOPNOTSUPP;\n}\n\n/*\n * The gate",
             "\treturn !1;\n}\n\n/*\n * The gate"),
            ("kconfig default y extra", f"{SOC}/Kconfig",
             "config SND_SOC_AW882XX_AMP_RODIN\n\ttristate",
             "config SND_SOC_AW882XX_AMP_RODIN\n\tdefault y\n"
             "\ttristate"),
            ("kconfig select", f"{SOC}/Kconfig",
             "config SND_SOC_MT6368_CODEC_RODIN\n\ttristate",
             "config SND_SOC_MT6368_CODEC_RODIN\n"
             "\tselect SND_SOC\n\ttristate"),
            ("makefile obj-y extra", f"{SOC}/Makefile",
             "obj-$(CONFIG_SND_SOC_AW882XX_AMP_RODIN) += "
             "rodin-aw882xx-amp.o",
             "obj-$(CONFIG_SND_SOC_AW882XX_AMP_RODIN) += "
             "rodin-aw882xx-amp.o\nobj-y += rodin-mt6368-codec.o"),
        ]
        for why, rel, old, new in casos:
            with self.subTest(why=why):
                self.setUp()
                self.mutate(rel, old, new)
                self.assert_rejected(why)

    def test_mock_c_exaustivo(self):
        gcc = shutil.which("gcc")
        if not gcc:
            self.skipTest("gcc ausente")
        src = self.tmp / "mock.c"
        src.write_text(MOCK)
        inc = LANE / "tree" / SOC if (LANE / "tree" / SOC).is_dir() else LANE / SOC
        exe = self.tmp / "mock"
        r = subprocess.run([gcc, "-std=c11", "-Wall", "-Wextra",
                            "-Werror", f"-I{inc}", str(src),
                            "-o", str(exe)],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_binding_alargado(self):
        # Substring "const: disabled" aceitava alargar o schema:
        # prop nova, compatible extra, required sem status e
        # example okay passavam mantendo a string.  Shape exato.
        bind = ("Documentation/devicetree/bindings/sound/"
                "rodin,mt6368-aw882xx.yaml")
        casos = [
            ("dai-link prop", "  status:\n    const: disabled\n",
             "  status:\n    const: disabled\n\n  dai-link:\n"
             "    type: object\n"),
            ("supply prop", "  status:\n    const: disabled\n",
             "  status:\n    const: disabled\n\n  vbat-supply:\n"
             "    type: object\n"),
            ("compatible extra", "      - awinic,aw882xx-rodin\n",
             "      - awinic,aw882xx-rodin\n"
             "      - awinic,aw88261\n"),
            ("required sem status",
             "required:\n  - compatible\n  - status\n",
             "required:\n  - compatible\n"),
            ("example okay",
             '        status = "disabled";\n    };\n\n'
             "    audio-amplifier",
             '        status = "okay";\n    };\n\n'
             "    audio-amplifier"),
            ("patternProperties",
             "unevaluatedProperties: false\n",
             "unevaluatedProperties: false\n\n"
             "patternProperties:\n  '^dai-link':\n"
             "    type: object\n"),
        ]
        for why, old, new in casos:
            with self.subTest(why=why):
                self.setUp()
                self.mutate(bind, old, new)
                self.assert_rejected(why)
