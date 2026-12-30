#!/usr/bin/env python3
"""Gate fail-closed: EMI bus-protection do SCPSYS/HFRPSYS MT6899 (7.3).

NAO-FLASHABLE, HW=0. Le as fontes reais (nunca manifesto sozinho):
  arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi (+ overrides &scpsys/
  &hfrpsys em todos os mt6899*.dtsi do mesmo diretorio)
  drivers/pmdomain/mediatek/mt6899-pm-domains.h
  drivers/pmdomain/mediatek/mt6899-bp-steps.h   (registry de steps)
  include/dt-bindings/power/mediatek,mt6899-power.h
  scripts/mt6899-bp-vendor-manifest.json        (proveniencia vendor)

Fato vendor (mtk-scpsys-mt6899.c, kernel_device_modules-6.6): a
bp_table tem 62 steps sobre 32 dominios (7 SPM + 25 HFRP) usando os
regmaps infra-ifrbus-ao, emi-nemicfg-ao, emi-semicfg-ao e vlpcfg.
Upstream nao tem blocos bus-prot EMI nemi/semi (enum
scpsys_bus_prot_block: INFRA/INFRA_NAO/SMI/SPM/IMG_SUB0/CAM_SUB0/1/
IPE_SUB0/VLP) e bp_cfg[SPM_MAX_BUS_PROT_DATA=7] por dominio. Ligar
um dominio sem bus-protection pode travar o barramento/EMI, logo:

  PASS  controladores disabled (ou override disabled) com bp incompleto
  FAIL  status "okay" (definicao ou override) sem bp completo E provado:
        62 steps MT6899_BP_STEP(...) estruturados no registry,
        identicos tupla-a-tupla ao manifest vendor extraido
        (extracted=true + sha256 do arquivo vendor pinado), os 4
        regmaps como phandles no mediatek,bus-prot do DTS e
        MT6899_SCPSYS_ENABLE_ALLOWED == 1
  FAIL  step inventado/sem prova: qualquer step no registry que nao
        esteja no manifest (ou manifest sem extracted/sha256) --
        62 steps sinteticos NAO abrem o gate
  FAIL  step malformado: ctrl/dominio/regmap desconhecido, dominio
        do controlador errado, offset nao alinhado a 4, mask zero,
        vendor_ref fora de "mtk-scpsys-mt6899.c:<linha>", duplicado,
        ou >7 steps num dominio (SPM_MAX_BUS_PROT_DATA)
  FAIL  bypass: BUS_PROT_* direto em mt6899-pm-domains.h ou .bp_cfg
        nao-vazio enquanto o manifest estiver incompleto
  FAIL  define mentiroso: PORTED_STEPS != steps contados, ou
        ENABLE_ALLOWED == 1 com bp incompleto/sem prova
  FAIL  regmap parcial no DTS, ou regmap so como string/comentario
        (nome solto nao e phandle)
  FAIL  mapa de dominios quebrado: IDs nao-contiguos, total != 32,
        reg de power-domain fora do ID space, duplicado, ou dominio
        HW-voter/mm-infra exposto no controlador direct-ctl
  FAIL  registry completo NAO habilita: bp_cfg/BUS_PROT direto,
        syscon nao-disabled, access-controllers ou bus-prot em
        override, /delete-property/ status -- tudo segue fail
        ate lowering provado + ENABLE_ALLOWED + phandles
  FAIL  bypass lane11 (provados rc=0 no checker anterior): status
        duplicado disabled+okay, override em .dts/.dtso fora do glob
        mt6899*, reabertura por unit-address, .bp_cfg[i] indexado,
        BUS_PROT* no registry, upstream_block remapeado (!= -1),
        define duplicado, 62 steps sem nenhum EMI / distribuicao
        != vendor (IFR45 EMI-nemi1 EMI-semi1 VLP15, EMI so no md),
        sha256 != pin vendor, offset >= 0x1000 (janela do regmap),
        vendor_ref alem das 822 linhas vendor, bus-prot so num
        controlador ou phandle sem label definido
  FAIL  bypass noite-0112/03 (rc=0 provado): label alias do
        controlador (alias: scpsys: power-controller@... /
        alias: &scpsys {}) com override okay, syscon EMI
        reaberto por unit-address (syscon@10270000) em outro
        arquivo, alias de syscon, e mediatek,bus-prot escondido
        em filho power-domain (nao e wiring do controlador)
  FAIL  bypass reposicao-1312/03 (rc=0 provado): steps BP fora da
        ordem vendor -- trocar EMI-nemi/EMI-semi no registry (ou
        nos dois, registry+manifest) passava porque a comparacao
        registry/manifest era Counter (sem ordem), mas o executor
        mt6899-bp-seq.h protege na ordem do registry ao desligar
        o dominio; ordem != bp_table (vendor_ref nao-crescente
        ou sequencia != manifest) e fail-closed
  FAIL  bypass lote-0396 (rc=0 provado): flip por referencia de
        caminho &{/soc/power-controller@1c001000} { status=okay }
        e por overlay fragment target=<&hfrpsys>/target-path=
        "/soc/syscon@10270000" + __overlay__ -- nenhum casa
        &label { nem node@unit {, entao o gate nao via o flip
  FAIL  bypass lote-0448 (rc=0 provado): status duplicado na
        definicao com o "okay" DEPOIS dos filhos power-domain@
        (ordem de propriedade irrelevante, dtc last-wins) --
        top_statuses cortava no primeiro filho e nao via o flip

Exit 0 = pass, 1 = gate violado, 2 = entrada ruim. Somente leitura.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

VENDOR_STEPS = 62
MAX_PER_DOMAIN = 7  # SPM_MAX_BUS_PROT_DATA upstream
# Pin primario: mtk-scpsys-mt6899.c vendor (822 linhas), extraido em
# lab/orch4-power/scpsys-busprot/busprot-vendor.json. Sha qualquer
# de 64 hex NAO prova nada: tem que ser este arquivo.
VENDOR_SHA256 = ("596fc7df16012a35a58ccfb9c2d0fdd9ae290ba01db782f918"
                 "d5aafc820b5a66")
VENDOR_LINES = 822
REGMAP_WINDOW = 0x1000  # regmaps vendor sao /0x1000
# Distribuicao vendor exata dos 62 steps (busprot-vendor.json totals)
REGMAP_COUNTS = {"infra-ifrbus-ao": 45, "emi-nemicfg-ao": 1,
                 "emi-semicfg-ao": 1, "vlpcfg": 15}
# 11 dominios sem bp_table vendor: step neles e inventado
NO_BP_DOMAINS = {"MT6899_POWER_DOMAIN_" + n for n in (
    "MM_INFRA", "ISP_VCORE", "VDE0", "VDE1", "VEN0", "VEN1",
    "CAM_VCORE", "CAM_CCU_AO", "DIS1_SHUTDOWN", "DP_TX", "CSI_RX")}
REGMAPS = ("infra-ifrbus-ao", "emi-nemicfg-ao", "emi-semicfg-ao", "vlpcfg")
REGMAP_ENUM = {
    "MT6899_BP_REGMAP_INFRA_IFRBUS_AO": "infra-ifrbus-ao",
    "MT6899_BP_REGMAP_EMI_NEMICFG_AO": "emi-nemicfg-ao",
    "MT6899_BP_REGMAP_EMI_SEMICFG_AO": "emi-semicfg-ao",
    "MT6899_BP_REGMAP_VLPCFG": "vlpcfg",
}
CTRL_ENUM = {"MT6899_BP_CTRL_SPM": "SPM", "MT6899_BP_CTRL_HFRP": "HFRP"}
# HFRP ids sem direct-ctl: mm-infra (0, hole) + HW-voter (1,5,6,7,8,9,18)
HFRP_NON_DIRECT = {0, 1, 5, 6, 7, 8, 9, 18}
STEP_RE = re.compile(
    r"MT6899_BP_STEP\s*\(\s*"
    r"(MT6899_BP_CTRL_\w+)\s*,\s*"
    r"(MT6899_POWER_DOMAIN_\w+)\s*,\s*"
    r"(MT6899_BP_REGMAP_\w+)\s*,\s*"
    r"(0[xX][0-9a-fA-F]+|\d+)\s*,\s*"
    r"(0[xX][0-9a-fA-F]+|\d+)\s*,\s*"
    r"(0[xX][0-9a-fA-F]+|\d+)\s*,\s*"
    r"(0[xX][0-9a-fA-F]+|\d+)\s*,\s*"
    r"(true|false)\s*,\s*"
    r'"([^"]*)"\s*\)')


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


def parse_power_ids(text):
    """{secao: {id: nome}, nome: (secao, id)}"""
    ids = {"SPM": {}, "HFRP": {}}
    by_name = {}
    section = None
    for line in text.splitlines():
        if "SPM (" in line:
            section = "SPM"
        elif "HFRP (" in line:
            section = "HFRP"
        m = re.match(r"#define\s+(MT6899_POWER_DOMAIN_\w+)\s+(\d+)", line)
        if m and section:
            ids[section][int(m.group(2))] = m.group(1)
            by_name[m.group(1)] = (section, int(m.group(2)))
    return ids, by_name


def node_block(text, label):
    """Bloco { ... } balanceado do no `label: nome@addr {`."""
    m = re.search(rf"\b{label}\s*:\s*[^\{{;]+\{{", text)
    if not m:
        raise BadInput(f"node {label}: not found in scpsys dtsi")
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    if depth:
        raise BadInput(f"node {label}: unbalanced braces")
    return text[m.end():i - 1]


def top_statuses(block):
    """TODOS os status no nivel do controlador (dup = bypass).

    Propriedade pode vir depois dos filhos power-domain@ (ordem
    irrelevante no DTS, dtc last-wins): varrer o bloco inteiro
    contando profundidade -- so depth 0 e do controlador, status
    de filho nao conta. Cortar no primeiro filho deixava um
    status="okay" no rabo da definicao invisivel (lote-0448).
    """
    out, depth, i = [], 0, 0
    pat = re.compile(r'status\s*=\s*"([^"]*)"')
    while i < len(block):
        c = block[i]
        if c == '"':  # string: braces/status dentro nao contam
            i += 1
            while i < len(block) and block[i] != '"':
                i += 2 if block[i] == "\\" else 1
            i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0:
            m = pat.match(block, i)
            if m:
                out.append(m.group(1))
                i = m.end()
                continue
        i += 1
    return out


def balanced_block(text, start):
    """Corpo { ... } a partir do '{' em start-1; None se desbalanceado."""
    depth, i = 1, start
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return None if depth else text[start:i - 1]


def label_aliases(dtsi, node_re, canonical, extra_texts):
    """Labels (canonico + aliases) de um no definido no dtsi.

    Cobre cadeia na definicao (alias: canonico: node@base) e
    label sobre referencia (alias: &canonico {}) em qualquer
    arquivo varrido. Retorna set de labels do mesmo no.
    """
    labels = {canonical}
    for m in re.finditer(rf"((?:\w+:\s*)+){node_re}", dtsi):
        labs = re.findall(r"(\w+):", m.group(1))
        if canonical in labs:
            labels.update(labs)
    for _ in range(4):
        grew = False
        for txt in extra_texts:
            for lab, ref in re.findall(r"(\w+):\s*&(\w+)\s*\{", txt):
                if ref in labels and lab not in labels:
                    labels.add(lab)
                    grew = True
        if not grew:
            break
    return labels


def ref_statuses(txt, node_names, aliases):
    """(descricao, status) de flips sem &label nem reabertura.

    Cobre referencia por caminho (&{/soc/power-controller@...} {})
    e overlay (fragment com target=<&alias> ou target-path="..."
    + __overlay__ {}), que nao casam &alias { nem node@unit {.
    """
    out = []
    for m in re.finditer(r"&\{([^}]*)\}\s*\{", txt):
        path = m.group(1).strip()
        if path.rstrip("/").rsplit("/", 1)[-1] in node_names:
            body = balanced_block(txt, m.end()) or ""
            out += [(f"&{{{path}}}", s) for s in
                    re.findall(r'status\s*=\s*"([^"]*)"', body)]
    for m in re.finditer(r"fragment@[\w-]+\s*\{", txt):
        frag = balanced_block(txt, m.end()) or ""
        tp = re.search(r'target-path\s*=\s*"([^"]*)"', frag)
        tg = re.search(r"target\s*=\s*<\s*&(\w+)\s*>", frag)
        hit = (tp and tp.group(1).rstrip("/").rsplit("/", 1)[-1]
               in node_names) or (tg and tg.group(1) in aliases)
        ov = re.search(r"__overlay__\s*\{", frag)
        if hit and ov:
            body = balanced_block(frag, ov.end()) or ""
            desc = (f"overlay target-path={tp.group(1)!r}" if tp
                    else f"overlay target=<&{tg.group(1)}>")
            out += [(desc, s) for s in
                    re.findall(r'status\s*=\s*"([^"]*)"', body)]
    return out


def parse_steps(registry, by_name, errors):
    """Steps estruturados do registry; malformado vira erro, nao some."""
    # a definicao da macro nao e um step
    body = re.sub(r"#define\s+MT6899_BP_STEP\b[^\n]*(?:\\\n[^\n]*)*",
                  "", registry)
    raw = len(re.findall(r"\bMT6899_BP_STEP\s*\(", body))
    steps = []
    for m in STEP_RE.finditer(body):
        (ctrl_e, dom, reg_e, set_o, clr_o, sta_o, mask, ign,
         ref) = m.groups()
        step = {"ctrl": CTRL_ENUM.get(ctrl_e), "domain": dom,
                "regmap": REGMAP_ENUM.get(reg_e),
                "set": int(set_o, 0), "clr": int(clr_o, 0),
                "sta": int(sta_o, 0), "mask": int(mask, 0),
                "ignore_clr_ack": ign == "true", "vendor_ref": ref}
        if step["ctrl"] is None:
            errors.append(f"step: unknown ctrl {ctrl_e}")
        if step["regmap"] is None:
            errors.append(f"step: unknown regmap {reg_e}")
        if dom not in by_name:
            errors.append(f"step: unknown domain {dom}")
        elif step["ctrl"] and by_name[dom][0] != step["ctrl"]:
            errors.append(f"step: domain {dom} is {by_name[dom][0]}, "
                          f"not {step['ctrl']}")
        for k in ("set", "clr", "sta"):
            if step[k] % 4:
                errors.append(f"step {dom}: {k} offset {step[k]:#x} "
                              "not 4-aligned")
            if step[k] >= REGMAP_WINDOW:
                errors.append(f"step {dom}: {k} offset {step[k]:#x} "
                              "outside regmap window 0x1000")
        if not step["mask"] or step["mask"] > 0xFFFFFFFF:
            errors.append(f"step {dom}: mask {step['mask']:#x} zero "
                          "or wider than 32 bits")
        mref = re.fullmatch(r"mtk-scpsys-mt6899\.c:([1-9]\d*)", ref)
        if not mref or int(mref.group(1)) > VENDOR_LINES:
            errors.append(f"step {dom}: vendor_ref {ref!r} != "
                          f"mtk-scpsys-mt6899.c:<1..{VENDOR_LINES}>")
        if dom in NO_BP_DOMAINS:
            errors.append(f"step {dom}: domain has no vendor bp_table "
                          "entry (11 HWV/mm-infra domains)")
        if step["regmap"] in ("emi-nemicfg-ao", "emi-semicfg-ao") \
                and dom != "MT6899_POWER_DOMAIN_MD":
            errors.append(f"step {dom}: EMI bus-protection exists "
                          "only on md in vendor table")
        steps.append(step)
    if raw != len(steps):
        errors.append(f"{raw - len(steps)} MT6899_BP_STEP call(s) not "
                      "in structured 9-arg form (unauditable)")
    tuples = [tuple(sorted(s.items())) for s in steps]
    for t, n in Counter(tuples).items():
        if n > 1:
            errors.append(f"duplicate step x{n}: {dict(t)['domain']} "
                          f"{dict(t)['regmap']}")
    per_regmap = Counter(s["regmap"] for s in steps if s["regmap"])
    for regmap, n in sorted(per_regmap.items()):
        if n > REGMAP_COUNTS[regmap]:
            errors.append(f"regmap {regmap}: {n} steps > vendor "
                          f"count {REGMAP_COUNTS[regmap]}")
    # semantica vendor: 59 BUS_PROT_IGN, so os 3 steps do md esperam ack
    non_ign = [s for s in steps if not s["ignore_clr_ack"]]
    if len(steps) == VENDOR_STEPS and (
            len(non_ign) != 3 or any(
                s["domain"] != "MT6899_POWER_DOMAIN_MD"
                for s in non_ign)):
        errors.append(f"ignore_clr_ack: {len(non_ign)} non-IGN steps "
                      f"{[s['domain'] for s in non_ign]} != 3 md-only "
                      "(vendor BUS_PROT vs BUS_PROT_IGN)")
    for s in steps:
        if s["regmap"] in ("emi-nemicfg-ao", "emi-semicfg-ao") \
                and s["ignore_clr_ack"]:
            errors.append(f"step {s['domain']}: EMI step must wait "
                          "for clear ack (ignore_clr_ack=false)")
    per_domain = Counter((s["ctrl"], s["domain"]) for s in steps)
    for (ctrl, dom), n in sorted(per_domain.items()):
        if n > MAX_PER_DOMAIN:
            errors.append(f"{ctrl}/{dom}: {n} steps > "
                          f"SPM_MAX_BUS_PROT_DATA={MAX_PER_DOMAIN}")
    return steps


def check_manifest(root, steps, errors, info):
    """Proveniencia: step sem tupla identica no manifest = inventado."""
    rel = "scripts/mt6899-bp-vendor-manifest.json"
    try:
        man = json.loads(read(root, rel))
    except (BadInput, json.JSONDecodeError) as e:
        raise BadInput(f"manifest: {e}")
    if not isinstance(man, dict) or man.get("vendor_steps") != VENDOR_STEPS:
        errors.append("manifest vendor_steps != 62")
    dom = man.get("domains") or {}
    if (dom.get("spm"), dom.get("hfrp"), dom.get("total")) != (7, 25, 32):
        errors.append(f"manifest domains {dom} != 7+25=32")
    if [r.get("name") for r in man.get("regmaps") or []] != list(REGMAPS):
        errors.append("manifest regmaps != 4 vendor regmaps in order")
    vendor = man.get("vendor") or {}
    extracted = vendor.get("extracted") is True
    sha = vendor.get("sha256")
    sha_ok = sha == VENDOR_SHA256
    if extracted and not sha_ok:
        errors.append("manifest extracted=true without pinned vendor "
                      "sha256 (must equal mtk-scpsys-mt6899.c pin, "
                      "any 64-hex string proves nothing)")
    if sha is not None and not sha_ok:
        errors.append("manifest vendor sha256 != pinned vendor file")
    for r in man.get("regmaps") or []:
        if isinstance(r, dict) and r.get("upstream_block") is not None:
            errors.append(f"manifest regmap {r.get('name')}: "
                          "upstream_block mapped without proof "
                          "(EMI has no upstream block)")
    msteps = man.get("steps")
    if not isinstance(msteps, list):
        errors.append("manifest steps is not a list")
        msteps = []
    def norm(s):
        if not isinstance(s, dict):
            return None
        try:
            if not isinstance(s["ignore_clr_ack"], bool):
                return None
            return (s["ctrl"], s["domain"], s["regmap"], int(s["set"]),
                    int(s["clr"]), int(s["sta"]), int(s["mask"]),
                    s["ignore_clr_ack"], s["vendor_ref"])
        except (KeyError, TypeError, ValueError):
            return None
    man_list = [norm(s) for s in msteps]
    if None in man_list:
        errors.append("manifest has malformed step entries")
        man_list = [t for t in man_list if t is not None]
    hdr_list = [
        (s["ctrl"], s["domain"], s["regmap"], s["set"], s["clr"],
         s["sta"], s["mask"], s["ignore_clr_ack"], s["vendor_ref"])
        for s in steps]
    man_tuples = Counter(man_list)
    hdr_tuples = Counter(hdr_list)
    if hdr_tuples != man_tuples:
        only_hdr = sum((hdr_tuples - man_tuples).values())
        only_man = sum((man_tuples - hdr_tuples).values())
        errors.append(f"registry/manifest mismatch: {only_hdr} step(s) "
                      f"without manifest proof, {only_man} manifest "
                      "step(s) not in registry -- unproven steps "
                      "cannot open the gate")
    # Ordem e semantica: o executor (mt6899-bp-seq.h) protege na
    # ordem do registry ao desligar o dominio, entao a sequencia
    # tem que ser a do bp_table vendor. Counter sozinho aceitava
    # EMI-semi antes de EMI-nemi no md (rc=0, proven_complete).
    order_ok = hdr_list == man_list
    if hdr_tuples == man_tuples and not order_ok:
        errors.append("registry/manifest step order mismatch: "
                      "same tuples, different sequence -- power-off "
                      "bus-protection runs in registry order, not "
                      "vendor bp_table order (fail-closed)")
    def refs_crescentes(tuples, onde):
        refs = []
        for t in tuples:
            ref = t[8] if isinstance(t[8], str) else ""
            m = re.fullmatch(r"mtk-scpsys-mt6899\.c:([1-9]\d*)", ref)
            refs.append(int(m.group(1)) if m else None)
        if any(r is None for r in refs) or refs != sorted(set(refs)):
            errors.append(f"{onde}: vendor_ref sequence is not "
                          "strictly increasing (bp_table order; "
                          "reordered steps change power-off order)")
            return False
        return True
    refs_ok = all([refs_crescentes(hdr_list, "registry"),
                   refs_crescentes(man_list, "manifest")])
    dist = Counter(s["regmap"] for s in steps if s["regmap"])
    complete = (extracted and sha_ok and len(msteps) == VENDOR_STEPS
                and hdr_tuples == man_tuples and order_ok
                and refs_ok
                and len(steps) == VENDOR_STEPS
                and dict(dist) == REGMAP_COUNTS)
    info.append(f"manifest: extracted={extracted} sha256_pinned={sha_ok} "
                f"manifest_steps={len(msteps)}/{VENDOR_STEPS} "
                f"proven_complete={complete}")
    return complete


def check(root):
    errors, info = [], []
    dtsi_rel = "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
    dtsi = strip_comments(read(root, dtsi_rel))
    hdr = strip_comments(read(
        root, "drivers/pmdomain/mediatek/mt6899-pm-domains.h"))
    registry = strip_comments(read(
        root, "drivers/pmdomain/mediatek/mt6899-bp-steps.h"))
    power = read(root, "include/dt-bindings/power/mediatek,mt6899-power.h")

    ids, by_name = parse_power_ids(power)
    for sec, want in (("SPM", 7), ("HFRP", 25)):
        if sorted(ids[sec]) != list(range(want)):
            errors.append(f"{sec} ids {sorted(ids[sec])} != 0..{want - 1}")
    total = sum(len(v) for v in ids.values())
    if total != 32:
        errors.append(f"total domains {total} != 32")
    info.append(f"domains: SPM={len(ids['SPM'])} HFRP={len(ids['HFRP'])} "
                f"total={total}")

    # --- registry de steps: estruturado, nao so contagem ---
    steps = parse_steps(registry, by_name, errors)
    nsteps = len(steps)
    covered = sorted({(s["ctrl"], s["domain"]) for s in steps})
    info.append(f"bp steps: counted={nsteps}/{VENDOR_STEPS} "
                f"domains_covered={len(covered)}/32 "
                f"regmaps_used={sorted({s['regmap'] for s in steps if s['regmap']})}")

    def define(name):
        vals = re.findall(rf"#define\s+{name}\s+\(?\s*(\d+)\s*\)?",
                          hdr)
        if len(vals) > 1:
            errors.append(f"{name} defined {len(vals)}x "
                          f"{vals} (redefinition bypass)")
        return int(vals[0]) if vals else None
    vendor = define("MT6899_BP_VENDOR_STEPS")
    ported = define("MT6899_BP_PORTED_STEPS")
    allowed = define("MT6899_SCPSYS_ENABLE_ALLOWED")
    if vendor != VENDOR_STEPS:
        errors.append(f"MT6899_BP_VENDOR_STEPS={vendor} != {VENDOR_STEPS}")
    if ported != nsteps:
        errors.append(f"MT6899_BP_PORTED_STEPS={ported} != counted {nsteps}")
    info.append(f"ported_define={ported} enable_allowed={allowed}")

    proven = check_manifest(root, steps, errors, info)

    # --- bypass: bp_cfg/BUS_PROT direto sem prova completa ---
    direct = 0
    for src_name, src in (("pm-domains.h", hdr), ("bp-steps.h", registry)):
        direct += len(re.findall(
            r"\.bp_cfg\s*(?:\[[^\]]*\])?\s*=", src))
        direct += len(re.findall(r"\bBUS_PROT\w*\s*\(", src))
        direct += len(re.findall(r"\.bus_prot_blocks\s*=", src))
        if re.search(r"\.bp_cfg\b|\bBUS_PROT\w*\s*\(", src) \
                and src_name == "bp-steps.h":
            errors.append("bp-steps.h registry carries direct "
                          "bp_cfg/BUS_PROT code (registry is data)")
    if direct:
        errors.append(f"direct bp_cfg/BUS_PROT entries ({direct}) "
                      "lowered without proven upstream_block mapping "
                      "(registry-complete is not enablement; bypass)")
    for m in re.finditer(
            r"\[(MT6899_BP_REGMAP_\w+)\]\s*=\s*(-?\d+)", registry):
        if int(m.group(2)) != -1:
            errors.append(f"upstream_block[{m.group(1)}]={m.group(2)} "
                          "remapped without proof (EMI/VLP/IFR have "
                          "no proven upstream block; -1 fail-closed)")
    if "mt6899-bp-steps.h" not in hdr:
        errors.append("mt6899-pm-domains.h does not include "
                      "mt6899-bp-steps.h (registry not compiled)")

    # --- regmaps no DTS: phandle nos DOIS controladores, label real ---
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts_files = sorted(dts_dir.glob("*.dts")) + \
        sorted(dts_dir.glob("*.dtsi")) + sorted(dts_dir.glob("*.dtso"))
    dts_text = {}
    for f in dts_files:
        dts_text[f.name] = strip_comments(
            f.read_text(encoding="utf-8", errors="strict"))
    labels = {r: r.replace("-", "_") for r in REGMAPS}
    defined = set()
    for txt in dts_text.values():
        defined |= set(re.findall(r"(?m)^\s*(\w+)\s*:", txt))
    present_by_ctrl = {}
    # Forma real no DTS e phandle-array com virgulas
    # (<&a>, <&b>, ...); a forma de celula unica (<&a &b ...>)
    # tambem e aceita. Qualquer outra coisa (argumento apos o
    # phandle, celula extra, string) e malformada: fail-closed.
    # A sequencia tem que ser EXATAMENTE a ordem vendor/enum
    # infra, emi-nemi, emi-semi, vlp -- trocar nemi/semi, duplicar
    # ou acrescentar phandle nao e o mesmo wiring.
    busprot_re = re.compile(
        r"^(?:\s*<\s*&\w+\s*>\s*,?)+$"
        r"|^\s*<\s*&\w+(?:\s+&\w+)*\s*>\s*$")
    for label in ("scpsys", "hfrpsys"):
        block = node_block(dtsi, label)
        head = block.split("power-domain@", 1)[0]
        props = re.findall(r"mediatek,bus-prot\s*=\s*([^;]*);", head)
        if len(re.findall(r"mediatek,bus-prot\s*=", block)) != len(props):
            errors.append(f"{label}: mediatek,bus-prot em filho "
                          "power-domain nao e wiring do controlador")
        if len(props) > 1:
            errors.append(f"{label}: mediatek,bus-prot duplicated "
                          f"{len(props)}x")
        phandles = []
        if props:
            if busprot_re.match(props[0]):
                phandles = re.findall(r"&(\w+)", props[0])
            else:
                errors.append(
                    f"{label}: mediatek,bus-prot value "
                    f"{props[0].strip()!r} is not a plain phandle "
                    "list (args/cells/strings are fail-closed)")
        want = [labels[r] for r in REGMAPS]
        if phandles and phandles != want:
            errors.append(
                f"{label}: mediatek,bus-prot phandle sequence "
                f"{phandles} != vendor order {want} (EMI nemi/semi "
                "swap, duplicate or extra phandle is not the "
                "proven wiring)")
        present_by_ctrl[label] = [r for r in REGMAPS
                                  if labels[r] in phandles] \
            if phandles == want else []
        for r in present_by_ctrl[label]:
            if labels[r] not in defined:
                errors.append(f"{label}: bus-prot phandle "
                              f"&{labels[r]} has no label definition "
                              "in DTS tree (dangling phandle)")
    present = present_by_ctrl["scpsys"]
    if any(present_by_ctrl.values()) and any(
            len(v) != len(REGMAPS) for v in present_by_ctrl.values()):
        errors.append(f"mediatek,bus-prot phandles per controller "
                      f"{present_by_ctrl} (both controllers need all "
                      "4, partial set is fail-closed)")
    if "bus-prot-names" in dtsi:
        errors.append("bus-prot-names string list is not a phandle "
                      "(string/comment is not a phandle)")
    # wiring prematuro em qualquer .dts/.dtsi/.dtso (override incluso)
    for fname, txt in sorted(dts_text.items()):
        if "access-controllers" in txt:
            errors.append(f"{fname}: access-controllers wired before "
                          "EMI upstream blocks exist (indices would "
                          "misalign bus_prot_blocks)")
        if fname != "mt6899-scpsys.dtsi" and "mediatek,bus-prot" in txt:
            errors.append(f"{fname}: mediatek,bus-prot in override "
                          "file (wiring only in controller definition)")
        if re.search(r"/delete-property/\s*status\s*;", txt):
            errors.append(f"{fname}: /delete-property/ status "
                          "removes disabled (= okay, flip bypass)")
        if re.search(r"/delete-node/\s*&?(scpsys|hfrpsys)\b", txt):
            errors.append(f"{fname}: /delete-node/ controller "
                          "(gate node removal bypass)")
    # 4 syscons: definidos 1x, reg exato, disabled (flip so c/ bp completo)
    SYSCONS = {"infra_ifrbus_ao": 0x1002C000, "emi_nemicfg_ao": 0x10270000,
               "emi_semicfg_ao": 0x1030E000, "vlpcfg": 0x1C00C000}
    syscon_flip = []
    for label, base in SYSCONS.items():
        defs = re.findall(rf"\b{label}\s*:\s*syscon@([0-9a-fA-F]+)\s*\{{",
                          dtsi)
        if len(defs) != 1 or int(defs[0], 16) != base:
            errors.append(f"syscon {label}: defined {len(defs)}x "
                          f"unit={defs} != 1x @{base:x}")
            continue
        body = balanced_block(dtsi, re.search(
            rf"\b{label}\s*:\s*syscon@[0-9a-fA-F]+\s*\{{", dtsi).end())
        reg = re.findall(r"reg\s*=\s*<0\s+(0x[0-9a-fA-F]+)\s+0\s+"
                         r"(0x[0-9a-fA-F]+)>", body or "")
        if len(reg) != 1 or int(reg[0][0], 16) != base or \
                int(reg[0][1], 16) != 0x1000:
            errors.append(f"syscon {label}: reg {reg} != {base:#x}/0x1000")
        sts = re.findall(r'status\s*=\s*"([^"]*)"', body or "")
        if len(sts) != 1:
            errors.append(f"syscon {label}: status x{len(sts)} {sts}")
        elif sts[0] != "disabled":
            syscon_flip.append(f"{label} definition={sts[0]}")
        aliases = label_aliases(
            dtsi, rf"syscon@{base:x}\s*\{{", label,
            list(dts_text.values()))
        for fname, txt in sorted(dts_text.items()):
            for alias in sorted(aliases):
                for m in re.finditer(rf"&{alias}\s*\{{", txt):
                    b = balanced_block(txt, m.end()) or ""
                    for s in re.findall(r'status\s*=\s*"([^"]*)"', b):
                        if s != "disabled":
                            syscon_flip.append(
                                f"&{alias} in {fname}: {s}")
            # reabertura por unit-address: so a definicao no
            # scpsys.dtsi (com a cadeia de labels canonica) vale;
            # qualquer outra syscon@base e merge/redefinicao
            for m in re.finditer(rf"syscon@{base:x}\s*\{{", txt):
                if fname == "mt6899-scpsys.dtsi" and re.search(
                        rf"(?:\w+:\s*)*{label}:\s*"
                        rf"(?:\w+:\s*)*syscon@{base:x}\s*\{{",
                        txt[:m.end()]):
                    continue
                syscon_flip.append(
                    f"syscon@{base:x} reopened in {fname} "
                    "(unit-address bypass)")
            for desc, s in ref_statuses(
                    txt, {f"syscon@{base:x}"}, aliases):
                if s != "disabled":
                    syscon_flip.append(
                        f"{desc} in {fname}: {s} "
                        "(path/overlay bypass)")
    info.append(f"bus-prot syscons disabled, flips={syscon_flip}")
    info.append(f"bus-prot regmap phandles in DTS: {present_by_ctrl}")

    bp_complete = (proven and allowed == 1 and all(
        len(v) == len(REGMAPS) for v in present_by_ctrl.values()))
    if syscon_flip and not bp_complete:
        errors.append(f"syscon flip {syscon_flip} without complete "
                      "proven bp (fail closed)")
    if allowed == 1 and not bp_complete:
        errors.append("ENABLE_ALLOWED=1 but bp_cfg incomplete/unproven "
                      f"(steps={nsteps}/{VENDOR_STEPS}, proven={proven}, "
                      f"regmaps={present_by_ctrl})")

    # --- status: QUALQUER nao-disabled, sem mascara por override ---
    # Ordem de include nao e ordem alfabetica: um override disabled
    # nunca mascara um okay em outro arquivo. Fail-closed = qualquer
    # status != "disabled" (definicao, &label, reabertura por
    # unit-address, em qualquer .dts/.dtsi/.dtso) e flip.
    unit = {"scpsys": "1c001000", "hfrpsys": "1163e000"}
    flip = {label: [] for label in unit}
    ctrl_aliases = {
        label: label_aliases(
            dtsi, rf"power-controller@{unit[label]}\s*\{{", label,
            list(dts_text.values()))
        for label in unit}
    for fname, txt in sorted(dts_text.items()):
        for label in unit:
            for alias in sorted(ctrl_aliases[label]):
             for m in re.finditer(rf"&{alias}\s*\{{", txt):
                body = balanced_block(txt, m.end())
                if body is None:
                    errors.append(f"{fname}: &{label} unbalanced")
                    continue
                for s in re.findall(r'status\s*=\s*"([^"]*)"', body):
                    if s != "disabled":
                        flip[label].append(f"&{label} in {fname}: {s}")
            for m in re.finditer(
                    rf"power-controller@{unit[label]}\s*\{{", txt):
                if fname == "mt6899-scpsys.dtsi":
                    continue  # a definicao, checada abaixo
                body = balanced_block(txt, m.end())
                if body is None:
                    continue
                for s in re.findall(r'status\s*=\s*"([^"]*)"', body):
                    if s != "disabled":
                        flip[label].append(
                            f"power-controller@{unit[label]} reopened "
                            f"in {fname}: {s}")
            for desc, s in ref_statuses(
                    txt, {f"power-controller@{unit[label]}"},
                    ctrl_aliases[label]):
                if s != "disabled":
                    flip[label].append(
                        f"{desc} in {fname}: {s} "
                        "(path/overlay bypass)")
    for label, sec in (("scpsys", "SPM"), ("hfrpsys", "HFRP")):
        if len(re.findall(rf"\b{label}\s*:\s*power-controller@",
                          dtsi)) != 1:
            errors.append(f"{label}: controller node defined != 1x "
                          "in mt6899-scpsys.dtsi")
        block = node_block(dtsi, label)
        statuses = top_statuses(block)
        if len(statuses) > 1:
            errors.append(f"{label}: duplicate status {statuses} "
                          "(dtc last-wins bypass)")
        if not statuses:
            flip[label].append("status ausente (= okay em DTS)")
        for s in statuses:
            if s != "disabled":
                flip[label].append(f"definition status={s!r}")
        info.append(f"{label}: definition statuses={statuses} "
                    f"flip_attempts={flip[label]}")
        if flip[label] and not bp_complete:
            errors.append(
                f"{label} status flip {flip[label]} without complete "
                f"proven bp_cfg: steps {nsteps}/{VENDOR_STEPS}, "
                f"proven={proven}, regmaps {present_by_ctrl}, "
                f"enable_allowed={allowed} -- EMI nemi/semi "
                "bus-protection has no upstream block, fail closed")
        regs = [int(x) for x in
                re.findall(r"power-domain@[0-9a-fA-F]+\s*\{\s*reg\s*=\s*"
                           r"<(\d+)>", block)]
        if len(regs) != len(set(regs)):
            errors.append(f"{label}: duplicate power-domain regs {regs}")
        for r in regs:
            if r not in ids[sec]:
                errors.append(f"{label}: power-domain reg {r} outside "
                              f"{sec} id space")
            if sec == "HFRP" and r in HFRP_NON_DIRECT:
                errors.append(f"hfrpsys: reg {r} is HW-voter/mm-infra, "
                              "must not sit on direct-ctl controller")
        info.append(f"{label}: DTS power-domain regs={sorted(regs)}")
    return errors, info


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".",
                    help="repo root (default: cwd)")
    args = ap.parse_args(argv)
    try:
        errors, info = check(Path(args.root))
    except BadInput as e:
        print(f"BAD-INPUT: {e}")
        return 2
    for line in info:
        print(f"INFO {line}")
    for e in errors:
        print(f"FAIL {e}")
    print("PASS emi-busprot gate (fail-closed)" if not errors
          else f"FAIL emi-busprot gate: {len(errors)} violation(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
