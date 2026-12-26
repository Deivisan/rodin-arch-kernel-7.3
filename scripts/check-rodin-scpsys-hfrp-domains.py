#!/usr/bin/env python3
"""Gate fail-closed: tabela de dominios SCPSYS/HFRP MT6899 (7.3 rodin).

NAO-FLASHABLE, HW=0, ENABLE_ALLOWED=0. Zero flash/UFS/DL0: este checker
so le fontes reais e recusa qualquer caminho que ligue dominio:

  include/dt-bindings/power/mediatek,mt6899-power.h   (IDs vendor)
  drivers/pmdomain/mediatek/mt6899-pm-domains.h       (tabela ctl/HWV)
  arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi     (nos filhos)
  arch/arm64/boot/dts/mediatek/mt6899*.dts*           (consumidores)

Complementa check-rodin-emi-busprot.py (bp_table/regmaps): aqui o alvo
e a coerencia da tabela de dominios em si.

FAIL se:
  - MT6899_SCPSYS_ENABLE_ALLOWED != 0, ou scpsys/hfrpsys sem
    status = "disabled" (definicao ou override &label), ou reg/unit
    divergentes, ou #power-domain-cells != 1;
  - IDs nao-contiguos (SPM 0..6/NR 7, HFRP 0..24/NR 25) ou nome da
    tabela != nome derivado do define (PERI_USB0 -> peri-usb0);
  - particao HFRP quebrada: direct-ctl (17) + HW-voter (7) + hole
    mm-infra (0) tem que cobrir 0..24 sem sobreposicao; SPM tem que
    ter os 7 dominios direct-ctl, sem hole;
  - ctl_offs duplicado/desalinhado/fora do reg 0x1000, pwr_sta_offs
    ou pwr_sta2nd_offs != ctl_offs (modelo IS_PWR_CON_ON vendor),
    sta_mask/sta2nd_mask != BIT(30)/BIT(31);
  - HWV: shift duplicado ou >= 32, offsets set/clr/done/en/set_sta/
    clr_sta divergentes entre dominios (mesmo regmap mm-hw-ccf);
  - DTS: filho power-domain@unit com unit != reg, conjunto de filhos
    != conjunto direct-ctl da tabela (HWV/mm-infra exposto = FAIL),
    ou aninhamento de subdominio divergente do vendor
    (adsp-ao>adsp-infra>adsp-top-dormant, isp-main>{traw,dip1},
     cam-main>{mraw,suba,subb,subc}, cam-ccu>cam-ccu-ao);
  - consumidor referenciando provider disabled:
    power-domains = <&scpsys ID> ou <&hfrpsys ID> em qualquer
    mt6899*.dts* (inclui peri-audio: nada de rota p/ DL0), salvo
    consumidor cujo status proprio (nivel do no, nao de filho)
    seja exatamente "disabled": no disabled e inerte, nao proba
    nem pede dominio (ex.: shape de display, stub local +
    mutex/ovl disabled, IDs reais 21/22). Sem status proprio o
    default DT e okay = FAIL; status de filho nao mascara pai.
    Independente do status, ID tem que ser filho direct-ctl
    exposto: HWV/hole/inventado/ausente = FAIL mesmo disabled.

Exit 0 = pass, 1 = gate violado, 2 = entrada ruim. Somente leitura.
"""
import argparse
import re
import sys
from pathlib import Path

BINDINGS = "include/dt-bindings/power/mediatek,mt6899-power.h"
HEADER = "drivers/pmdomain/mediatek/mt6899-pm-domains.h"
SCPSYS_DTSI = "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
DTS_DIR = "arch/arm64/boot/dts/mediatek"

SPM_IDS = list(range(7))
HFRP_IDS = list(range(25))
HFRP_HOLE = {0}                      # mm-infra: regmap mminfra-hwv
HFRP_HWV = {1, 5, 6, 7, 8, 9, 18}    # isp-vcore, vde*, ven*, cam-vcore, dis1
# pai -> filhos aninhados no DTS (IDs), por controlador
NESTING = {
    "scpsys": {4: {5}, 5: {6}},
    "hfrpsys": {2: {3, 4}, 10: {11, 12, 13, 14}, 15: {16}},
}
CONTROLLERS = {  # label -> (compatible, reg base)
    "scpsys": ("mediatek,mt6899-power-controller", 0x1C001000),
    "hfrpsys": ("mediatek,mt6899-hfrp-power-controller", 0x1163E000),
}


