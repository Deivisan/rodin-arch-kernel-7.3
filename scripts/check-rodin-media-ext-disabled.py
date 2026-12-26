#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: media/RC/CEC estrangeiro OFF no rodin 7.3.

NAO-FLASHABLE, HW=0. Rodin sem IR/CEC/tuner e sem pipeline de
camera: o seed arm64 ligava RC_CORE/BPF_LIRC_MODE2/LIRC/
RC_DECODERS/RC_DEVICES=y e IR_GPIO_CIR=m no defconfig e no
seed-off, CEC nao tinha pin nenhum (select de bridge HDMI
ligava CEC_CORE silencioso) e VIDEO_DEV/VIDEO_V4L2 so tinham
pin no fragmento de camera, sem espelho no defconfig/seed.
O checker de camera e orfao (mini-build nao o chama) e a
familia dele nao cobre RC_/LIRC/IR_/CEC_.

Regras (exit 2 em qualquer violacao, incl. arquivo ausente):
  * os 19 pins abaixo, off explicito exatamente 1x em cada
    espelho: rodin_defconfig, seed-off.config e o fragmento
    rodin-73-media-ext.config (linha ancorada; substring em
    comentario ou simbolo mais longo nao conta);
  * nenhum simbolo da familia ligado (=y/=m/valor) em
    rodin_defconfig nem em qualquer arch/arm64/configs/*.config:
    MEDIA_* (mas nao MEDIATEK), VIDEO_DEV, VIDEO_V4L2, V4L2_*,
    RC_*, LIRC*, BPF_LIRC*, IR_*, CEC_* e qualquer *_CEC/_CEC_*
    (substring: DRM_DISPLAY_DP_AUX_CEC nao escapa);
  * duplicado, linha de familia malformada (ex.: off com
    comentario no fim) e no/compatible cec/ir/lirc em
    mt6899*.dts(i) tambem falham fechado.
Uso: check-rodin-media-ext-disabled.py [--root DIR]
"""
import argparse
import pathlib
import re
import sys

PINS = (
    "MEDIA_SUPPORT", "MEDIA_CAMERA_SUPPORT", "MEDIA_CONTROLLER",
    "MEDIA_USB_SUPPORT", "MEDIA_PCI_SUPPORT",
    "MEDIA_PLATFORM_SUPPORT", "MEDIA_TEST_SUPPORT",
    "MEDIA_RADIO_SUPPORT", "MEDIA_SDR_SUPPORT",
    "VIDEO_DEV", "VIDEO_V4L2",
    "RC_CORE", "BPF_LIRC_MODE2", "LIRC", "RC_MAP",
    "RC_DECODERS", "RC_DEVICES", "IR_GPIO_CIR", "CEC_CORE",
)
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-media-ext.config")
FAMILY_RE = re.compile(
    r"^(?:MEDIA_|VIDEO_DEV$|VIDEO_V4L2$|V4L2_|RC_|LIRC|"
    r"BPF_LIRC|IR_|CEC_|.*_CEC(?:_|$)|.*_LIRC(?:_|$))")
SET_RE = re.compile(r"^CONFIG_([A-Za-z0-9_]+)=(.+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Za-z0-9_]+) is not set$")
DTS_RE = re.compile(
    r'compatible\s*=\s*"[^"]*(?:[,/-](?:cec|ir|lirc|rc)[,/-]|'
    r'(?:cec|ir-receiver|lirc)[^"]*)"'
    r"|(?<![\w-])(?:cec|ir-receiver|lirc|rc)@[\w.-]+\s*\{", re.I)


def check_cfg(text, label, errors, mirror=False):
    seen = {}
    if not text.strip():
        errors.append(f"{label}: arquivo vazio (fail closed)")
        return
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            # Linha da familia fora do formato ancorado nao e
            # pin nem off: e substring tentando passar.
            mm = re.match(r"#?\s*CONFIG_([A-Za-z0-9_]+)", line)
            if mm and FAMILY_RE.match(mm.group(1)):
                errors.append(
                    f"{label}:{lineno}: linha de familia "
                    f"malformada {line!r} (substring nao conta)")
            continue
        sym = m.group(1)
        val = m.group(2).strip() if SET_RE.match(line) else "n"
        if sym in seen:
            errors.append(f"{label}:{lineno}: CONFIG_{sym} "
                          "duplicado (fail closed)")
        seen[sym] = val
        if FAMILY_RE.match(sym) and val != "n":
            errors.append(
                f"{label}:{lineno}: CONFIG_{sym}={val} media/"
                "rc/cec estrangeiro ligado sem HW (HW=0)")
    if mirror:
        for sym in PINS:
            if seen.get(sym) != "n":
                errors.append(
                    f"{label}: pin '# CONFIG_{sym} is not set' "
                    f"ausente/ligado (={seen.get(sym)!r}), "
                    "espelho obrigatorio")


def check_texts(cfgs, dts_texts):
    """cfgs/dts_texts: {nome: texto}. Puro, p/ teste/mutacao."""
    errors = []
    for name in MIRRORS:
        if name not in cfgs:
            errors.append(f"configs: espelho {name} ausente "
                          "(fail closed)")
    for name, text in sorted(cfgs.items()):
        check_cfg(text, name, errors, mirror=name in MIRRORS)
    if not dts_texts:
        errors.append("dts: nenhum mt6899*.dts(i) (fail closed)")
    for name, text in sorted(dts_texts.items()):
        for m in DTS_RE.finditer(text):
            errors.append(f"{name}: no/compatible cec/ir/lirc "
                          f"{m.group(0)!r} sem HW (HW=0)")
    return errors


def check(root):
    cfg_dir = root / "arch/arm64/configs"
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    try:
        cfgs = {p.name: p.read_text()
                for p in sorted(cfg_dir.glob("*.config"))}
        cfgs["rodin_defconfig"] = \
            (cfg_dir / "rodin_defconfig").read_text()
        dts = {p.name: p.read_text()
               for p in sorted(dts_dir.glob("mt6899*.dts*"))
               if p.suffix in (".dts", ".dtsi")}
    except OSError as exc:
        return [f"entrada ilegivel: {exc} (fail closed)"]
    return check_texts(cfgs, dts)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=pathlib.Path,
                    default=pathlib.Path(__file__).resolve()
                    .parent.parent)
    args = ap.parse_args(argv)
    errors = check(args.root)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 2
    print(f"media-ext OFF OK: {len(PINS)} pins x{len(MIRRORS)} "
          "espelhos, familia MEDIA/RC/CEC desligada "
          "(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
