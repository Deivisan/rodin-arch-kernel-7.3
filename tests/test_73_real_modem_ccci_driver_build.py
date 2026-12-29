#!/usr/bin/env python3
"""Lane noite-0621/04: CCCI skeleton sidecar compile-only (7.3).

NAO-FLASHABLE, HW=0, sem flip: CONFIG_MTK_CCCI_MT6899 existe so
como pin off no fragmento skeleton (fora do rodin_defconfig) e o
mini-build compila o objeto avulso sem linkar no Image nem gerar
.ko. Mutantes em memoria removem cada peca e tem que reprovar.
Anti-orfa: nome casa tests/test_73_real_*.py do CI.
"""
import hashlib
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MINI = "scripts/ci/mini-build.sh"
INJECT = "scripts/ci/inject_mt6899_overlay.py"
FRAG = "arch/arm64/configs/rodin-73-modem-ccci-skeleton.config"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
# Patch primario da serie (0134, lane04 noite-1035): antes dele o
# modem era a unica das 21 celulas sem primario e o build do
# driver so existia via inject/mini-build da overlay -- as
# agulhas acima nao provavam serie nem wiring. Sem flip.
PATCH = ("patches/rodin/"
         "0134-misc-mediatek-ccci-add-MT6899-modem-skeleton.patch")
SERIES = "patches/rodin/series"
SUMS = "patches/rodin/SHA256SUMS"
CI = ".github/workflows/ci-apply-check.yml"
PATCH_NEEDLES = (
    "Subject: [PATCH] misc: mediatek: ccci: add MT6899 modem",
    '+source "drivers/misc/mediatek/Kconfig"',
    "+obj-y\t\t\t\t+= mediatek/",
    '+source "drivers/misc/mediatek/ccci/Kconfig"',
    "+obj-$(CONFIG_MTK_CCCI_MT6899)\t+= ccci/",
    "+obj-$(CONFIG_MTK_CCCI_MT6899) += mtk-ccci-mt6899.o",
    "+config MTK_CCCI_MT6899",
    '+\tbool "MediaTek MT6899 CCCI modem skeleton (-ENODEV)"',
    "+# CONFIG_MTK_CCCI_MT6899 is not set",
    '+\tstatus = "disabled";',
    "+\treturn -ENODEV;",
)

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
        'latent_esperado_c=27',
        'latent_esperado_all=52',
        'checkpatch_esperado=76 # lane9: '
        '24 nomeados + 52 latentes .c+.h (wifi-bt rodin + gnss)',
        '# Latentes: 27 fontes / 25 simbolos',
        'echo "latentes OK: ${#LATENT[@]} simbolos desligados, '
        '${#latent_c[@]} fontes .c (${#latent_all[@]} .c+.h) '
        'com fragmento/obj-"',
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
    # ensure do pai mediatek: 2 chamadas exatas (ccci + gps);
    # presenca nao basta, remover uma nao pode passar
    if texts[INJECT].count(
            "\n    ensure_mediatek_misc_parent(tree)\n") != 2:
        err.append("inject: ensure_mediatek_misc_parent != 2x")
    # simbolo so no fragmento skeleton: fora do defconfig, nunca on
    if "MTK_CCCI_MT6899" in texts[DEFCONFIG]:
        err.append("defconfig: MTK_CCCI_MT6899 presente (flip/pin)")
    for rel in (FRAG, DEFCONFIG):
        if re.search(r"^CONFIG_MTK_CCCI_MT6899=[ym]$",
                     texts[rel], flags=re.M):
            err.append(f"{rel}: CCCI ligado")
    return err


