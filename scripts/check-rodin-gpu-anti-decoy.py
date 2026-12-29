#!/usr/bin/env python3
"""Checker anti-decoy da GPU Mali MT6899 (rodin, kernel 7.3).

NAO-FLASHABLE / HW=0: valida apenas texto DTS/config offline. Nao
autoriza flash, reboot, troca de slot, escrita em UFS nem playback.

Motivo: check-rodin-gpu-mali-disabled.py pina o no canonico
`gpu: gpu@13000000` (compatible Panthor, disabled, sem providers) e
o override `&gpu` do board, mas um DECOY passa ao lado dele sem
tocar no no canonico (provado por mutante contra o checker atual):

  * segundo no `mali@13000000` (mesmo MMIO) com
    compatible "arm,mali-valhall" (JM = Panfrost, geracao errada),
    status "okay" e clocks/mali-supply inventados, no rodin.dts,
    no proprio mt6899-gpu.dtsi ou num terceiro .dtsi -- a varredura
    de terceiros so procura &gpu/gpu@13000000/mediatek,mt6899-mali;
  * overlay `fragment@N { target = <&gpu>; __overlay__ { status =
    "okay"; ... } }` ou target-path p/ mali@13000000 no board (o
    &gpu legitimo disabled continua la, o flip vai no overlay);
  * arquivo .dtso na pasta DTS (a varredura atual so le .dts/.dtsi);
  * CONFIG_DRM_PANFROST=y num defconfig vizinho
    (arch/arm64/configs/*_defconfig nao e *.config nem o
    rodin_defconfig pinado) ou PANTHOR=y em fragmento de subpasta.

Este checker varre a pasta DTS inteira (recursivo, .dts/.dtsi/.dtso)
e TODOS os arquivos de arch/arm64/configs (recursivo, qualquer
nome) e reprova:

  * qualquer no gpu/mali (nome, unit-address 13000000, reg base
    0x13000000 ou compatible com "mali") que nao seja o unico no
    canonico em mt6899-gpu.dtsi -- decoy, copia ou segundo no;
  * no canonico fora do pin: compatible != ("mediatek,mt6899-mali",
    "arm,mali-valhall-csf") (Panthor, nunca Panfrost/Lima),
    status != "disabled", ou qualquer provider direto (clocks,
    clock-names, *-supply de qualquer nome, assigned-*, resets,
    power-domains, iommus, operating-points*, opp-*, memory-region)
    -- provider inventado com nome alternativo tambem reprova;
  * compatible Mali de geracao errada em qualquer no
    (arm,mali-valhall sem -csf, midgard, bifrost, utgard, generico
    mediatek,mali): CSF e Panthor, JM/Utgard nao bindam aqui;
  * &gpu fora do mt6899-rodin.dts, &gpu no board com algo alem de
    status="disabled", referencia &{/...gpu|mali...};
  * fragment@/__overlay__/target/target-path na pasta DTS do board
    (overlay e flip fora do no auditado; se um dia houver overlay
    legitimo de outro device, este gate e atualizado junto);
  * CONFIG_DRM_PANFROST/LIMA ligado (=y ou =m) ou
    CONFIG_DRM_PANTHOR=y em qualquer arquivo de configs/
    (Panthor so =m enquanto o no esta disabled sem providers).

Comentarios sao removidos antes da analise (mali em comentario nao
conta nem reprova). Scan vazio ou no canonico ausente = FAIL
(fail-closed, nao skip).

Uso: check-rodin-gpu-anti-decoy.py [--dts-dir <pasta mediatek>]
     [--configs-dir <arch/arm64/configs>]
Exit: 0 = PASS, 1 = FAIL (violacao), 2 = uso/IO.
"""
import argparse
import re
import sys
from pathlib import Path

CANONICAL_FILE = "mt6899-gpu.dtsi"
BOARD_FILE = "mt6899-rodin.dts"
EXPECTED_COMPATIBLE = ["mediatek,mt6899-mali", "arm,mali-valhall-csf"]
# Geracoes erradas: JM (Panfrost) e Utgard (Lima) nao sao CSF.
WRONG_GEN = ("arm,mali-valhall\"", "arm,mali-midgard", "arm,mali-bifrost",
             "arm,mali-utgard", "arm,mali-t6", "arm,mali-t7",
             "arm,mali-t8", "mediatek,mali\"")
PROVIDER_RE = re.compile(
    r"^(clocks|clock-names|assigned-clocks|assigned-clock-parents|"
    r"assigned-clock-rates|resets|reset-names|power-domains|iommus|"
    r"operating-points.*|opp-.*|memory-region|.*-supply)$")
