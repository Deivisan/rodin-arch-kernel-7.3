#!/usr/bin/env python3
# Fail closed: Bluetooth estrangeiro/residual no rodin, Linux 7.3.
#
# NAO-FLASHABLE, HW=0.  O BT real do rodin e o consys MT6899
# (disabled, sem provider/firmware).  Na base 7f75f7fa so 18 BT_*
# estavam pinados off em rodin_defconfig/seed-off.config, o
# fragmento rodin-73-connsys.config so pinava BT (espelho furado) e
# 43 simbolos upstream (PIN v7.3.11: net/bluetooth + rfcomm/bnep/
# hidp + drivers/bluetooth) nao tinham pin nenhum: BT_BREDR/BT_LE_
# L2CAP_ECRED/BT_DEBUGFS ligam por default se BT flipar, e
# BT_HCIBTUSB_BCM/RTL, BT_MTKSDIO/MTKUART, BT_ATH3K, BT_INTEL_PCIE
# etc. entram por select/fragmento.  O checker connsys nao os via
# (FLIP_SYMBOLS manual, pin por substring) e era orfao: mini-build
# so chamava o checker de audio.  Mutacao provada na base:
# CONFIG_BT_MTK=y + CONFIG_BT_ATH3K=m + CONFIG_BT_INTEL_PCIE=y no
# defconfig -> connsys PASS exit 0.
#
# Aqui: os 61 BT/BT_* upstream pinados off, linha exata, exatamente
# 1x em cada um dos 3 espelhos (defconfig, seed, fragmento connsys);
# qualquer flip da familia BT(_*) em qualquer arch/arm64/configs/*
# reprova (espacos/trailing contam, filho futuro BT_FUTURO_X9
# reprova), sem falso positivo em BTRFS_FS/BLK_WBT/BLK_WBT_MQ.
# Pin em comentario maior, duplicado ou espelho ausente = FAIL.
#
# Usage: check-rodin-bt-ext-disabled.py [--root ROOT]
import argparse
import pathlib
import re
import sys

MIRRORS = [
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-connsys.config",
]
CONFIGS_DIR = "arch/arm64/configs"
PINNED_OFF = [
    "BT", "BT_RFCOMM", "BT_RFCOMM_TTY", "BT_HIDP",
    "BT_LE", "BT_LEDS", "BT_DEBUGFS", "BT_HCIBTUSB",
    "BT_HCIBTUSB_MTK", "BT_HCIBTSDIO", "BT_HCIUART", "BT_HCIUART_LL",
    "BT_HCIUART_BCM", "BT_HCIUART_QCA", "BT_HCIUART_MRVL", "BT_MRVL",
    "BT_MRVL_SDIO", "BT_NXPUART", "BT_BREDR", "BT_LE_L2CAP_ECRED",
    "BT_6LOWPAN", "BT_MSFTEXT", "BT_AOSPEXT", "BT_SELFTEST",
    "BT_SELFTEST_ECDH", "BT_SELFTEST_SMP", "BT_FEATURE_DEBUG", "BT_BNEP",
    "BT_BNEP_MC_FILTER", "BT_BNEP_PROTO_FILTER", "BT_INTEL", "BT_BCM",
    "BT_RTL", "BT_QCA", "BT_MTK", "BT_HCIBTUSB_AUTOSUSPEND",
    "BT_HCIBTUSB_POLL_SYNC", "BT_HCIBTUSB_BCM", "BT_HCIBTUSB_RTL", "BT_HCIUART_SERDEV",
    "BT_HCIUART_H4", "BT_HCIUART_NOKIA", "BT_HCIUART_BCSP", "BT_HCIUART_ATH3K",
    "BT_HCIUART_3WIRE", "BT_HCIUART_INTEL", "BT_HCIUART_RTL", "BT_HCIUART_AG6XX",
    "BT_HCIUART_AML", "BT_HCIBCM203X", "BT_HCIBCM4377", "BT_HCIBPA10X",
    "BT_HCIBFUSB", "BT_HCIVHCI", "BT_ATH3K", "BT_MTKSDIO",
    "BT_MTKUART", "BT_QCOMSMD", "BT_HCIRSI", "BT_VIRTIO",
    "BT_INTEL_PCIE",
]
FLIP_RE = re.compile(
    r"^CONFIG_(BT(?:_[A-Z0-9]+)*)\s*=\s*[ym](?:\s+#.*)?\s*$")


def check_texts(texts):
    """texts: {relpath: text} de todos os configs. [] = PASS."""
    errors = []
    for rel in MIRRORS:
        if rel not in texts:
            errors.append(f"espelho ausente: {rel}")
    for rel, text in sorted(texts.items()):
        for line in text.splitlines():
            m = FLIP_RE.match(line)
            if m:
                errors.append(f"CONFIG_{m.group(1)} ligado em {rel}")
    for rel in MIRRORS:
        if rel not in texts:
            continue
        lines = texts[rel].splitlines()
        for sym in PINNED_OFF:
            n = lines.count(f"# CONFIG_{sym} is not set")
            if n != 1:
                errors.append(
                    f"CONFIG_{sym} pin off {n}x em {rel} (esperado 1x)")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parents[1]))
    root = pathlib.Path(ap.parse_args(argv).root)
    cfg_dir = root / CONFIGS_DIR
    texts = {}
    if cfg_dir.is_dir():
        for cfg in sorted(cfg_dir.iterdir()):
            if cfg.is_file() and (cfg.suffix == ".config"
                                  or cfg.name == "rodin_defconfig"):
                texts[f"{CONFIGS_DIR}/{cfg.name}"] = cfg.read_text()
    errors = check_texts(texts)
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print(f"PASS: {len(PINNED_OFF)} BT/BT_* pinados off nos 3 espelhos, "
          "zero flip BT em arch/arm64/configs (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
