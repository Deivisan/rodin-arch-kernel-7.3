#!/usr/bin/env python3
"""Gate fail-closed: tabela de dominios SCPSYS/HFRP MT6899 (7.3 rodin).

NAO-FLASHABLE, HW=0, ENABLE_ALLOWED=0. Zero flash/UFS/DL0: este checker
so le fontes reais e recusa qualquer caminho que ligue dominio:

  include/dt-bindings/power/mediatek,mt6899-power.h   (IDs vendor)
  Documentation/.../power/mediatek,mt6899-power-controller.yaml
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
  - binding divergente do DTS: enum de compatibles, bus-prot
    min/maxItems 4, status const disabled (controlador + 3 niveis
    de filho) e required status nos 4 niveis;
  - filho power-domain sem status proprio exatamente "disabled"
    (dominio sem sequencia provada nao fica live se o controlador
    virar; status de filho aninhado nao mascara o pai);
  - override &scpsys/&hfrpsys ou &{/.../power-controller@base}
    com status != disabled em qualquer nivel (chave aninhada antes
    do status nao esconde), /delete-property/ ou /delete-node/
    (apagar status = default okay), wakeup-source/suspend no
    controlador (enable prematuro/double-count com a lane de
    suspend, que e outra frente: aqui so recusa, nao duplica);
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
    Mesmo (controlador,ID) duas vezes na mesma propriedade
    power-domains = double-count de genpd: FAIL.
  - bypass noite-0112/03 (rc=0 provado): label alias do
    controlador (alias: scpsys: power-controller@... ou
    alias: &scpsys {}) usado em override/consumidor, consumidor
    em .dts/.dtsi/.dtso fora do glob mt6899*, propriedade
    power-domains duplicada no mesmo no, status duplicado no
    controlador (disabled+okay, dtc last-wins) e define
    ENABLE_ALLOWED/PWR_ACK duplicado (redefinicao).
  - clocks prematuro (noite-0400/07): clocks/clock-names/
    assigned-clocks* no scpsys.dtsi (controlador, filho ou
    syscon EMI) ou em override &scpsys/&hfrpsys, e binding
    declarando clocks/clock-names: topckgen/camsys sem
    provider provado, wiring agora seria herdado por um
    flip futuro sem prova (ENABLE_ALLOWED=0).
  - consumidor por path (reposicao-1442/03): power-domains =
    <&{/soc/power-controller@base} ID> e o mesmo provider sem
    label; ID inventado/HWV, duplicado label+path e consumidor
    okay escapavam (override por path ja era tratado). Base
    desconhecida ou path p/ filho power-domain@ = FAIL, e label
    de filho power-domain usado como provider = FAIL.
  - filho via override (reposicao-1742/02): &scpsys/&hfrpsys em
    outro .dts adicionando power-domain@ID novo (HWV/hole) ou
    trocando o reg de filho direct escapava: o conjunto de
    filhos so era lido da definicao no scpsys.dtsi e o override
    so tinha status/clocks/delete checados. Filho em override
    so pode reafirmar ID direct-ctl ja exposto, com reg == unit
    (status ja e varrido no corpo inteiro); resto = FAIL.

Exit 0 = pass, 1 = gate violado, 2 = entrada ruim. Somente leitura.
"""
import argparse
import re
import sys
from pathlib import Path

BINDINGS = "include/dt-bindings/power/mediatek,mt6899-power.h"
BINDING_YAML = ("Documentation/devicetree/bindings/power/"
                "mediatek,mt6899-power-controller.yaml")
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
    """({label: {reg_id: parent|None}}, props, {label: {reg_id:
    [status proprios]}}). Status em bloco aninhado nao conta p/ pai."""
    clean = strip_comments(text)
    result, props, child_statuses = {}, {}, {}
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
        cells = re.findall(r"#power-domain-cells\s*=\s*<(\d+)>", head)
        statuses = re.findall(r'\bstatus\s*=\s*"([^"]+)"', head)
        props[label] = {
            "unit": unit, "compat_ok": f'compatible = "{compat}"' in head,
            "reg_base": int(reg.group(1), 16) if reg else None,
            "reg_size": int(reg.group(2), 16) if reg else None,
            "cells": int(cells[0]) if len(cells) == 1 else None,
            "status": statuses[0] if len(statuses) == 1 else None,
            "statuses": statuses,
            "expected_base": base,
        }
        # filhos com pilha de pais via varredura de tokens
        children, stack, statuses = {}, [], {}
        token = re.compile(
            r"power-domain@([0-9a-fA-F]+)\s*\{|reg\s*=\s*<(\d+)>"
            r"|status\s*=\s*\"([^\"]+)\"|(\{)|(\})")
        pending_unit = None
        for tok in token.finditer(body):
            if tok.group(1) is not None:
                pending_unit = int(tok.group(1), 16)
                stack.append([pending_unit, None, []])  # unit,reg,status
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
                statuses.setdefault(rid, stack[-1][2])
            elif tok.group(3) is not None:
                # so conta no nivel do proprio power-domain
                if stack and stack[-1][0] is not None:
                    stack[-1][2].append(tok.group(3))
            elif tok.group(4):
                stack.append([None, "brace", []])
            elif tok.group(5):
                if stack:
                    stack.pop()
        result[label] = children
        child_statuses[label] = statuses
    return result, props, child_statuses


