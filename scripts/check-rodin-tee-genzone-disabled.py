#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: TEE/GenZone + memoria segura MT6899 (rodin, 7.3).

NAO-FLASHABLE, HW=0, zero flash/reboot/UFS. O ATF/TEE e a memoria
segura sao do LK: o vendor DTS nao traz reg nenhum deles e o header
de mt6899-rodin.dts proibe descrever com reg inventado (duplicaria
a reserva que o LK injeta no live DT). Logo o estado seguro aqui e
AUSENCIA provada, nao um no disabled com endereco chutado:

 1. Nenhum token geniezone/genzone/gzvm/tzram/secure-memory/
    trusted-mem em nenhum .dts* (no, compatible, label ou prop),
    nem consumidor memory-region (consumer sem provider).
 2. reserved-memory: nenhum filho status="okay" (pool okay sem
    provider/driver = carve-out armado), nenhum &label de pool
    fora da definicao (flip via override), ranges fixos sem
    overlap entre si, e alloc-ranges so pode sobrepor range
    fixo com o pool disabled (overlap armado = FAIL).
 3. CONFIG_MTK_GZVM pinado off exato nos 3 espelhos TEE
    (rodin_defconfig, seed-off, power-failclosed) e no fragmento
    rodin-73-tee-genzone.config; qualquer CONFIG_*GENIEZONE* /
    *GENZONE* / *GZVM* / MTK_GZ* / *TRUSTED_MEM* / *SEC_HEAP* /
    *TZRAM* ligado ou malformado em qualquer config = FAIL.
    VIRTUALIZATION/KVM off no defconfig (provider do gzvm fora).
 4. Binding hypervisor/mediatek,geniezone-hyp.yaml disabled-only
    (status const disabled, sem reg/memory-region), sem chave
    extra/duplicada (topo, properties ou required: duplicar
    unevaluatedProperties ou somar property reabre o no) e
    wiring anti-orfao executavel: ci-guardas/mini-build tem que
    INVOCAR checker/teste via python3 em linha nao-comentario
    (comentar/echo/test -s = delegacao morta) e
    dt-binding-expected citar o binding em linha exata.

