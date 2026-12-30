#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: VDEC/VENC/VPU MT6899 (rodin 7.3) disabled. NAO-FLASHABLE.

Furo que isto fecha (main 0a52ed093fb8): nao ha no DTS vdec/venc/vpu,
os dominios HFRP VDE0/VDE1/VEN0/VEN1 (IDs 5..8) estao ausentes de
mt6899-scpsys.dtsi (HW-voter, sem mm-hw-ccf/mminfra-hwv), o defconfig
nao pina VIDEO_MEDIATEK_VCODEC/VPU off e o unico checker que citava
esses simbolos (check-rodin-camera-disabled.py, HARD_OFF) nao e
chamado pelo mini-build -- flip =y num fragmento passava o CI.

Ate driver+providers (clocks/power HWV/IOMMU-SMI/VPU firmware) com
prova de build na maquina de build local e OK do Deivison, e FAIL:
  * VIDEO_MEDIATEK_VCODEC/VPU/JPEG/MDP3 ou MEDIA_SUPPORT =y/=m em
    rodin_defconfig ou qualquer arch/arm64/configs/*.config;
  * pin explicito "is not set" ausente no defconfig ou no fragmento
    rodin-73-vcodec.config (off revisado, nao acidente savedefconfig);
  * qualquer no/compatible/label vdec/venc/vpu/vcodec/video-codec
    em mt6899*.dts*
    (nem disabled: sem reg/IRQ vendor conferido, no inventado mente;
    mvpu da APU nao e vpu de video e nao casa);
  * power-domain@5..8 (VDE0/VDE1/VEN0/VEN1) ou reg = <5..8> dentro
    de qualquer bloco hfrpsys (definicao ou reopen &hfrpsys; @5/@6 do
    SPM sao adsp-*, fora de escopo) ou referencia <&hfrpsys 5..8>
    (decimal, hex ou macro MT6899_POWER_DOMAIN_VDE*/VEN*, em qualquer
    posicao da lista power-domains) em qualquer mt6899*.dts*;
  * IDs VDE/VEN divergindo no dt-bindings/power/mediatek,mt6899-power.h;
  * este checker nao ser chamado por scripts/ci/mini-build.sh
    (checker orfao = o furo original).

