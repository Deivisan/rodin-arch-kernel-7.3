#!/usr/bin/env python3
"""Lane9 wifi-bt+gps+modem compile-only (NAO-FLASHABLE, HW=0).

Contrato: os esqueletos rodin_connsys_wifi_bt.c e rodin_gnss.c
declaravam compile-only mas nao tinham Kconfig/Makefile/inject/
OBJECTS -- nunca compilavam e o CI verde nao provava nada deles.
Wifi-bt principal compilava sem negativo pos-Image (.ko/System.map)
e wifi-bt/gps/modem podiam sair de OBJECTS em silencio.

Este teste trava, com mutacoes em memoria: fragmentos nos dirs
reais, inject, cp, LATENT, OBJECTS+assert, pins defconfig/seed/
fragmento, not-set exato no .config e negativos pos-Image dos
tres subsistemas (modem CCCI incluso).  Sem skip: ausente = FAIL.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

FILES = (
    "scripts/ci/mini-build.sh",
    "scripts/ci/inject_mt6899_overlay.py",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-wifi-bt.config",
    "arch/arm64/configs/rodin-73-gps-gate.config",
    "drivers/net/wireless/mediatek/rodin/Kconfig",
    "drivers/net/wireless/mediatek/rodin/Makefile",
    "drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c",
    "drivers/gnss/Kconfig.rodin-gnss",
    "drivers/gnss/Makefile.rodin-gnss",
    "drivers/gnss/rodin_gnss.c",
    "drivers/platform/rodin/Kconfig.rodin-conn-camera",
    "drivers/platform/rodin/Makefile.rodin-conn-camera",
)

NEEDLES = {
    "scripts/ci/mini-build.sh": (
        '"RODIN_CONNSYS_WIFI_BT|drivers/net/wireless/mediatek/rodin/Kconfig|'
        'drivers/net/wireless/mediatek/rodin/Makefile|'
        'drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c"',
        '"RODIN_GNSS|drivers/gnss/Kconfig.rodin-gnss|'
        'drivers/gnss/Makefile.rodin-gnss|drivers/gnss/rodin_gnss.c"',
        "drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c \\",
        "drivers/gnss/rodin_gnss.c; do",
        '"# CONFIG_RODIN_CONNSYS_WIFI_BT is not set"',
        '"# CONFIG_RODIN_GNSS is not set"',
        '"# CONFIG_MTK_WIFI_BT_MT6899 is not set"',
        "\tdrivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.o\n",
        "\tdrivers/gnss/rodin_gnss.o\n",
        # assert OBJECTS lane9 completa
        "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.o \\\n"
        "\tdrivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.o \\\n"
        "\tdrivers/gnss/rodin_gnss.o \\\n"
        "\tdrivers/gnss/rodin-gps-gate.o \\\n"
        "\tdrivers/gnss/rodin-gps-driver.o \\\n"
        "\tdrivers/misc/mediatek/ccci/mtk-ccci-mt6899.o; do",
        # negativos pos-Image wifi-bt/gnss/gps-gate + modem
        "for sym in mtk_wifi_bt_mt6899_data_valid mtk_wifi_mt6899_data \\\n"
        "\tmtk_bt_mt6899_data rodin_gps_gate_check; do",
        "for ko in mtk-wifi-bt-mt6899.ko rodin_connsys_wifi_bt.ko \\\n"
        "\trodin_gnss.ko; do",
        'grep -q " mtk_ccci_mt6899_probe\\$" "$OUT/System.map"',
        "latent_esperado_c=27",
        "latent_esperado_all=52",
        "checkpatch_esperado=76",
    ),
    "scripts/ci/inject_mt6899_overlay.py": (
        '"drivers/net/wireless/mediatek/rodin/Kconfig",',
        '"RODIN_CONNSYS_WIFI_BT", terminator=None)',
        '"obj-y += rodin/"',
        '"drivers/gnss/Kconfig.rodin-gnss",',
        '"drivers/gnss/Kconfig", "RODIN_GNSS",',
        '"drivers/gnss/Makefile.rodin-gnss",',
    ),
    "arch/arm64/configs/rodin_defconfig": (
        "# CONFIG_RODIN_CONNSYS_WIFI_BT is not set\n",
        "# CONFIG_RODIN_GNSS is not set\n",
    ),
    "arch/arm64/configs/seed-off.config": (
        "# CONFIG_RODIN_CONNSYS_WIFI_BT is not set\n",
        "# CONFIG_RODIN_GNSS is not set\n",
    ),
    "arch/arm64/configs/rodin-73-wifi-bt.config": (
        "# CONFIG_RODIN_CONNSYS_WIFI_BT is not set\n",
    ),
    "arch/arm64/configs/rodin-73-gps-gate.config": (
        "# CONFIG_RODIN_GNSS is not set\n",
    ),
    "drivers/net/wireless/mediatek/rodin/Kconfig": (
        "config RODIN_CONNSYS_WIFI_BT\n",
        "\tdepends on ARCH_MEDIATEK || COMPILE_TEST\n",
    ),
    "drivers/net/wireless/mediatek/rodin/Makefile": (
        "obj-$(CONFIG_RODIN_CONNSYS_WIFI_BT) += rodin_connsys_wifi_bt.o\n",
    ),
    "drivers/gnss/Kconfig.rodin-gnss": (
        "config RODIN_GNSS\n",
        "\tdepends on ARCH_MEDIATEK || COMPILE_TEST\n",
    ),
    "drivers/gnss/Makefile.rodin-gnss": (
        "obj-$(CONFIG_RODIN_GNSS) += rodin_gnss.o\n",
    ),
}

# Duplicar simbolo nos fragmentos platform/rodin = definicao dupla.
BANNED = {
    "drivers/platform/rodin/Kconfig.rodin-conn-camera": (
        "config RODIN_CONNSYS_WIFI_BT", "config RODIN_GNSS"),
    "drivers/platform/rodin/Makefile.rodin-conn-camera": (
        "rodin_connsys_wifi_bt.o", "rodin_gnss.o"),
    "drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c": (
        "request_firmware", "cfg80211_register", "hci_register_dev",
        "ioremap"),
    "drivers/gnss/rodin_gnss.c": (
        "request_firmware", "gnss_register_device", "ioremap"),
}


def check_texts(texts):
    errs = []
    for rel in FILES:
        if rel not in texts:
            errs.append(f"arquivo ausente: {rel}")
    if errs:
        return errs
    for rel, needles in NEEDLES.items():
        for needle in needles:
            if texts[rel].count(needle) != 1:
                errs.append(f"{rel}: esperado 1x {needle[:60]!r}, "
                            f"veio {texts[rel].count(needle)}")
    for rel, toks in BANNED.items():
        for tok in toks:
            if tok in texts[rel]:
                errs.append(f"{rel}: token proibido {tok}")
    # default y/m nos fragmentos novos liga sozinho: proibido
    for rel in ("drivers/net/wireless/mediatek/rodin/Kconfig",
                "drivers/gnss/Kconfig.rodin-gnss"):
        for line in texts[rel].splitlines():
            if line.strip() in ("default y", "default m"):
                errs.append(f"{rel}: default que liga sozinho")
    return errs


def load():
    return {rel: (ROOT / rel).read_text() for rel in FILES}


class Lane9CompileOnly(unittest.TestCase):
    def test_real_tree_passes(self):
        self.assertEqual(check_texts(load()), [])

    def test_mutations_fail(self):
        base = load()
        muts = []
        for rel, needles in NEEDLES.items():
            for needle in needles:
                muts.append((rel, needle, ""))
        muts += [
            ("drivers/platform/rodin/Kconfig.rodin-conn-camera",
             "config RODIN_CAMERA", "config RODIN_GNSS\nconfig RODIN_CAMERA"),
            ("drivers/gnss/Kconfig.rodin-gnss",
             "\tdepends on OF\n", "\tdepends on OF\n\tdefault y\n"),
            ("drivers/net/wireless/mediatek/rodin/Makefile",
             "obj-$(CONFIG_RODIN_CONNSYS_WIFI_BT)",
             "obj-y"),
            ("drivers/gnss/Makefile.rodin-gnss",
             "obj-$(CONFIG_RODIN_GNSS)", "obj-m"),
        ]
        for rel, old, new in muts:
            texts = dict(base)
            self.assertIn(old, texts[rel], f"mutante sem alvo: {rel}")
            texts[rel] = texts[rel].replace(old, new, 1)
            self.assertNotEqual(check_texts(texts), [],
                                f"mutacao passou: {rel} {old[:50]!r}")


if __name__ == "__main__":
    unittest.main()