def check_series(texts):
    err = []
    name = PATCH.rsplit("/", 1)[1]
    if texts[SERIES].splitlines().count(name) != 1:
        err.append("series: 0134 modem-ccci ausente/duplicado")
    for needle in PATCH_NEEDLES:
        if needle not in texts[PATCH]:
            err.append(f"0134: ausente {needle!r}")
    # contagens exatas: agulha presente nao basta (disabled x3;
    # remover 1 dos 3 nos nao pode passar)
    for needle, want in (('+\tstatus = "disabled";', 3),
                         ("+\treturn -ENODEV;", 1),
                         ("+config MTK_CCCI_MT6899", 1)):
        got = texts[PATCH].count(needle)
        if got != want:
            err.append(f"0134: {needle!r} x{got} != x{want}")
    # sem flip dentro do patch: nem okay, nem default, nem =y/=m
    for pat in (r'status\s*=\s*"okay"', r"^\+\s*default\s+[ym]\b",
                r"^\+CONFIG_MTK_CCCI_MT6899=[ym]$",
                r"MODULE_DEVICE_TABLE"):
        if re.search(pat, texts[PATCH], flags=re.M):
            # MODULE_DEVICE_TABLE so pode aparecer na prosa negada
            if pat == "MODULE_DEVICE_TABLE" and \
                    "+MODULE_DEVICE_TABLE" not in texts[PATCH]:
                continue
            err.append(f"0134: flip/autoload {pat!r}")
    sha = hashlib.sha256(texts[PATCH].encode()).hexdigest()
    if f"{sha}  {name}" not in texts[SUMS].splitlines():
        err.append("SHA256SUMS: 0134 ausente/hash divergente")
    # gate 21/21 nas 4 invocacoes (principal + 3 mutacoes P5);
    # contagem exata, remover modem de uma so nao passa
    if texts[CI].count("audio,modem-ccci,wifi-bt") != 4:
        err.append("ci-apply-check: gate modem-ccci != 4 invocacoes")
    if "013[45]-.*ccci" not in texts[CI]:
        err.append("ci-apply-check: mutacao P5 0134+0135 ausente")
    return err


def _refresh_sums(txt):
    name = PATCH.rsplit("/", 1)[1]
    sha = hashlib.sha256(txt[PATCH].encode()).hexdigest()
    txt[SUMS] = re.sub(rf"^[0-9a-f]{{64}}  {re.escape(name)}$",
                       f"{sha}  {name}", txt[SUMS], flags=re.M)
    return txt


def real_series_texts():
    return {rel: (ROOT / rel).read_text()
            for rel in (PATCH, SERIES, SUMS, CI)}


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

    def test_patch_primario_0134_na_serie(self):
        self.assertEqual(check_series(real_series_texts()), [])

    def test_mutantes_patch_primario(self):
        base = real_series_texts()
        for needle in PATCH_NEEDLES:
            txt = dict(base)
            self.assertIn(needle, txt[PATCH])
            txt[PATCH] = txt[PATCH].replace(needle, "", 1)
            self.assertTrue(check_series(_refresh_sums(txt)),
                            f"mutante passou: 0134 {needle!r}")
        for rel, needle in ((SERIES, PATCH.rsplit("/", 1)[1]),
                            (CI, "audio,modem-ccci,wifi-bt"),
                            (CI, "013[45]-.*ccci")):
            txt = dict(base)
            txt[rel] = txt[rel].replace(needle, "", 1)
            self.assertTrue(check_series(txt),
                            f"mutante passou: {rel} {needle!r}")

    def test_mutantes_flip_no_patch(self):
        for flip in ('+\tstatus = "okay";\n',
                     "+\tdefault y\n",
                     "+CONFIG_MTK_CCCI_MT6899=y\n",
                     "+MODULE_DEVICE_TABLE(of, x);\n"):
            txt = real_series_texts()
            txt[PATCH] += flip
            self.assertTrue(check_series(_refresh_sums(txt)),
                            f"flip passou: {flip!r}")

    def test_sem_skip_neste_arquivo(self):
        src = pathlib.Path(__file__).read_text()
        for token in ("skip" + "If", "skip" + "Unless",
                      "expected" + "Failure"):
            self.assertNotIn(token, src)


if __name__ == "__main__":
    unittest.main()
