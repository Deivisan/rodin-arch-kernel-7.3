#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""VT/VT_CONSOLE=y + DRM_VKMS=m no rodin 7.3 (NAO-FLASHABLE, HW=0).

Regenerado contra c0393a9 a partir de port166/02-vkms. O modelo
antigo tinha FB=y; o HEAD tem FB/FB_EFI off (fbdev legado barrado
por check_defconfig_display_touch.py) e continua off aqui: VT da
/dev/tty* p/ getty do userspace Arch e VT_CONSOLE o console
virtual, sem fbcon (FRAMEBUFFER_CONSOLE fora de escopo, decisao
declarada). Display segue DRM (SIMPLEDRM=y); DRM_VKMS=m e KMS
virtual p/ teste DRM/QEMU/CI sem hardware, modulo fora do boot.
Console serial segue primario. Simbolo real e DRM_VKMS (nao
existe CONFIG_VKMS). Nao resolve Kconfig: olddefconfig/
savedefconfig na arvore pinada continuam pendentes no PC.

Uso: check-rodin-vt-vkms.py [--root <repo>]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import pathlib
import re
import sys

EXPECTED = {"VT": "y", "VT_CONSOLE": "y", "DRM_VKMS": "m"}
# Dependencias/estado do HEAD c0393a9 que nao podem regredir.
REQUIRED = {
    "DRM": "y",               # DRM_VKMS depende de DRM && MMU
    "DRM_SIMPLEDRM": "y",     # KMS real ja presente
    "INPUT_EVDEV": "y",       # evidencia de INPUT=y (VT usa input)
    "SERIAL_8250_CONSOLE": "y",  # console serial segue primario
    "FB": "n",                # fbdev legado off no HEAD, sem fbcon
    "FB_EFI": "n",
}
SOURCES = ("rodin_defconfig", "seed-off.config")
SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(\S+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def parse(text):
    out = {}
    for line in text.splitlines():
        m = SET_RE.match(line)
        if m:
            out.setdefault(m.group(1), []).append(m.group(2))
            continue
        m = OFF_RE.match(line)
        if m:
            out.setdefault(m.group(1), []).append("n")
    return out


def check_texts(texts):
    errors = []
    for name, text in texts.items():
        cfg = parse(text)
        if "VKMS" in cfg:
            errors.append(f"{name}: CONFIG_VKMS nao existe; "
                          "simbolo real e CONFIG_DRM_VKMS")
        for sym, want in {**EXPECTED, **REQUIRED}.items():
            if cfg.get(sym) != [want]:
                errors.append(f"{name}: CONFIG_{sym} esperado "
                              f"exatamente [{want!r}], obtido {cfg.get(sym)!r}")
        for sym, vals in cfg.items():
            if sym.startswith(("FB_", "FRAMEBUFFER")) and \
                    any(v in ("y", "m") for v in vals):
                errors.append(f"{name}: CONFIG_{sym}={vals} liga fbdev/"
                              "fbcon sem decisao declarada")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=pathlib.Path,
                    default=pathlib.Path(__file__).resolve().parent.parent)
    args = ap.parse_args()
    cfg_dir = args.root / "arch/arm64/configs"
    try:
        texts = {n: (cfg_dir / n).read_text() for n in SOURCES}
    except OSError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    errors = check_texts(texts)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS: VT=y VT_CONSOLE=y DRM_VKMS=m nas 2 fontes, "
          "FB/FB_EFI off, deps do HEAD intactas, sem duplicidade")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