NODE_RE = re.compile(
    r"(?:(?P<label>[A-Za-z_][\w-]*)\s*:\s*)?"
    r"(?P<name>[A-Za-z_][\w.-]*)(?:@(?P<unit>[0-9a-fA-F]+))?\s*\{")
REF_RE = re.compile(r"&(?P<label>[A-Za-z_][\w-]*)\s*\{|&\{(?P<path>[^}]*)\}\s*\{")
STRING_RE = re.compile(r'"([^"]*)"')
PROP_RE = re.compile(r"(?m)^\s*([A-Za-z_#][\w#.-]*)\s*(?:=|;)")


def strip_comments(text):
    """Remove /* */ e // fora de strings."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = text.find('"', i + 1)
            j = n if j < 0 else j + 1
            out.append(text[i:j])
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _body(text, open_idx):
    """Corpo entre chaves a partir de text[open_idx] == '{'."""
    depth, i, n = 0, open_idx, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = text.find('"', i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1:i]
        i += 1
    return None


def _direct(body):
    """Props diretas: corpo sem sub-nos {...} (filho nao e prop)."""
    out, i, n = [], 0, len(body)
    while i < n:
        if body[i] == "{":
            inner = _body(body, i)
            if inner is None:
                break
            i += len(inner) + 2
            out.append(" <subnode>; ")
        elif body[i] == '"':
            j = body.find('"', i + 1)
            j = n if j < 0 else j + 1
            out.append(body[i:j])
            i = j
        else:
            out.append(body[i])
            i += 1
    return "".join(out)


def _props(direct):
    """{nome: [valores]} das props diretas de um no."""
    props = {}
    for stmt in direct.split(";"):
        m = re.match(r"\s*([A-Za-z_#][\w#.-]*)\s*(?:=(.*))?$",
                     stmt, re.DOTALL)
        if m and m.group(1) not in ("<subnode>",):
            props.setdefault(m.group(1), []).append(
                (m.group(2) or "").strip())
    return props


def _providers(props):
    return sorted(p for p in props if PROVIDER_RE.match(p))


def validate(dts_texts, config_texts):
    """dts_texts/config_texts: {nome: texto}. Retorna lista de erros."""
    errs = []
    if not dts_texts:
        errs.append("dts: scan vazio (fail-closed)")
    if not config_texts:
        errs.append("configs: scan vazio (fail-closed)")

    canonical = 0
    for name in sorted(dts_texts):
        base = Path(name).name
        clean = strip_comments(dts_texts[name])

        # Overlay: flip fora do no auditado.
        for pat, what in ((r"\bfragment@[\w-]*\s*\{", "fragment@"),
                          (r"\b__overlay__\s*\{", "__overlay__")):
            if re.search(pat, clean):
                errs.append(f"{name}: {what} proibido na pasta DTS "
                            "(overlay flipa o no sem tocar no canonico)")
        for m in re.finditer(r'target-path\s*=\s*"([^"]*)"', clean):
            if re.search(r"gpu|mali|13000000", m.group(1), re.I):
                errs.append(f"{name}: target-path {m.group(1)!r} "
                            "aponta p/ GPU (overlay decoy)")
        if re.search(r"\btarget\s*=\s*<\s*&gpu\b", clean):
            errs.append(f"{name}: target=<&gpu> proibido (overlay decoy)")

        # Referencias &label { ... } e &{/path} { ... }.
        for m in REF_RE.finditer(clean):
            body = _body(clean, m.end() - 1)
            if m.group("path") is not None:
                if re.search(r"gpu|mali|13000000", m.group("path"), re.I):
                    errs.append(f"{name}: referencia &{{{m.group('path')}}} "
                                "proibida (flip por path)")
                continue
            if m.group("label") != "gpu":
                continue
            if base != BOARD_FILE:
                errs.append(f"{name}: &gpu fora de {BOARD_FILE} "
                            "(override escondido)")
                continue
            props = _props(_direct(body or ""))
            extra = sorted(set(props) - {"status"})
            if extra:
                errs.append(f"{name}: &gpu com {extra} alem de status "
                            "(provider inventado no board)")
            vals = props.get("status", [])
            if len(vals) != 1 or STRING_RE.findall(vals[0]) != ["disabled"]:
                errs.append(f"{name}: &gpu status deve ser exatamente "
                            '"disabled" enquanto sem providers')

        # Nos: qualquer gpu/mali que nao seja o canonico e decoy.
        for m in NODE_RE.finditer(clean):
            if m.start() > 0 and clean[m.start() - 1] == "&":
                continue  # &label { ... } e referencia, nao definicao
            body = _body(clean, m.end() - 1)
            if body is None:
                errs.append(f"{name}: chaves desbalanceadas perto de "
                            f"{m.group('name')}")
                continue
            direct = _direct(body)
            props = _props(direct)
            compat = []
            for v in props.get("compatible", []):
                compat += STRING_RE.findall(v)
            mali_compat = [c for c in compat if "mali" in c.lower()]
            reg_base = bool(re.search(
                r"\breg\s*=\s*<\s*(?:0x0+|0)\s+0x13000000\b", direct))
            # Nome exato: thermal gpu0/gpu0-trip nao e o device GPU.
            gpuish = (m.group("name").lower() in ("gpu", "mali")
                      or (m.group("unit") or "").lower() == "13000000"
                      or bool(mali_compat) or reg_base)
            if not gpuish:
                continue
            is_canonical = (base == CANONICAL_FILE
                            and m.group("label") == "gpu"
                            and m.group("name") == "gpu"
                            and (m.group("unit") or "") == "13000000")
            prov = _providers(props)
            if not is_canonical:
                errs.append(
                    f"{name}: no decoy {m.group(0).strip()} "
                    f"compatible={compat} providers={prov} -- unico no "
                    f"GPU permitido e gpu: gpu@13000000 em "
                    f"{CANONICAL_FILE} (disabled, Panthor, sem "
                    "clocks/supply inventados)")
                continue
            canonical += 1
            if compat != EXPECTED_COMPATIBLE:
                errs.append(f"{name}: compatible canonico {compat} != "
                            f"{EXPECTED_COMPATIBLE} (Panthor CSF, "
                            "nunca Panfrost/Lima)")
            vals = props.get("status", [])
            if len(vals) != 1 or STRING_RE.findall(vals[0]) != ["disabled"]:
                errs.append(f"{name}: no canonico status deve ser "
                            'exatamente "disabled" (sem providers/GPUEB)')
            if prov:
                errs.append(f"{name}: no canonico disabled com "
                            f"providers {prov} (clocks/supply "
                            "inventados; vendor vai via GPUEB)")
            if "<subnode>" in direct:
                errs.append(f"{name}: sub-no dentro do no canonico "
                            "(opp-table/child decoy)")

        # Compatible de geracao errada em qualquer lugar do arquivo
        # (mesmo fora de no gpuish parseado).
        for wrong in WRONG_GEN:
            if wrong in clean:
                errs.append(f"{name}: compatible de geracao errada "
                            f"{wrong} (Panfrost/Lima; CSF e Panthor)")

    if dts_texts and canonical != 1:
        errs.append(f"dts: no canonico gpu@13000000 veio {canonical}x, "
                    "esperado exatamente 1x (ausente ou duplicado)")

    for name in sorted(config_texts):
        for line in config_texts[name].splitlines():
            m = re.match(r"CONFIG_DRM_(PANFROST|LIMA)=(\S+)", line)
            if m:
                errs.append(f"configs/{name}: CONFIG_DRM_{m.group(1)}="
                            f"{m.group(2)} proibido (geracao errada; "
                            "Valhall CSF e Panthor)")
            if re.match(r"CONFIG_DRM_PANTHOR=y\b", line):
                errs.append(f"configs/{name}: CONFIG_DRM_PANTHOR=y "
                            "proibido com no disabled sem providers "
                            "(so =m)")
    return errs


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path(__file__).resolve().parent.parent
    ap.add_argument("--dts-dir",
                    default=str(root / "arch/arm64/boot/dts/mediatek"))
    ap.add_argument("--configs-dir",
                    default=str(root / "arch/arm64/configs"))
    args = ap.parse_args(argv[1:])
    dts_dir, cfg_dir = Path(args.dts_dir), Path(args.configs_dir)
    if not dts_dir.is_dir() or not cfg_dir.is_dir():
        print("FAIL dts-dir/configs-dir ausente (fail-closed)")
        return 2
    try:
        dts = {str(p.relative_to(dts_dir)): p.read_text(encoding="utf-8")
               for p in sorted(dts_dir.rglob("*"))
               if p.is_file() and p.suffix in (".dts", ".dtsi", ".dtso")}
        cfg = {str(p.relative_to(cfg_dir)): p.read_text(encoding="utf-8")
               for p in sorted(cfg_dir.rglob("*")) if p.is_file()}
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL ilegivel ({exc.__class__.__name__})")
        return 2
    errs = validate(dts, cfg)
    if errs:
        print("FAIL gpu-anti-decoy (NAO-FLASHABLE)")
        for e in errs:
            print(f"  - {e}")
        return 1
    print(f"PASS gpu-anti-decoy: 1 no canonico disabled/Panthor, "
          f"0 decoy/overlay/Panfrost ({len(dts)} DTS, {len(cfg)} configs)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
