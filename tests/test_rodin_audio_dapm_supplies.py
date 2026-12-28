#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes do checker DAPM/supplies (reposicao-1640/07).

Sem escrever em disco: importa check_texts/self-test do checker e
muta fixtures em memoria.  HW=0, NAO-FLASHABLE, zero playback.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "dapm_supplies",
    ROOT / "scripts" / "check-rodin-audio-dapm-supplies.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class DapmSuppliesTest(unittest.TestCase):
    def test_self_test_mutantes(self):
        self.assertEqual(MOD.self_test(), 0)

    def test_limpo_passa(self):
        texts, dts = MOD._fixtures()
        self.assertEqual(MOD.check_texts(texts, dts), [])

    def test_widget_morto_falha(self):
        texts, dts = MOD._fixtures()
        codec = f"{MOD.SOC}/rodin-mt6368-codec.c"
        texts[codec] += ('static const struct snd_soc_dapm_widget '
                         'w[] = { SND_SOC_DAPM_OUTPUT("Speaker") };\n')
        self.assertTrue(MOD.check_texts(texts, dts))
    def test_rota_e_dapm_solto_falham(self):
        texts, dts = MOD._fixtures()
        codec = f"{MOD.SOC}/rodin-mt6368-codec.c"
        for extra in ("static const struct snd_soc_dapm_route r[];\n",
                      "static int dapm_ready;\n"):
            mut = dict(texts)
            mut[codec] = texts[codec] + extra
            self.assertTrue(MOD.check_texts(mut, dts), extra)

    def test_inspecao_dai_link_removida_falha(self):
        texts, dts = MOD._fixtures()
        amp = f"{MOD.SOC}/rodin-aw882xx-amp.c"
        texts[amp] = texts[amp].replace(
            '\tfacts.x = device_property_present(dev, "dai-link");\n',
            "")
        self.assertTrue(MOD.check_texts(texts, dts))

if __name__ == "__main__":
    sys.exit(unittest.main())
