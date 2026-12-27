#!/usr/bin/env python3
"""Lane noite-0621/04: CCCI skeleton sidecar compile-only (7.3).

NAO-FLASHABLE, HW=0, sem flip: CONFIG_MTK_CCCI_MT6899 existe so
como pin off no fragmento skeleton (fora do rodin_defconfig) e o
mini-build compila o objeto avulso sem linkar no Image nem gerar
.ko. Mutantes em memoria removem cada peca e tem que reprovar.
Anti-orfa: nome casa tests/test_73_real_*.py do CI.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MINI = "scripts/ci/mini-build.sh"
INJECT = "scripts/ci/inject_mt6899_overlay.py"
FRAG = "arch/arm64/configs/rodin-73-modem-ccci-skeleton.config"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"

REQUIRED = {
    MINI: (
        '"MTK_CCCI_MT6899|drivers/misc/mediatek/ccci/'
        'Kconfig.mt6899-ccci|drivers/misc/mediatek/ccci/'
        'Makefile.mt6899-ccci|drivers/misc/mediatek/ccci/'
        'mtk-ccci-mt6899.c,drivers/misc/mediatek/ccci/'
        'mtk-ccci-mt6899.h"',
        'python3 "$ROOT/scripts/check-rodin-modem-ccci-skeleton.py"',
        'mkdir -p "$TREE/drivers/misc/mediatek/ccci"',
        '"$TREE/drivers/misc/mediatek/ccci/Makefile"',
        "\tdrivers/misc/mediatek/ccci/mtk-ccci-mt6899.o\n",
        'grep -q " mtk_ccci_mt6899_probe\\$" "$OUT/System.map"',
        'grep -qxF "# CONFIG_MTK_CCCI_MT6899 is not set" '
        '"$OUT/.config"',
        '-name "mtk-ccci-mt6899.ko"',
        'if [ "${#latent_c[@]}" -ne 22 ]; then',
        'echo "latentes OK: 21 simbolos desligados, 22 fontes',
    ),
    INJECT: (
        '"drivers/misc/mediatek/ccci/Kconfig.mt6899-ccci"',
        '"drivers/misc/mediatek/Kconfig", "MTK_CCCI_MT6899")',
        '"obj-y += ccci/"',
        '"obj-$(CONFIG_MTK_CCCI_MT6899)"',
        "\n    ensure_mediatek_misc_parent(tree)\n",
        'line = "obj-y += mediatek/"',
        'menu "MediaTek misc drivers"',
    ),
    FRAG: ("# CONFIG_MTK_CCCI_MT6899 is not set",),
}


def check_texts(texts):
    err = []
    for rel, needles in REQUIRED.items():
        for needle in needles:
            if needle not in texts[rel]:
                err.append(f"{rel}: ausente {needle!r}")
    # simbolo so no fragmento skeleton: fora do defconfig, nunca on
    if "MTK_CCCI_MT6899" in texts[DEFCONFIG]:
        err.append("defconfig: MTK_CCCI_MT6899 presente (flip/pin)")
    for rel in (FRAG, DEFCONFIG):
        if re.search(r"^CONFIG_MTK_CCCI_MT6899=[ym]$",
                     texts[rel], flags=re.M):
            err.append(f"{rel}: CCCI ligado")
    return err


def real_texts():
    return {rel: (ROOT / rel).read_text()
            for rel in (*REQUIRED, DEFCONFIG)}


class TestCcciDriverBuild(unittest.TestCase):
    def test_arvore_real_passa(self):
        self.assertEqual(check_texts(real_texts()), [])

    def test_mutantes_removem_cada_peca(self):
        for rel, needles in REQUIRED.items():
            for needle in needles:
                txt = real_texts()
                self.assertIn(needle, txt[rel])
                txt[rel] = txt[rel].replace(needle, "", 1)
                self.assertTrue(check_texts(txt),
                                f"mutante passou: {rel} {needle!r}")

    def test_mutante_flip_no_defconfig(self):
        txt = real_texts()
        txt[DEFCONFIG] += "CONFIG_MTK_CCCI_MT6899=m\n"
        self.assertTrue(check_texts(txt))

    def test_mutante_pin_no_defconfig(self):
        txt = real_texts()
        txt[DEFCONFIG] += "# CONFIG_MTK_CCCI_MT6899 is not set\n"
        self.assertTrue(check_texts(txt))

    def test_sem_skip_neste_arquivo(self):
        src = pathlib.Path(__file__).read_text()
        for token in ("skip" + "If", "skip" + "Unless",
                      "expected" + "Failure"):
            self.assertNotIn(token, src)


if __name__ == "__main__":
    unittest.main()