def balanced_body(clean, open_pos):
    """Texto dentro das chaves em open_pos, ou None se nao fecha."""
    depth, i = 0, open_pos
    while i < len(clean):
        depth += {"{": 1, "}": -1}.get(clean[i], 0)
        if depth == 0:
            return clean[open_pos + 1:i]
        i += 1
    return None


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


def alias_map(dtsi_clean, extra_texts):
    """{label_ou_alias: controlador} p/ nao escapar por alias.

    Cobre cadeia de labels na definicao (alias: scpsys:
    power-controller@base) e label sobre referencia
    (alias: &scpsys {}) em qualquer arquivo varrido.
    """
    amap = {label: label for label in CONTROLLERS}
    for label, (_, base) in CONTROLLERS.items():
        for m in re.finditer(
                rf"((?:\w+:\s*)+)power-controller@{base:x}\s*\{{",
                dtsi_clean):
            for lab in re.findall(r"(\w+):", m.group(1)):
                amap[lab] = label
    for _ in range(4):  # alias de alias, profundidade limitada
        grew = False
        for txt in extra_texts:
            for lab, ref in re.findall(r"(\w+):\s*&(\w+)\s*\{", txt):
                if ref in amap and lab not in amap:
                    amap[lab] = amap[ref]
                    grew = True
        if not grew:
            break
    return amap


def enclosing_node_start(clean, pos):
    """Posicao do '{' do no mais interno que contem pos, ou None."""
    stack = []
    for i, ch in enumerate(clean[:pos]):
        if ch == "{":
            stack.append(i)
        elif ch == "}":
            if not stack:
                return None
            stack.pop()
    return stack[-1] if stack else None