Arquivo ausente/vazio = FAIL, nunca skip.
Uso: check-rodin-tee-genzone-disabled.py [--root .]
"""
import argparse
import re
import sys
from pathlib import Path

DTS_DIR = "arch/arm64/boot/dts/mediatek"
CFG_DIR = "arch/arm64/configs"
BINDING = ("Documentation/devicetree/bindings/hypervisor/"
           "mediatek,geniezone-hyp.yaml")
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-power-failclosed.config",
           "rodin-73-tee-genzone.config")
FRAG_PINS = ("TEE", "OPTEE", "TRUSTED_KEYS_TEE", "MTK_GZVM")
DTS_BAN = re.compile(
    r"(?i)geniezone|genzone|gzvm|tzram|secure[-_]memory|"
    r"trusted[-_]mem|sec[-_]heap|memory-region")
CFG_BAN = re.compile(
    r"CONFIG_[A-Z0-9_]*(?:GENIEZONE|GENZONE|GZVM|TRUSTED_MEM|"
    r"SEC_HEAP|TZRAM)[A-Z0-9_]*|CONFIG_MTK_GZ[A-Z0-9_]*")
WIRING = {
    ".github/workflows/ci-guardas.yml": (
        "check-rodin-tee-genzone-disabled.py",
        "test_73_real_tee_genzone.py"),
    "scripts/ci/mini-build.sh": (
        "check-rodin-tee-genzone-disabled.py",),
    "scripts/ci/dt-binding-expected.txt": (
        "hypervisor/mediatek,geniezone-hyp.yaml",),
}


def read(root, rel, errors):
    p = root / rel
    if not p.is_file() or not p.read_text(errors="strict").strip():
        errors.append(f"{rel}: ausente/vazio (fail-closed, sem skip)")
        return ""
    return p.read_text(errors="strict")


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def cells(s):
    return [int(x, 0) for x in s.split()]


def u64(v, i):
    return (v[i] << 32) | v[i + 1]


def prop_range(props, name):
    m = re.search(rf"(?<![\w-]){name}\s*=\s*<([^>]*)>", props)
    if not m:
        return None
    v = cells(m.group(1))
    if len(v) != 4:
        return ("bad", name, v)
    return (u64(v, 0), u64(v, 2))


def check_dts(root, errors):
    dts_dir = root / DTS_DIR
    files = sorted(dts_dir.glob("*.dts*")) if dts_dir.is_dir() else []
    if not files:
        errors.append(f"{DTS_DIR}: nenhum .dts* (sem skip)")
        return
    texts = {f.name: strip_comments(f.read_text(errors="strict"))
             for f in files}
    for name, text in texts.items():
        for m in DTS_BAN.finditer(text):
            errors.append(
                f"{name}: token TEE/GenZone/memoria-segura "
                f"{m.group(0)!r} descrito sem reg medido do LK "
                f"(ausencia e o fail-closed; ver header do DTS)")
    rodin = texts.get("mt6899-rodin.dts", "")
    m = re.search(r"reserved-memory\s*\{", rodin)
    if not m:
        errors.append("mt6899-rodin.dts: reserved-memory ausente")
        return
    depth, i = 1, m.end()
    while depth and i < len(rodin):
        depth += {"{": 1, "}": -1}.get(rodin[i], 0)
        i += 1
    if depth:
        errors.append("mt6899-rodin.dts: reserved-memory sem fechar")
        return
    body = rodin[m.end():i - 1]
    fixed, alloc, labels = [], [], []
    for cm in re.finditer(r"(?:(\w+):\s*)?([\w@-]+)\s*\{([^{}]*)\};",
                          body):
        label, name, props = cm.groups()
        if label:
            labels.append(label)
        st = re.findall(r'status\s*=\s*"([^"]*)"', props)
        if any(s != "disabled" for s in st):
            errors.append(
                f"reserved-memory/{name}: status {st} (pool okay "
                f"sem provider/driver arma carve-out; disabled-only)")
        reg = prop_range(props, "reg")
        if reg:
            if reg[0] == "bad":
                errors.append(f"reserved-memory/{name}: reg malformado")
            else:
                fixed.append((name, reg))
        ar = prop_range(props, "alloc-ranges")
        if ar:
            if ar[0] == "bad":
                errors.append(
                    f"reserved-memory/{name}: alloc-ranges malformado")
            else:
                alloc.append((name, ar, st == ["disabled"]))
    for x in range(len(fixed)):
        for y in range(x + 1, len(fixed)):
            (n1, (b1, s1)), (n2, (b2, s2)) = fixed[x], fixed[y]
            if b1 < b2 + s2 and b2 < b1 + s1:
                errors.append(
                    f"reserved-memory: overlap fixo {n1} "
                    f"[{b1:#x},+{s1:#x}) x {n2} [{b2:#x},+{s2:#x})")
    for name, (b, s), disabled in alloc:
        for fname, (fb, fs) in fixed:
            if b < fb + fs and fb < b + s and not disabled:
                errors.append(
                    f"reserved-memory: alloc-ranges de {name} "
                    f"sobrepoe {fname} sem estar disabled "
                    f"(overlap armado)")
    for label in labels:
        for name, text in texts.items():
            if re.search(rf"&{label}\b", text):
                errors.append(
                    f"{name}: &{label} fora da definicao "
                    f"(flip/consumer de pool reservado)")


def check_configs(root, errors):
    cfg_dir = root / CFG_DIR
    files = sorted(p for p in cfg_dir.iterdir() if p.is_file()) \
        if cfg_dir.is_dir() else []
    if not files:
        errors.append(f"{CFG_DIR}: vazio (sem skip)")
        return
    for name in MIRRORS:
        text = read(root, f"{CFG_DIR}/{name}", errors)
        lines = text.splitlines()
        pin = "# CONFIG_MTK_GZVM is not set"
        if lines.count(pin) != 1:
            errors.append(f"{name}: {pin!r} x{lines.count(pin)} (quer 1)")
        if name == "rodin-73-tee-genzone.config":
            for sym in FRAG_PINS:
                p = f"# CONFIG_{sym} is not set"
                if lines.count(p) != 1:
                    errors.append(f"{name}: {p!r} x{lines.count(p)}")
        if name == "rodin_defconfig":
            for sym in ("VIRTUALIZATION", "KVM"):
                p = f"# CONFIG_{sym} is not set"
                if lines.count(p) != 1:
                    errors.append(
                        f"{name}: provider gzvm {p!r} "
                        f"x{lines.count(p)} (quer 1)")
    for p in files:
        for ln in p.read_text(errors="strict").splitlines():
            if ln.startswith("#") and "is not set" not in ln:
                continue  # comentario explicativo, nao atribuicao
            for m in CFG_BAN.finditer(ln):
                if ln != f"# {m.group(0)} is not set":
                    errors.append(
                        f"{p.name}: simbolo GenZone/memoria-segura "
                        f"nao pinado off: {ln.strip()}")


def check_binding_wiring(root, errors):
    text = read(root, BINDING, errors)
    for needle in ('const: mediatek,geniezone-hyp',
                   'const: disabled',
                   'unevaluatedProperties: false',
                   'status = "disabled"'):
        if needle not in text:
            errors.append(f"{BINDING}: falta {needle!r}")
    for bad in ('status = "okay"', "memory-region"):
        if bad in text:
            errors.append(f"{BINDING}: contem {bad!r} (disabled-only)")
    if re.search(r"(?m)^  reg:", text):
        errors.append(f"{BINDING}: propriedade reg (reg inventado)")
    # Chaves extras/duplicadas: substring nao basta. Duplicar
    # unevaluatedProperties (ultima vence no parser YAML) ou
    # somar property/required reabre o no disabled-only.
    top_allow = {"$id", "$schema", "title", "maintainers",
                 "description", "properties", "required",
                 "unevaluatedProperties", "examples"}
    seen_top, seen_prop, section = [], [], None
    for ln in text.splitlines():
        m = re.match(r"^([\$A-Za-z][\w$.-]*):", ln)
        if m:
            section = m.group(1)
            if section in seen_top:
                errors.append(f"{BINDING}: chave de topo duplicada "
                              f"{section!r} (contrabando YAML)")
            if section not in top_allow:
                errors.append(f"{BINDING}: chave de topo extra "
                              f"{section!r} (fora da allowlist)")
            seen_top.append(section)
            continue
        if section == "properties":
            pm = re.match(r"^  ([\w-]+):", ln)
            if pm and pm.group(1) in seen_prop:
                errors.append(
                    f"{BINDING}: property duplicada "
                    f"{pm.group(1)!r} (contrabando YAML)")
            if pm:
                seen_prop.append(pm.group(1))
            if pm and pm.group(1) not in ("compatible", "status"):
                errors.append(
                    f"{BINDING}: property extra {pm.group(1)!r} "
                    f"(so compatible/status; extra reabre o no)")
        elif section == "required":
            rm = re.match(r"^  - ([\w-]+)\s*$", ln)
            if rm and rm.group(1) not in ("compatible", "status"):
                errors.append(
                    f"{BINDING}: required extra {rm.group(1)!r} "
                    f"(so compatible/status)")
    if text.splitlines().count("unevaluatedProperties: false") != 1:
        errors.append(f"{BINDING}: unevaluatedProperties: false "
                      f"tem que ser linha unica exata")
    for rel, needles in WIRING.items():
        text = read(root, rel, errors)
        for needle in needles:
            # Delegacao morta nao conta: needle em comentario,
            # echo ou test -s nao executa nada (skip silencioso).
            if needle.endswith(".py"):
                live = any(needle in ln and "python3" in ln
                           and not ln.strip().startswith(
                               ("#", "echo ", "printf ", "test ",
                                "true", ":"))
                           for ln in text.splitlines())
            else:
                live = any(ln.strip() == needle
                           for ln in text.splitlines())
            if not live:
                errors.append(f"{rel}: wiring executavel ausente "
                              f"{needle!r} (comentado/echo/test "
                              f"= checker orfao, FAIL)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    errors = []
    check_dts(root, errors)
    check_configs(root, errors)
    check_binding_wiring(root, errors)
    if errors:
        print("FAIL tee-genzone:", *errors, sep="\n  ",
              file=sys.stderr)
        return 1
    print("tee-genzone OK: zero no/consumer GenZone-TEE no DTS, "
          "reserved-memory sem overlap armado e sem pool okay, "
          "MTK_GZVM off x4 espelhos, binding disabled-only ligado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
