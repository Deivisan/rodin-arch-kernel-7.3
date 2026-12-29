#!/usr/bin/env python3
"""Audio machine gate: checker + host test + mutantes mortos.

NAO-FLASHABLE, HW=0, zero playback/DL0/FS19xx.  Cada mutante e
uma tentativa de armar playback/power/link que o checker tem
que rejeitar; nada aqui toca hardware.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "chk_gate", ROOT / "scripts/check-rodin-audio-machine-gate.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)


def load(root):
    return {rel: (root / rel).read_text() if (root / rel).is_file()
            else "" for rel in chk.FILES}


class AudioMachineGate(unittest.TestCase):
    def test_base_real_passa(self):
        self.assertEqual(chk.check_texts(load(ROOT)), [])
        r = subprocess.run(
            ["python3", str(ROOT / "scripts" /
                            "check-rodin-audio-machine-gate.py"),
             "--root", str(ROOT)], capture_output=True, text=True,
            timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("-EPERM", r.stdout)

    def test_host_gate(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "host_gate"
            r = subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-I", str(ROOT / "sound/soc/mediatek/mt6899"),
                 str(ROOT / "tests/host_test_rodin_audio_gate.c"),
                 "-o", str(exe)], capture_output=True, text=True,
                timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True,
                               text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("enum=5", r.stdout)

    def mutant(self, rel, old, new):
        texts = load(ROOT)
        self.assertIn(old, texts[rel], f"mutante sem alvo em {rel}")
        texts[rel] = texts[rel].replace(old, new, 1)
        self.assertNotEqual(chk.check_texts(texts), [],
                            f"mutante vivo: {rel} {old!r}->{new!r}")

    def test_mutantes(self):
        gate, mach_h = chk.GATE_H, chk.MACH_H
        # 1: gate ganha caminho de sucesso.
        self.mutant(gate, "return -EPERM;", "return 0;")
        # 2: playback vira may-* aberto.
        self.mutant(gate, "return false;", "return true;")
        # 3: binding flipa para okay.
        self.mutant(chk.BINDING, "const: disabled", "const: okay")
        # 4: binding ganha dai-link (arma link).
        self.mutant(chk.BINDING, "  status:",
                    "  dai-link:\n    type: object\n  status:")
        # 5: probe da machine para de chamar o gate.
        self.mutant(chk.MACH_C, "rodin_audio_gate(",
                    "rodin_audio_gate_removed(")
        # 6: codec registra componente ASoC.
        self.mutant(chk.CODEC_C, "return ret;",
                    "return snd_soc_register_component(dev, 0, 0, 0);")
        # 7: fragmento liga a machine (last-wins).
        self.mutant(chk.FRAG, "# CONFIG_SND_SOC_MT6899_MT6363_RODIN "
                    "is not set", "CONFIG_SND_SOC_MT6899_MT6363_RODIN=y")
        # 8: Makefile linka skeleton com obj-y.
        self.mutant("sound/soc/mediatek/mt6899/Makefile",
                    "obj-$(CONFIG_SND_SOC_MT6899_MT6363_RODIN)",
                    "obj-y")
        # 9: compatible inventado na enumeracao.
        self.mutant(gate, '"mediatek,mt6363-codec-rodin"',
                    '"mediatek,mt9999-codec-inventado"')
        # 10: amp ganha acesso a hardware.
        self.mutant(chk.AMP_C, "return ret;",
                    "i2c_transfer(client->adapter, 0, 0); return ret;")
        # 11: machine header perde o gate compartilhado.
        self.mutant(mach_h, '#include "rodin-mt6368-aw882xx.h"',
                    "/* sem gate */")
        # 12: enum AW882xx ganha may_playback (credito sem HW).
        self.mutant(gate, '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false }',
                    '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  true, false }')
        # 13: enum AW882xx ganha may_power.
        self.mutant(gate, '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false }',
                    '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, true }')
        # 14: !false contem "false, false" como substring.
        self.mutant(gate, '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false }',
                    '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  !false, false }')
        # 15: entrada extra 1,1 sem compatible pinado.
        self.mutant(gate, '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false }',
                    '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false },'
                    '\n\t{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,extra", 1, 1 }')
        # 16: designated initializer sobrescreve may_playback.
        self.mutant(gate, '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false }',
                    '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false, '
                    '.may_playback = !false }')
        # 17: false|1 no may_power mantem a substring pinada.
        self.mutant(gate, '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false }',
                    '{ RODIN_AUDIO_PART_AW882XX_AMP, '
                    '"awinic,aw882xx-rodin",\n\t  false, false|1 }')


if __name__ == "__main__":
    unittest.main()