def own_props(body):
    """Props do nivel do no, sem blocos filhos aninhados."""
    out, depth = [], 0
    for ch in body:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def check(root):
    errors = []
    bindings = strip_comments(read(root, BINDINGS))
    header_raw = read(root, HEADER)
    header = strip_comments(header_raw)
    dtsi_raw = read(root, SCPSYS_DTSI)

    # --- trava global (define duplicado = redefinicao, FAIL) ---
    vals = re.findall(r"#define\s+MT6899_SCPSYS_ENABLE_ALLOWED\s+(\d+)",
                      header)
    if vals != ["0"]:
        errors.append(f"ENABLE_ALLOWED defines {vals} != [0] unico "
                      "(HW=0, redefinicao nao mascara)")
    for macro, bit in (("MT6899_PWR_ACK", 30), ("MT6899_PWR_ACK_2ND", 31)):
        defs = re.findall(rf"#define\s+{macro}\s+(\S+)", header)
        if defs != [f"BIT({bit})"]:
            errors.append(f"{macro} defines {defs} != [BIT({bit})] unico")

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
    children, props, child_statuses = parse_dts_children(dtsi_raw)

    # --- binding coerente com DTS/checker (sem ler = drift livre) ---
    binding = read(root, BINDING_YAML)
    enum = re.findall(r"^\s+- (mediatek,mt6899[-\w]*)$", binding,
                      flags=re.M)
    if enum != [c for c, _ in CONTROLLERS.values()]:
        errors.append(f"binding: enum compatibles {enum} divergente")
    if binding.count("const: disabled") != 4 or "const: okay" in binding:
        errors.append("binding: status const disabled != 4 niveis "
                      "(controlador + 3 de filho)")
    if len(re.findall(r"^\s+- status$", binding, flags=re.M)) != 4:
        errors.append("binding: required status != 4 niveis")
    if "minItems: 4" not in binding or "maxItems: 4" not in binding:
        errors.append("binding: mediatek,bus-prot min/maxItems != 4")
    # reg pinado por compatible no binding (allOf if/then): sem o
    # pin, dtbs_check aceita reg trocado entre SCPSYS/HFRPSYS e os
    # steps EMI ctrl-keyed apontam p/ a janela errada. O checker
    # ja pinava unit/reg no DTS; aqui trava o binding nao regredir.
    pins = dict(re.findall(
        r"const: (mediatek,[\w-]+)\s+then:.*?"
        r"- const: 0\s+- const: (0x[0-9a-f]+)",
        binding, flags=re.S))
    for compat, base in CONTROLLERS.values():
        if pins.get(compat) != hex(base):
            errors.append(f"binding: reg de {compat} pinado em "
                          f"{pins.get(compat)} != {base:#x} "
                          "(allOf if/then; trocado = FAIL)")
    if binding.count("unevaluatedProperties: false") < 4:
        errors.append("binding: unevaluatedProperties false < 4 niveis")
    if not re.search(r'"#power-domain-cells":\s*\n\s*const: 1', binding):
        errors.append("binding: #power-domain-cells const != 1")
    if re.search(r"\bwakeup-source\b|\bsuspend\b",
                 strip_comments(dtsi_raw)):
        errors.append("scpsys.dtsi: wakeup-source/suspend prematuro "
                      "(double-count com suspend, ENABLE_ALLOWED=0)")
    errors += clock_wiring_errors("scpsys.dtsi",
                                  strip_comments(dtsi_raw))
    if re.search(r"(?m)^\s+(?:clocks|clock-names):", binding):
        errors.append("binding: declara clocks/clock-names "
                      "(provider nao provado, ENABLE_ALLOWED=0)")
    for label, p in props.items():
        if p["status"] != "disabled":
            errors.append(f"{label}: status {p['statuses']} != "
                          "[disabled] unico (dup = dtc last-wins)")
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
        for rid in kids:
            if child_statuses[label].get(rid) != ["disabled"]:
                errors.append(
                    f"{label}: power-domain@{rid:x} status proprio "
                    f"{child_statuses[label].get(rid)} != [disabled] "
                    "(dominio sem sequencia provada)")
        nesting = {}
        for rid, parent in kids.items():
            if parent is not None:
                nesting.setdefault(parent, set()).add(rid)
        if nesting != NESTING[label]:
            errors.append(f"{label}: aninhamento {nesting} != vendor "
                          f"{NESTING[label]}")

    # --- consumidores / overrides: TODOS os .dts/.dtsi/.dtso do
    # diretorio (board fora do glob mt6899* nao escapa) ---
    dts_dir = root / DTS_DIR
    if not dts_dir.is_dir():
        raise BadInput(f"missing dir: {DTS_DIR}")
    idmaps = {"scpsys": spm, "hfrpsys": hfrp}
    dts_paths = sorted({*dts_dir.glob("*.dts"), *dts_dir.glob("*.dtsi"),
                        *dts_dir.glob("*.dtso")})
    texts = {path: strip_comments(path.read_text(encoding="utf-8",
                                                  errors="strict"))
             for path in dts_paths}
    amap = alias_map(strip_comments(dtsi_raw), list(texts.values()))
    alias_re = "|".join(sorted(amap, key=len, reverse=True))
    base_label = {f"{b:x}": lab for lab, (_, b) in
                  CONTROLLERS.items()}
    # labels de filho power-domain@: provider genpd e o
    # controlador (#power-domain-cells=1), filho direto nao
    child_labels = set(re.findall(
        r"(\w+):\s*power-domain@[0-9a-fA-F]+\s*\{",
        strip_comments(dtsi_raw)))
    for path in dts_paths:
        clean = texts[path]
        props_by_node = {}
        for prop in re.finditer(r"power-domains\s*=\s*([^;]*);",
                                clean, flags=re.S):
            node = enclosing_node_start(clean, prop.start())
            props_by_node[node] = props_by_node.get(node, 0) + 1
            if props_by_node[node] > 1:
                errors.append(
                    f"{path.name}: power-domains duplicada no mesmo "
                    "no (dtc last-wins/double-count genpd)")
            seen_refs = set()
            refs = [(m.start(), amap[m.group(1)], m.group(2))
                    for m in re.finditer(
                        rf"&({alias_re})\b\s*([^\s,>]+)?",
                        prop.group(1))]
            # filho power-domain rotulado nao e provider: sem
            # #power-domain-cells proprio, genpd nao resolve
            for m in re.finditer(r"&(\w+)\b", prop.group(1)):
                if m.group(1) in child_labels:
                    errors.append(
                        f"{path.name}: consumidor referencia filho "
                        f"&{m.group(1)} como provider genpd "
                        "(provider e o controlador)")
            # consumidor por path &{/soc/power-controller@base} ID:
            # mesmo provider sem label (override por path ja era
            # tratado, consumidor nao); base desconhecida ou
            # path p/ filho = provider inventado, fail-closed
            for m in re.finditer(
                    r"&\{([^}]*power-controller@[^}]*)\}"
                    r"\s*([^\s,>]+)?", prop.group(1)):
                tail = re.search(
                    r"power-controller@([0-9a-fA-F]+)$", m.group(1))
                lab = (base_label.get(tail.group(1).lower())
                       if tail else None)
                if lab is None:
                    errors.append(
                        f"{path.name}: consumidor por path "
                        f"&{{{m.group(1)}}} desconhecido/filho "
                        "(provider inventado, fail-closed)")
                    continue
                refs.append((m.start(), lab, m.group(2)))
            for _, label, token in sorted(refs):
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
                if (label, dom_id) in seen_refs and dom_id is not None:
                    errors.append(
                        f"{path.name}: power-domains duplica "
                        f"&{label} {dom_id} (double-count genpd)")
                    continue
                seen_refs.add((label, dom_id))
                if dom_id is None or dom_id not in expect_children[label]:
                    errors.append(
                        f"{path.name}: consumidor referencia &{label} "
                        f"ID {token!r} nao-exposto (HWV/hole/inventado)")
                    continue
                statuses = own_level_statuses(clean, prop.start())
                if statuses != ["disabled"]:
                    errors.append(f"{path.name}: consumidor referencia "
                                  f"&{label} disabled")
        # overrides: corpo balanceado (chave aninhada antes do
        # status nao esconde flip), por label ou por path da base
        overrides = [(amap[m.group(1)], m.end() - 1)
                     for m in re.finditer(
                         rf"&({alias_re})\s*\{{", clean)]
        overrides += [(base_label[m.group(1).lower()], m.end() - 1)
                      for m in re.finditer(
                          r"&\{[^}]*power-controller@([0-9a-fA-F]+)"
                          r"\s*\}\s*\{", clean)
                      if m.group(1).lower() in base_label]
        for label, open_pos in overrides:
            body = balanced_body(clean, open_pos)
            if body is None:
                errors.append(f"{path.name}: override &{label} "
                              "sem fechar chaves (fail-closed)")
                continue
            for st in re.findall(r'\bstatus\s*=\s*"([^"]+)"', body):
                if st != "disabled":
                    errors.append(f"{path.name}: override &{label} "
                                  f"status={st!r}")
            if re.search(r"/delete-(?:property|node)/", body):
                errors.append(f"{path.name}: override &{label} "
                              "/delete-* (apagar status = okay)")
            if re.search(r"\bwakeup-source\b|\bsuspend\b", body):
                errors.append(f"{path.name}: override &{label} "
                              "wakeup-source/suspend prematuro "
                              "(double-count com suspend)")
            errors += clock_wiring_errors(
                f"{path.name}: override &{label}", body)
            # filho via override: merge de DT adiciona/troca filho
            # fora da definicao pinada; so reafirmar direct-ctl
            for cm in re.finditer(
                    r"power-domain@([0-9a-fA-F]+)\s*\{", body):
                cid = int(cm.group(1), 16)
                cbody = balanced_body(body, cm.end() - 1)
                if cbody is None:
                    errors.append(
                        f"{path.name}: override &{label} filho "
                        f"power-domain@{cid:x} sem fechar chaves "
                        "(fail-closed)")
                    continue
                if cid not in expect_children[label]:
                    errors.append(
                        f"{path.name}: override &{label} adiciona "
                        f"filho power-domain@{cid:x} fora do "
                        "direct-ctl exposto (HWV/hole/inventado "
                        "via merge, fail-closed)")
                regs = re.findall(r"\breg\s*=\s*<\s*(\d+)\s*>",
                                  own_props(cbody))
                if regs and regs != [str(cid)]:
                    errors.append(
                        f"{path.name}: override &{label} filho "
                        f"power-domain@{cid:x} reg {regs} != "
                        f"[{cid}] (troca de ID via merge)")
        for label in (amap[x] for x in re.findall(
                rf"/delete-(?:node|property)/\s*&?({alias_re})\b",
                clean)):
            errors.append(f"{path.name}: /delete-* &{label} "
                          "(provider nao pode sumir/mudar)")
    return errors


CLOCK_PROPS = ("clocks", "clock-names", "assigned-clocks",
               "assigned-clock-rates", "assigned-clock-parents")


def clock_wiring_errors(where, clean):
    """clocks sem provider provado = wiring prematuro (fail-closed).

    Vendor liga peri_audio/adsp_ao do topckgen no scpsys, mas nao
    ha provider portado/provado (binding: nenhum clock permitido);
    aceitar a propriedade agora, mesmo disabled, deixa um flip
    futuro herdar provider nao medido. Comentario nao conta:
    chamador passa texto sem comentarios.
    """
    return [f"{where}: {prop} prematuro (sem provider de clock "
            "provado, ENABLE_ALLOWED=0)"
            for prop in CLOCK_PROPS
            if re.search(rf"(?<![\w-]){re.escape(prop)}\s*=", clean)]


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