Uso: check-rodin-vcodec-disabled.py [--root DIR] | [DIR]
Exit 0 = PASS, 2 = FAIL (entrada ilegivel tambem: fail closed).
"""
import pathlib
import re
import sys

HARD_OFF = ("MEDIA_SUPPORT", "VIDEO_MEDIATEK_VCODEC",
            "VIDEO_MEDIATEK_VPU", "VIDEO_MEDIATEK_JPEG",
            "VIDEO_MEDIATEK_MDP3")
EXPLICIT_OFF = HARD_OFF[1:]
SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")
# compatible e lista: examinar todas as strings, nao so a primeira
# (2a entrada "mediatek,mt6899-vdec" escapava = fail-open).
NODE_RE = re.compile(r"(?<![\w-])(?:vdec|venc|vpu|vcodec|"
                     r"video[-_]codec)[\w-]*\s*"
                     r"(?:@[\da-fA-Fx]+)?\s*\{|"
                     r"compatible\s*=\s*(?:\"[^\"]*\"\s*,\s*)*"
                     r"\"[^\"]*(?<![a-z0-9])"
                     r"(?:vdec|venc|vpu|vcodec|video[-_]codec)[^\"]*\"|"
                     r"(?<![\w-])(?:vdec|venc|vpu|vcodec|"
                     r"video[-_]codec)\w*\s*:\s*"
                     r"[\w@.-]+\s*\{", re.I)
# Qualquer posicao da lista e qualquer grafia do ID: decimal, hex ou
# macro do dt-bindings. <&hfrpsys N> so ocorre como power-domain.
PD_REF_RE = re.compile(r"<&\s*hfrpsys\s+(?:0x[5-8]|[5-8]|"
                       r"MT6899_POWER_DOMAIN_(?:VDE[01]|VEN[01]))\b")
PD_NODE_RE = re.compile(r"power-domain@(?:5|6|7|8)\s*\{")
# reg e o ID autoritativo (binding): unit-address divergente nao escapa.
PD_REG_RE = re.compile(r"\breg\s*=\s*<\s*(?:0x[5-8]|[5-8])\s*>")
WANT_IDS = {"MT6899_POWER_DOMAIN_VDE0": 5,
            "MT6899_POWER_DOMAIN_VDE1": 6,
            "MT6899_POWER_DOMAIN_VEN0": 7,
            "MT6899_POWER_DOMAIN_VEN1": 8}


def strip_comments(text):
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def block_body(text, open_brace):
    depth, i = 1, open_brace + 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[open_brace + 1:i - 1] if depth == 0 else None


def hfrpsys_bodies(text):
    """Corpos da definicao hfrpsys e de reopens &hfrpsys { ... }."""
    bodies, defined = [], False
    for m in re.finditer(r"(?<![\w-])hfrpsys\s*:\s*[\w@.-]+\s*\{|"
                         r"&hfrpsys\s*\{", text):
        body = block_body(text, m.end() - 1)
        if body is None:
            return None, False
        defined = defined or ":" in m.group(0)
        bodies.append(body)
    return bodies, defined


def check_cfg(text, label, errors, explicit=False):
    cfg = {}
    if not text.strip():
        errors.append(f"{label}: arquivo vazio")
        return
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            continue
        sym = m.group(1)
        val = m.group(2).strip() if SET_RE.match(line) else "n"
        if sym in cfg and sym in HARD_OFF:
            errors.append(f"{label}:{lineno}: CONFIG_{sym} duplicado")
        cfg[sym] = val
    for sym in HARD_OFF:
        if cfg.get(sym) in ("y", "m"):
            errors.append(f"{label}: CONFIG_{sym}={cfg[sym]} codec/VPU "
                          "on sem driver/provider (HW=0)")
    if explicit:
        for sym in EXPLICIT_OFF:
            if cfg.get(sym) != "n":
                errors.append(f"{label}: CONFIG_{sym} exige pin "
                              "explicito 'is not set'")


def check(root):
    errors = []
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    cfg_dir = root / "arch/arm64/configs"
    try:
        frags = sorted(cfg_dir.glob("*.config"))
        if not frags:
            errors.append("configs: nenhum *.config (fail closed)")
        check_cfg((cfg_dir / "rodin_defconfig").read_text(),
                  "rodin_defconfig", errors, explicit=True)
        if "rodin-73-vcodec.config" not in {f.name for f in frags}:
            errors.append("configs: rodin-73-vcodec.config ausente")
        for frag in frags:
            check_cfg(frag.read_text(), frag.name, errors,
                      explicit=frag.name == "rodin-73-vcodec.config")
        dts_files = sorted(dts_dir.glob("mt6899*.dts*"))
        if not dts_files:
            errors.append("dts: nenhum mt6899*.dts* (fail closed)")
        for f in dts_files:
            text = strip_comments(f.read_text())
            for m in NODE_RE.finditer(text):
                errors.append(f"{f.name}: no/compatible codec "
                              f"{m.group(0)!r} descrito sem reg/IRQ "
                              "vendor conferido (fail closed)")
            if PD_REF_RE.search(text):
                errors.append(f"{f.name}: power-domains <&hfrpsys "
                              "5..8> VDE/VEN sem dominio HWV")
            bodies, defined = hfrpsys_bodies(text)
            if bodies is None or (f.name == "mt6899-scpsys.dtsi"
                                  and not defined):
                errors.append(f"{f.name}: bloco hfrpsys "
                              "ausente/ilegivel (fail closed)")
            elif any(PD_NODE_RE.search(b) or PD_REG_RE.search(b)
                     for b in bodies):
                errors.append(f"{f.name}: power-domain VDE/VEN "
                              "(5..8) no hfrpsys sem "
                              "mm-hw-ccf/mminfra-hwv (HW-voter)")
        if "mt6899-scpsys.dtsi" not in {f.name for f in dts_files}:
            errors.append("dts: mt6899-scpsys.dtsi ausente")
        hdr = (root / "include/dt-bindings/power/"
               "mediatek,mt6899-power.h").read_text()
        for name, want in WANT_IDS.items():
            m = re.search(rf"#define\s+{name}\s+(\d+)\b", hdr)
            if not m or int(m.group(1)) != want:
                errors.append(f"mt6899-power.h: {name} != {want}")
        mini = (root / "scripts/ci/mini-build.sh").read_text()
        if "check-rodin-vcodec-disabled.py" not in mini:
            errors.append("mini-build.sh nao chama este checker "
                          "(checker orfao = furo original)")
    except OSError as exc:
        errors.append(f"entrada ilegivel: {exc} (fail closed)")
    return errors


def main(argv):
    args = [a for a in argv[1:] if a != "--root"]
    if len(args) > 1:
        print(__doc__, file=sys.stderr)
        return 2
    root = pathlib.Path(args[0]) if args else \
        pathlib.Path(__file__).resolve().parent.parent
    errors = check(root)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 2
    print("PASS: VDEC/VENC/VPU sem no DTS, dominios VDE/VEN ausentes, "
          "vcodec/vpu config off pinado (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