class BadInput(Exception):
    pass


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def read(root, rel):
    p = root / rel
    if not p.is_file():
        raise BadInput(f"missing: {rel}")
    t = p.read_text(encoding="utf-8", errors="strict")
    if not t.strip():
        raise BadInput(f"empty: {rel}")
    return t


def parse_defines(text):
    """define MT6899_POWER_DOMAIN_X n -> {suffix: n}; NR separados."""
    doms, nrs = {}, {}
    for name, val in re.findall(
            r"#define\s+(MT6899_\w+)\s+(\d+)\s*$", text, flags=re.M):
        if name.startswith("MT6899_POWER_DOMAIN_"):
            doms[name[len("MT6899_POWER_DOMAIN_"):]] = int(val)
        elif name.endswith("_POWER_DOMAIN_NR"):
            nrs[name] = int(val)
    return doms, nrs


def split_tables(text):
    """Fatias do header por array, p/ nao misturar SPM/HFRP/HWV."""
    marks = [(m.start(), m.group(1)) for m in re.finditer(
        r"static const struct scpsys_(?:hwv_)?domain_data\s+(\w+)\[\]",
        text)]
    if len(marks) != 3:
        raise BadInput(f"esperadas 3 tabelas de dominio, achei {len(marks)}")
    out = {}
    for i, (pos, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        out[name] = text[pos:end]
    return out


def parse_direct(slice_text):
    """[MT6899_POWER_DOMAIN_X] = { .name=.., .ctl_offs=.. } ou macro."""
    entries = {}
    for suffix, body in re.findall(
            r"\[MT6899_POWER_DOMAIN_(\w+)\]\s*=\s*\{(.*?)\n\t\},",
            slice_text, flags=re.S):
        e = {"macro": False}
        m = re.search(r'\.name\s*=\s*"([^"]+)"', body)
        e["name"] = m.group(1) if m else None
        for field in ("ctl_offs", "pwr_sta_offs", "pwr_sta2nd_offs"):
            m = re.search(rf"\.{field}\s*=\s*(0x[0-9a-fA-F]+|\d+)", body)
            e[field] = int(m.group(1), 0) if m else None
        e["sta"] = bool(re.search(r"\.sta_mask\s*=\s*MT6899_PWR_ACK\b", body))
        e["sta2nd"] = bool(re.search(
            r"\.sta2nd_mask\s*=\s*MT6899_PWR_ACK_2ND\b", body))
        entries[suffix] = e
    for suffix, name, ctl in re.findall(
            r'\[MT6899_POWER_DOMAIN_(\w+)\]\s*=\s*\n?\s*'
            r'MT6899_HFRP_DOMAIN\("([^"]+)",\s*(0x[0-9a-fA-F]+)\)',
            slice_text):
        c = int(ctl, 16)
        entries[suffix] = {"macro": True, "name": name, "ctl_offs": c,
                           "pwr_sta_offs": c, "pwr_sta2nd_offs": c,
                           "sta": True, "sta2nd": True}
    return entries


def parse_hwv(slice_text):
    entries = {}
    for suffix, name, shift in re.findall(
            r'\[MT6899_POWER_DOMAIN_(\w+)\]\s*=\s*\n?\s*'
            r'MT6899_HWV_DOMAIN\("([^"]+)",\s*(\d+)\)', slice_text):
        entries[suffix] = {"name": name, "shift": int(shift)}
    return entries


def parse_dts_children(text):
    """{label: {reg_id: parent_id|None}} + props do controlador."""
    clean = strip_comments(text)
    result, props = {}, {}
    for label, (compat, base) in CONTROLLERS.items():
        m = re.search(rf"\b{label}:\s*power-controller@([0-9a-fA-F]+)\s*\{{",
                      clean)
        if not m:
            raise BadInput(f"controlador {label} nao encontrado no DTSI")
        unit = int(m.group(1), 16)
        # corpo do no: balanceia chaves a partir da abertura
        depth, i = 0, m.end() - 1
        start = i
        while i < len(clean):
            depth += {"{": 1, "}": -1}.get(clean[i], 0)
            if depth == 0:
                break
            i += 1
        body = clean[start:i + 1]
        # props do controlador ficam antes do 1o filho; status de
        # filho/syscon vizinho nao pode valer pelo controlador
        head = body.split("power-domain@", 1)[0]
        reg = re.search(r"\breg\s*=\s*<0\s+(0x[0-9a-fA-F]+)\s+0\s+"
                        r"(0x[0-9a-fA-F]+)>", head)
        cells = re.search(r"#power-domain-cells\s*=\s*<(\d+)>", head)
        status = re.search(r'\bstatus\s*=\s*"([^"]+)"', head)
        props[label] = {
            "unit": unit, "compat_ok": f'compatible = "{compat}"' in head,
            "reg_base": int(reg.group(1), 16) if reg else None,
            "reg_size": int(reg.group(2), 16) if reg else None,
            "cells": int(cells.group(1)) if cells else None,
            "status": status.group(1) if status else None,
            "expected_base": base,
        }
        # filhos com pilha de pais via varredura de tokens
        children, stack = {}, []
        token = re.compile(
            r"power-domain@([0-9a-fA-F]+)\s*\{|reg\s*=\s*<(\d+)>|(\{)|(\})")
        pending_unit = None
        for tok in token.finditer(body):
            if tok.group(1) is not None:
                pending_unit = int(tok.group(1), 16)
                stack.append([pending_unit, None])  # [unit, reg_id]
            elif tok.group(2) is not None and stack and stack[-1][1] is None:
                rid = int(tok.group(2))
                if stack[-1][0] != rid:
                    children.setdefault("__unit_mismatch__", set()).add(
                        (stack[-1][0], rid))
                parent = stack[-2][1] if len(stack) > 1 else None
                if parent == "brace":
                    parent = None
                if rid in children:
                    children.setdefault("__dup__", set()).add(rid)
                children[rid] = parent
                stack[-1][1] = rid
            elif tok.group(3):
                stack.append([None, "brace"])
            elif tok.group(4):
                if stack:
                    stack.pop()
        result[label] = children
    return result, props


def own_level_statuses(clean, pos):
    """Status no nivel do no que contem pos (sem filhos aninhados).

    Pilha de chaves ate pos acha o no mais interno; o corpo dele
    sem blocos aninhados da as props proprias. Retorna lista de
    status proprios ([] = sem status = default okay no DT), ou
    None se as chaves nao fecham (fail-closed no chamador).
    """
    stack = []
    for i, ch in enumerate(clean[:pos]):
        if ch == "{":
            stack.append(i)
        elif ch == "}":
            if not stack:
                return None
            stack.pop()
    if not stack:
        return None
    depth, i = 0, stack[-1]
    while i < len(clean):
        depth += {"{": 1, "}": -1}.get(clean[i], 0)
        if depth == 0:
            break
        i += 1
    if depth != 0:
        return None
    body, own, depth = clean[stack[-1] + 1:i], [], 0
    for ch in body:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            own.append(ch)
    return re.findall(r'\bstatus\s*=\s*"([^"]+)"', "".join(own))


def check(root):
    errors = []
    bindings = strip_comments(read(root, BINDINGS))
    header_raw = read(root, HEADER)
    header = strip_comments(header_raw)
    dtsi_raw = read(root, SCPSYS_DTSI)

    # --- trava global ---
    m = re.search(r"#define\s+MT6899_SCPSYS_ENABLE_ALLOWED\s+(\d+)", header)
    if not m or int(m.group(1)) != 0:
        errors.append("ENABLE_ALLOWED != 0 (tem que ser 0, HW=0)")
    for macro, bit in (("MT6899_PWR_ACK", 30), ("MT6899_PWR_ACK_2ND", 31)):
        if not re.search(rf"#define\s+{macro}\s+BIT\({bit}\)", header):
            errors.append(f"{macro} != BIT({bit})")

    # --- IDs ---
    doms, nrs = parse_defines(bindings)
    spm = {s: v for s, v in doms.items() if v in SPM_IDS and s in (
        "MD", "CONN", "PERI_USB0", "PERI_AUDIO", "ADSP_AO",
        "ADSP_INFRA", "ADSP_TOP_DORMANT")}
    # SPM e HFRP reusam numeros: separa pela ordem no arquivo
    ordered = list(doms.items())
    spm = dict(ordered[:7])
    hfrp = dict(ordered[7:])
    if sorted(spm.values()) != SPM_IDS:
        errors.append(f"IDs SPM nao-contiguos: {sorted(spm.values())}")
    if sorted(hfrp.values()) != HFRP_IDS:
        errors.append(f"IDs HFRP nao-contiguos: {sorted(hfrp.values())}")
    if nrs.get("MT6899_SPM_POWER_DOMAIN_NR") != 7:
        errors.append("MT6899_SPM_POWER_DOMAIN_NR != 7")
    if nrs.get("MT6899_HFRP_POWER_DOMAIN_NR") != 25:
        errors.append("MT6899_HFRP_POWER_DOMAIN_NR != 25")
    if len(doms) != 32:
        errors.append(f"total de dominios != 32: {len(doms)}")

    # --- tabelas ---
    tables = split_tables(header)
    try:
        spm_tab = parse_direct(tables["scpsys_domain_data_mt6899"])
        hfrp_tab = parse_direct(tables["hfrpsys_domain_data_mt6899"])
        hwv_tab = parse_hwv(tables["hfrpsys_hwv_domain_data_mt6899"])
    except KeyError as exc:
        raise BadInput(f"tabela ausente: {exc}") from exc

    def audit_direct(tab, idmap, label):
        ids = set()
        ctls = {}
        for suffix, e in tab.items():
            if suffix not in idmap:
                errors.append(f"{label}: {suffix} fora do ID space")
                continue
            ids.add(idmap[suffix])
            want_name = suffix.lower().replace("_", "-")
            if e["name"] != want_name:
                errors.append(f"{label} {suffix}: name {e['name']!r} "
                              f"!= {want_name!r}")
            ctl = e["ctl_offs"]
            if ctl is None or ctl % 4 or not 0 <= ctl < 0x1000:
                errors.append(f"{label} {suffix}: ctl_offs invalido {ctl}")
            elif ctl in ctls:
                errors.append(f"{label}: ctl_offs {ctl:#x} duplicado "
                              f"({ctls[ctl]} e {suffix})")
            else:
                ctls[ctl] = suffix
            if e["pwr_sta_offs"] != ctl or e["pwr_sta2nd_offs"] != ctl:
                errors.append(f"{label} {suffix}: pwr_sta != ctl_offs "
                              "(modelo IS_PWR_CON_ON)")
            if not (e["sta"] and e["sta2nd"]):
                errors.append(f"{label} {suffix}: sta_mask/sta2nd_mask "
                              "ausente ou divergente")
        return ids

    spm_ids = audit_direct(spm_tab, spm, "scpsys")
    if spm_ids != set(SPM_IDS):
        errors.append(f"SPM direct-ctl != 0..6: {sorted(spm_ids)}")
    hfrp_ids = audit_direct(hfrp_tab, hfrp, "hfrpsys")

    hwv_ids, shifts = set(), {}
    for suffix, e in hwv_tab.items():
        if suffix not in hfrp:
            errors.append(f"hwv: {suffix} fora do ID space HFRP")
            continue
        hwv_ids.add(hfrp[suffix])
        if e["name"] != suffix.lower().replace("_", "-"):
            errors.append(f"hwv {suffix}: name divergente {e['name']!r}")
        if e["shift"] >= 32 or e["shift"] in shifts:
            errors.append(f"hwv {suffix}: shift invalido/duplicado "
                          f"{e['shift']}")
        shifts[e["shift"]] = suffix
    # macro HWV: offsets do mesmo regmap p/ todos
    for field, val in (("set", "0x0198"), ("clr", "0x019C"),
                       ("done", "0x141C"), ("en", "0x1410"),
                       ("set_sta", "0x146C"), ("clr_sta", "0x1470")):
        if not re.search(rf"\.{field}\s*=\s*{val}\b", header):
            errors.append(f"hwv macro: .{field} != {val}")

    if hwv_ids != HFRP_HWV:
        errors.append(f"HFRP HWV != {sorted(HFRP_HWV)}: {sorted(hwv_ids)}")
    if hfrp_ids & hwv_ids or hfrp_ids & HFRP_HOLE or hwv_ids & HFRP_HOLE:
        errors.append("particao HFRP com sobreposicao direct/HWV/hole")
    if hfrp_ids | hwv_ids | HFRP_HOLE != set(HFRP_IDS):
        errors.append("particao HFRP nao cobre 0..24: faltam "
                      f"{sorted(set(HFRP_IDS) - hfrp_ids - hwv_ids - HFRP_HOLE)}")

    # --- DTS ---
    children, props = parse_dts_children(dtsi_raw)
    for label, p in props.items():
        if p["status"] != "disabled":
            errors.append(f"{label}: status {p['status']!r} != disabled")
        if not p["compat_ok"]:
            errors.append(f"{label}: compatible divergente")
        if p["unit"] != p["reg_base"] or p["reg_base"] != p["expected_base"]:
            errors.append(f"{label}: unit/reg {p['unit']:#x}/{p['reg_base']} "
                          f"!= base esperada {p['expected_base']:#x}")
        if p["reg_size"] != 0x1000:
            errors.append(f"{label}: reg size != 0x1000")
        if p["cells"] != 1:
            errors.append(f"{label}: #power-domain-cells != 1")
    expect_children = {"scpsys": spm_ids, "hfrpsys": hfrp_ids}
    for label, kids in children.items():
        for bad in ("__unit_mismatch__", "__dup__"):
            if bad in kids:
                errors.append(f"{label}: {bad} {sorted(kids.pop(bad))}")
        if set(kids) != expect_children[label]:
            errors.append(f"{label}: filhos DTS {sorted(kids)} != "
                          f"direct-ctl {sorted(expect_children[label])} "
                          "(HWV/mm-infra exposto ou filho faltando)")
        nesting = {}
        for rid, parent in kids.items():
            if parent is not None:
                nesting.setdefault(parent, set()).add(rid)
        if nesting != NESTING[label]:
            errors.append(f"{label}: aninhamento {nesting} != vendor "
                          f"{NESTING[label]}")

    # --- consumidores / overrides em todos os mt6899*.dts* ---
    dts_dir = root / DTS_DIR
    if not dts_dir.is_dir():
        raise BadInput(f"missing dir: {DTS_DIR}")
    idmaps = {"scpsys": spm, "hfrpsys": hfrp}
    for path in sorted(dts_dir.glob("mt6899*.dts*")):
        clean = strip_comments(path.read_text(encoding="utf-8",
                                               errors="strict"))
        for prop in re.finditer(r"power-domains\s*=\s*([^;]*);",
                                clean, flags=re.S):
            for ref in re.finditer(
                    r"&(scpsys|hfrpsys)\b\s*([^\s,>]+)?", prop.group(1)):
                label, token = ref.group(1), ref.group(2)
                # ID: numero ou macro do bindings; tem que ser
                # filho direct-ctl exposto (HWV/hole/inventado
                # falha mesmo em consumidor disabled)
                dom_id = None
                if token is not None and re.fullmatch(r"\d+|0x[0-9a-fA-F]+",
                                                      token):
                    dom_id = int(token, 0)
                elif token is not None and token.startswith(
                        "MT6899_POWER_DOMAIN_"):
                    dom_id = idmaps[label].get(
                        token[len("MT6899_POWER_DOMAIN_"):])
                if dom_id is None or dom_id not in expect_children[label]:
                    errors.append(
                        f"{path.name}: consumidor referencia &{label} "
                        f"ID {token!r} nao-exposto (HWV/hole/inventado)")
                    continue
                statuses = own_level_statuses(clean, prop.start())
                if statuses != ["disabled"]:
                    errors.append(f"{path.name}: consumidor referencia "
                                  f"&{label} disabled")
        for label in CONTROLLERS:
            for st in re.findall(
                    rf"&{label}\s*\{{[^}}]*?status\s*=\s*\"([^\"]+)\"",
                    clean, flags=re.S):
                if st != "disabled":
                    errors.append(f"{path.name}: override &{label} "
                                  f"status={st!r}")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="raiz do repo (default .)")
    args = ap.parse_args(argv)
    try:
        errors = check(Path(args.root))
    except BadInput as exc:
        print(f"ENTRADA RUIM: {exc}", file=sys.stderr)
        return 2
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        print(f"FAIL scpsys-hfrp-domains: {len(errors)} violacao(oes); "
              "NAO-FLASHABLE HW=0 ENABLE_ALLOWED=0")
        return 1
    print("PASS scpsys-hfrp-domains: SPM 7 direct + HFRP 17 direct/7 HWV/"
          "1 hole (mm-infra), DTS=disabled, sem consumidor, "
          "ENABLE_ALLOWED=0, NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
