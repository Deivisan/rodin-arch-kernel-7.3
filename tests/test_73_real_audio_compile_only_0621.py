#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do wiring audio compile-only (noite-0621/03).

Anti-Skipped: nome casa o glob do CI (test_73_real_*.py), zero
skip -- base ausente e FAIL.  Mutacoes em memoria sobre os
textos reais: cada uma passava verde antes da lane (fonte fora
do overlay/OBJECTS/checkpatch, checker orfao, flip de simbolo)
e tem que reprovar no checker agora.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-audio-compile-only.py"


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "check_audio_compile_only", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class AudioCompileOnlyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            raise AssertionError(f"checker ausente: {CHECKER}")
        cls.mod = load_checker()
        cls.texts = {}
        for rel in cls.mod.FILES:
            f = ROOT / rel
            if not f.is_file():
                raise AssertionError(f"base ausente: {rel}")
            cls.texts[rel] = f.read_text(errors="strict")

    def mutant(self, rel, old, new):
        texts = dict(self.texts)
        self.assertIn(old, texts[rel], f"mutante sem alvo: {old!r}")
        texts[rel] = texts[rel].replace(old, new, 1)
        self.assertTrue(self.mod.check_texts(texts),
                        f"mutante passou verde: {rel} {old!r}")

    def test_base_passa(self):
        self.assertEqual(self.mod.check_texts(self.texts), [])

    def test_mutantes_wiring(self):
        mini = "scripts/ci/mini-build.sh"
        inject = "scripts/ci/inject_mt6899_overlay.py"
        # Checker orfao (mini-build nao chama).
        self.mutant(mini, "check-rodin-audio-compile-only.py",
                    "check-rodin-audio-compile-only.py.off")
        # Fonte fora do overlay cp / objeto fora de OBJECTS /
        # fonte fora do checkpatch, um por objeto.
        for rel in self.mod.SRCS:
            self.mutant(mini, rel + " \\", "# removido \\")
            self.mutant(mini, "\t" + rel[:-2] + ".o\n", "")
            self.mutant(mini, f'"$ROOT/{rel}"', '"/dev/null"')
        # Sem guarda pos-Image (linkar/virar .ko passaria).
        self.mutant(mini, "mt6899_afe_probe", "probe_removido")
        self.mutant(mini, "rodin-aw882xx-amp.ko", "amp.ko.off")
        # MT6363 machine wirado sem lane propria.
        self.mutant(mini, "rodin-mt6368-codec.c",
                    "rodin-mt6899-mt6363.c")
        # noite-1109-c3: machine so no checkpatch (le, nao
        # compila); tirar a entrada ou wirar 2a ocorrencia
        # (cp/overlay) reprova -- ban nao e substring cega.
        mach_cp = ('"$ROOT/sound/soc/mediatek/mt6899/'
                   'rodin-mt6899-mt6363.c"')
        self.mutant(mini, mach_cp, '"/dev/null"')
        self.mutant(mini, mach_cp,
                    mach_cp + '\ncp "$ROOT/sound/soc/mediatek/'
                    'mt6899/rodin-mt6899-mt6363.c" "$TREE/"')
        mach_h = ('"$ROOT/sound/soc/mediatek/mt6899/'
                  'rodin-mt6899-mt6363.h"')
        self.mutant(mini, mach_h, '"/dev/null"')
        # Descida overlay removida/duplicada no inject.
        self.mutant(inject, "\n    inject_audio_compile_only(tree)\n",
                    "\n    pass  # removido\n")
        self.mutant(inject, "obj-y += soc/mediatek/mt6899/",
                    "obj-$(CONFIG_SND) += soc/mediatek/mt6899/")
        # Forma velha (Makefile raiz/CONFIG_SOUND) nao volta.
        self.mutant(inject, 'kbuild = tree / "Kbuild"',
                    'kbuild = tree / "Makefile"')
        # obj-y no Makefile do subdir liga skeleton.
        self.mutant("sound/soc/mediatek/mt6899/Makefile",
                    "obj-$(CONFIG_SND_SOC_AW882XX_AMP_RODIN)",
                    "obj-y")
        # Flip de simbolo / pin apagado / default y.
        self.mutant("arch/arm64/configs/rodin_defconfig",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set",
                    "CONFIG_SND_SOC_MT6899_AFE=m")
        self.mutant("arch/arm64/configs/rodin_defconfig",
                    "# CONFIG_SOUND is not set\n", "")
        self.mutant(
            "arch/arm64/configs/"
            "rodin-73-audio-mt6368-aw882xx.config",
            "# CONFIG_SND_SOC_MT6368_CODEC_RODIN is not set",
            "CONFIG_SND_SOC_MT6368_CODEC_RODIN=y")
        self.mutant("sound/soc/mediatek/mt6899/Kconfig",
                    "\tdefault n", "\tdefault m")
        # Append apos o pin (last-wins): pin intacto, flip real.
        # Passava verde antes desta lane (provado no HEAD).
        frag = ("arch/arm64/configs/"
                "rodin-73-audio-mt6368-aw882xx.config")
        self.mutant(frag, "# CONFIG_SND_SOC_AW882XX_AMP_RODIN "
                    "is not set",
                    "# CONFIG_SND_SOC_AW882XX_AMP_RODIN is not "
                    "set\nCONFIG_SND_SOC_AW882XX_AMP_RODIN=m")
        self.mutant("arch/arm64/configs/rodin_defconfig",
                    "# CONFIG_SOUND is not set",
                    "# CONFIG_SOUND is not set\nCONFIG_SOUND=y")
        self.mutant("arch/arm64/configs/"
                    "rodin-73-objetos-orfaos.config",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set",
                    "CONFIG_SND_SOC_MT6899_AFE=y")
        self.mutant("arch/arm64/configs/seed-off.config",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set\n"
                    "CONFIG_SND_SOC_MT6899_AFE=m")
        # obj-y no fragmento AFE / .o extra sob outro simbolo.
        self.mutant("sound/soc/mediatek/Makefile.mt6899-afe",
                    "obj-$(CONFIG_SND_SOC_MT6899_AFE)", "obj-y")
        self.mutant("sound/soc/mediatek/mt6899/Makefile",
                    "rodin-aw882xx-amp.o",
                    "rodin-aw882xx-amp.o rodin-mt6368-codec.o")
        # select liga o amp sem flip de pin nem default.
        self.mutant("sound/soc/mediatek/mt6899/Kconfig",
                    "\tdefault n",
                    "\tdefault n\n\tselect "
                    "SND_SOC_AW882XX_AMP_RODIN")
        # Machine MT6363 fora dos pins (noite-1050/07): flip,
        # last-wins, select e .o extra passavam verdes no HEAD.
        mach = "SND_SOC_MT6899_MT6363_RODIN"
        self.mutant(frag, f"# CONFIG_{mach} is not set",
                    f"# CONFIG_{mach} is not set\n"
                    f"CONFIG_{mach}=y")
        self.mutant("arch/arm64/configs/rodin_defconfig",
                    f"# CONFIG_{mach} is not set",
                    f"CONFIG_{mach}=y")
        self.mutant("sound/soc/mediatek/mt6899/Kconfig",
                    "\tdefault n",
                    f"\tdefault n\n\tselect {mach}")
        self.mutant("sound/soc/mediatek/mt6899/Makefile",
                    "rodin-mt6368-codec.o",
                    "rodin-mt6368-codec.o\n"
                    "obj-$(CONFIG_OF) += "
                    "rodin-mt6899-mt6363.o")
        self.mutant("sound/soc/mediatek/mt6899/Makefile",
                    "rodin-mt6368-codec.o",
                    "rodin-mt6368-codec.o\n"
                    "lib-y += rodin-mt6899-mt6363.o")
        # Formas Kconfig que ligam sem "default y/m" literal.
        self.mutant("sound/soc/mediatek/mt6899/Kconfig",
                    'tristate "Rodin MT6368 codec skeleton '
                    '(disabled)"', "def_tristate m")
        self.mutant("sound/soc/mediatek/mt6899/Kconfig",
                    'tristate "Rodin AW882xx amp skeleton '
                    '(disabled)"', "def_bool y")
        self.mutant("sound/soc/mediatek/Kconfig.mt6899-afe",
                    "\tdepends on SND_SOC && OF",
                    "\tdepends on SND_SOC && OF\n"
                    "\tdefault (y)")
        # noite-1109-c3/08: matriz de pins incompleta,
        # indirecao include/source, espaco+obj-suffix e
        # machine .o/wildcard passavam verdes no HEAD.
        self.mutant(frag, "# CONFIG_SND_SOC_MT6899_MT6363_"
                    "RODIN is not set",
                    "# CONFIG_SND_SOC_MT6899_MT6363_RODIN is "
                    "not set\nCONFIG_SOUND=y")
        self.mutant("arch/arm64/configs/"
                    "rodin-73-sound-codec.config",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set\n"
                    "CONFIG_SND_SOC_MT6368_CODEC_RODIN=y")
        self.mutant("arch/arm64/configs/"
                    "rodin-73-objetos-orfaos.config",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set",
                    "# CONFIG_SND_SOC_MT6899_AFE is not set\n"
                    "CONFIG_SND_SOC_AW882XX_AMP_RODIN=m")
        self.mutant("sound/soc/mediatek/mt6899/Makefile",
                    "rodin-mt6368-codec.o",
                    "rodin-mt6368-codec.o\n obj-y += "
                    "rodin-mt6368-codec$(obj-suffix)")
        self.mutant("sound/soc/mediatek/mt6899/Makefile",
                    "rodin-mt6368-codec.o",
                    "rodin-mt6368-codec.o\ninclude sound/soc/"
                    "mediatek/mt6899/evil.mk")
        self.mutant("sound/soc/mediatek/mt6899/Kconfig",
                    "config SND_SOC_MT6368_CODEC_RODIN",
                    'source "sound/soc/mediatek/mt6899/'
                    'Kconfig.evil"\n'
                    "config SND_SOC_MT6368_CODEC_RODIN")
        self.mutant(mini, "\tsound/soc/mediatek/mt6899/"
                    "rodin-mt6368-codec.o\n",
                    "\tsound/soc/mediatek/mt6899/"
                    "rodin-mt6368-codec.o\n\tsound/soc/"
                    "mediatek/mt6899/rodin-mt6899-mt6363.o\n")
        self.mutant(mini, '"$ROOT/sound/soc/mediatek/mt6899/'
                    'rodin-mt6368-codec.c"',
                    '"$ROOT/sound/soc/mediatek/mt6899/'
                    'rodin-mt6368-codec.c"\ncp "$ROOT/sound/'
                    'soc/mediatek/mt6899/"*.c "$TREE/"')


if __name__ == "__main__":
    unittest.main()
