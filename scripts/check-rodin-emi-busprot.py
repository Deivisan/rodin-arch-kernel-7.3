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


def top_status(block):
    """status no nivel do controlador (antes do 1o power-domain filho)."""
    head = block.split("power-domain@", 1)[0]
    m = re.search(r'status\s*=\s*"([^"]*)"', head)
    return m.group(1) if m else None  # ausente = okay em DTS


def parse_steps(registry, by_name, errors):
    """Steps estruturados do registry; malformado vira erro, nao some."""
    # a definicao da macro nao e um step
    body = re.sub(r"#define\s+MT6899_BP_STEP\b[^\n]*(?:\\\n[^\n]*)*",
                  "", registry)
    raw = len(re.findall(r"\bMT6899_BP_STEP\s*\(", body))
    steps = []
    for m in STEP_RE.finditer(body):
        ctrl_e, dom, reg_e, set_o, clr_o, sta_o, mask, ref = m.groups()
        step = {"ctrl": CTRL_ENUM.get(ctrl_e), "domain": dom,
                "regmap": REGMAP_ENUM.get(reg_e),
                "set": int(set_o, 0), "clr": int(clr_o, 0),
                "sta": int(sta_o, 0), "mask": int(mask, 0),
                "vendor_ref": ref}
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
        if not step["mask"]:
            errors.append(f"step {dom}: zero mask (placeholder?)")
        if not re.fullmatch(r"mtk-scpsys-mt6899\.c:[1-9]\d*", ref):
            errors.append(f"step {dom}: vendor_ref {ref!r} != "
                          "mtk-scpsys-mt6899.c:<line>")
        steps.append(step)
    if raw != len(steps):
        errors.append(f"{raw - len(steps)} MT6899_BP_STEP call(s) not "
                      "in structured 8-arg form (unauditable)")
    tuples = [tuple(sorted(s.items())) for s in steps]
    for t, n in Counter(tuples).items():
        if n > 1:
            errors.append(f"duplicate step x{n}: {dict(t)['domain']} "
                          f"{dict(t)['regmap']}")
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
    sha_ok = isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)
    if extracted and not sha_ok:
        errors.append("manifest extracted=true without pinned vendor "
                      "sha256 (64 hex)")
    msteps = man.get("steps")
    if not isinstance(msteps, list):
        errors.append("manifest steps is not a list")
        msteps = []
    def norm(s):
        if not isinstance(s, dict):
            return None
        try:
            return (s["ctrl"], s["domain"], s["regmap"], int(s["set"]),
                    int(s["clr"]), int(s["sta"]), int(s["mask"]),
                    s["vendor_ref"])
        except (KeyError, TypeError, ValueError):
            return None
    man_tuples = Counter(norm(s) for s in msteps)
    if None in man_tuples:
        errors.append("manifest has malformed step entries")
        del man_tuples[None]
    hdr_tuples = Counter(
        (s["ctrl"], s["domain"], s["regmap"], s["set"], s["clr"],
         s["sta"], s["mask"], s["vendor_ref"]) for s in steps)
    if hdr_tuples != man_tuples:
        only_hdr = sum((hdr_tuples - man_tuples).values())
        only_man = sum((man_tuples - hdr_tuples).values())
        errors.append(f"registry/manifest mismatch: {only_hdr} step(s) "
                      f"without manifest proof, {only_man} manifest "
                      "step(s) not in registry -- unproven steps "
                      "cannot open the gate")
    complete = (extracted and sha_ok and len(msteps) == VENDOR_STEPS
                and hdr_tuples == man_tuples
                and len(steps) == VENDOR_STEPS)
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
        m = re.search(rf"#define\s+{name}\s+(\d+)", hdr)
        return int(m.group(1)) if m else None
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
    bp_cfg_bodies = re.findall(r"\.bp_cfg\s*=\s*\{([^}]*)\}", hdr)
    direct = len(re.findall(
        r"\bBUS_PROT_(?:WR|WR_IGN|UPDATE|WR_IGN_SUBCLK|INFRA_\w+)\s*\(",
        hdr))
    if (any(b.strip() for b in bp_cfg_bodies) or direct) and not proven:
        errors.append(f"direct bp_cfg/BUS_PROT entries ({direct}) "
                      "without proven complete manifest (bypass)")
    if "mt6899-bp-steps.h" not in hdr:
        errors.append("mt6899-pm-domains.h does not include "
                      "mt6899-bp-steps.h (registry not compiled)")

    # --- regmaps no DTS: phandle no mediatek,bus-prot, nao string ---
    labels = {r: r.replace("-", "_") for r in REGMAPS}
    prop = re.search(r"mediatek,bus-prot\s*=\s*<([^>]*)>", dtsi)
    phandles = re.findall(r"&(\w+)", prop.group(1)) if prop else []
    present = [r for r in REGMAPS if labels[r] in phandles]
    mentioned = [r for r in REGMAPS
                 if r in dtsi or labels[r] in dtsi]
    if mentioned and len(present) != len(REGMAPS):
        errors.append(f"bus-prot regmaps mentioned {mentioned} but "
                      f"mediatek,bus-prot phandles only {present} "
                      "(string/comment is not a phandle; partial "
                      "regmap set is fail-closed)")
    info.append(f"bus-prot regmap phandles in DTS: {present or 'none'}")

    bp_complete = proven and len(present) == len(REGMAPS) and allowed == 1
    if allowed == 1 and not bp_complete:
        errors.append("ENABLE_ALLOWED=1 but bp_cfg incomplete/unproven "
                      f"(steps={nsteps}/{VENDOR_STEPS}, proven={proven}, "
                      f"regmaps={present})")

    # --- status dos controladores + overrides em toda a arvore mt6899 ---
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    overrides = {}
    for f in sorted(dts_dir.glob("mt6899*.dtsi")) + \
            sorted(dts_dir.glob("mt6899*.dts")):
        t = strip_comments(f.read_text(encoding="utf-8", errors="strict"))
        for label in ("scpsys", "hfrpsys"):
            for m in re.finditer(rf"&{label}\s*\{{(.*?)\n\}};", t, re.S):
                s = re.search(r'status\s*=\s*"([^"]*)"', m.group(1))
                if s:
                    overrides.setdefault(label, []).append(
                        (f.name, s.group(1)))
    for label, sec in (("scpsys", "SPM"), ("hfrpsys", "HFRP")):
        block = node_block(dtsi, label)
        status = top_status(block)
        for fname, s in overrides.get(label, []):
            info.append(f"&{label} override in {fname}: {s}")
            status = s  # ultimo override vence (ordem de arquivo)
        info.append(f"{label}: effective status={status!r}")
        if status != "disabled" and not bp_complete:
            errors.append(
                f"{label} status={status!r} (flip) without complete "
                f"proven bp_cfg: steps {nsteps}/{VENDOR_STEPS}, "
                f"proven={proven}, regmaps {present}, "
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
