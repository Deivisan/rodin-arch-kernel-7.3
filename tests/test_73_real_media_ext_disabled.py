#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Media/RC/CEC estrangeiro OFF no rodin 7.3 (NAO-FLASHABLE).

Positivo roda o checker na arvore real; negativos sao mutacoes
em memoria sobre os textos reais dos 3 espelhos (sem tempfile,
sem skip: espelho ausente e FAIL, nao Skipped).
"""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-media-ext-disabled.py"
CFG = ROOT / "arch/arm64/configs"
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-media-ext.config")


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "media_ext", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class MediaExtDisabled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_checker()
        # Ausente = erro duro (fail closed), nunca skip.
        cls.cfgs = {n: (CFG / n).read_text() for n in MIRRORS}
        cls.dts = {"mt6899-rodin.dts": "/* sem cec/ir */\n"}

    def errors(self, cfgs=None, dts=None):
        return self.mod.check_texts(
            cfgs if cfgs is not None else dict(self.cfgs),
            dts if dts is not None else dict(self.dts))

    def mutated(self, name, fn):
        cfgs = dict(self.cfgs)
        cfgs[name] = fn(cfgs[name])
        return self.errors(cfgs)

    def test_real_tree_passes(self):
        proc = subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(ROOT)],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("media-ext OFF OK", proc.stdout)

    def test_mirrors_pass_and_mediatek_is_not_media(self):
        self.assertEqual(self.errors(), [])
        # Substring armadilha inversa: MEDIATEK legitimo nao e
        # MEDIA_* e nao pode reprovar.
        errs = self.mutated(
            "rodin_defconfig",
            lambda t: t)  # ARCH_MEDIATEK=y ja no defconfig
        self.assertEqual(errs, [])

    def test_rc_seed_residue_fails(self):
        for line in ("CONFIG_RC_CORE=y\n", "CONFIG_LIRC=y\n",
                     "CONFIG_IR_GPIO_CIR=m\n",
                     "CONFIG_BPF_LIRC_MODE2=y\n"):
            errs = self.mutated("seed-off.config",
                                lambda t, l=line: t + l)
            self.assertTrue(errs, line)

    def test_cec_select_and_substring_fail(self):
        # CEC sem pin: select de bridge ligando em fragmento
        # qualquer, e simbolo com _CEC no meio (substring).
        for line in ("CONFIG_CEC_CORE=m\n",
                     "CONFIG_DRM_DISPLAY_DP_AUX_CEC=y\n",
                     "CONFIG_MEDIA_CONTROLLER=y\n",
                     "CONFIG_VIDEO_V4L2=m\n"):
            cfgs = dict(self.cfgs)
            cfgs["rodin-73-outro.config"] = line
            self.assertTrue(self.errors(cfgs), line)

    def test_pin_without_mirror_fails(self):
        # VIDEO_DEV so no fragmento (estado pre-patch) nao vale:
        # tirar o pin de um espelho reprova.
        errs = self.mutated(
            "rodin_defconfig",
            lambda t: t.replace(
                "# CONFIG_VIDEO_DEV is not set\n", ""))
        self.assertTrue(any("VIDEO_DEV" in e for e in errs))

    def test_substring_comment_is_not_a_pin(self):
        errs = self.mutated(
            "seed-off.config",
            lambda t: t.replace(
                "# CONFIG_CEC_CORE is not set",
                "# CONFIG_CEC_CORE is not set (seed)"))
        self.assertTrue(any("CEC_CORE" in e for e in errs))
        errs = self.mutated(
            "seed-off.config",
            lambda t: t.replace(
                "# CONFIG_MEDIA_SUPPORT is not set",
                "# CONFIG_MEDIA_SUPPORT_EXTRA is not set"))
        self.assertTrue(any("MEDIA_SUPPORT" in e for e in errs))

    def test_duplicate_and_missing_mirror_fail(self):
        errs = self.mutated(
            "rodin-73-media-ext.config",
            lambda t: t + "# CONFIG_RC_CORE is not set\n")
        self.assertTrue(any("duplicado" in e for e in errs))
        cfgs = dict(self.cfgs)
        del cfgs["seed-off.config"]
        self.assertTrue(self.errors(cfgs))

    def test_dts_cec_node_fails(self):
        dts = {"mt6899.dtsi":
               'cec@0 { compatible = "vendor,cec"; };\n'}
        self.assertTrue(self.errors(dts=dts))
        self.assertTrue(self.errors(dts={}))


if __name__ == "__main__":
    unittest.main()
