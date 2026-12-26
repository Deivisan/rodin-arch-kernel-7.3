#!/usr/bin/env python3
"""Gate fail-closed: EMI bus-protection do SCPSYS/HFRPSYS MT6899 (7.3).

NAO-FLASHABLE, HW=0. Le as fontes reais (nunca manifesto):
  arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi (+ overrides &scpsys/
  &hfrpsys em todos os mt6899*.dtsi do mesmo diretorio)
  drivers/pmdomain/mediatek/mt6899-pm-domains.h
  include/dt-bindings/power/mediatek,mt6899-power.h

Fato vendor (mtk-scpsys-mt6899.c, kernel_device_modules-6.6): a
bp_table tem 62 steps sobre 32 dominios (7 SPM + 25 HFRP) usando os
regmaps infra-ifrbus-ao, emi-nemicfg-ao, emi-semicfg-ao e vlpcfg.
Upstream nao tem blocos bus-prot EMI/VLP: bp_cfg esta vazio. Ligar um
dominio sem bus-protection pode travar o barramento/EMI, logo:

  PASS  controladores disabled (ou override disabled) com bp incompleto
  FAIL  status "okay" (definicao ou override) sem bp_cfg completo:
        MT6899_BP_PORTED_STEPS == 62 contados de verdade no header
        (linhas MT6899_BP_STEP(...) fora de comentario), os 4 regmaps
        referenciados no DTS e MT6899_SCPSYS_ENABLE_ALLOWED == 1
  FAIL  define mentiroso: PORTED_STEPS != steps contados, ou
        ENABLE_ALLOWED == 1 com bp incompleto
  FAIL  regmap parcial no DTS (algum dos 4 sem os outros)
  FAIL  mapa de dominios quebrado: IDs nao-contiguos, total != 32,
        reg de power-domain fora do ID space, duplicado, ou dominio
        HW-voter/mm-infra exposto no controlador direct-ctl
  FAIL  .bp_cfg nao-vazio sem steps contaveis (formato nao auditavel)

Exit 0 = pass, 1 = gate violado, 2 = entrada ruim. Somente leitura.
"""
import argparse
import re
import sys
from pathlib import Path

VENDOR_STEPS = 62
REGMAPS = ("infra-ifrbus-ao", "emi-nemicfg-ao", "emi-semicfg-ao", "vlpcfg")
# HFRP ids sem direct-ctl: mm-infra (0, hole) + HW-voter (1,5,6,7,8,9,18)
HFRP_NON_DIRECT = {0, 1, 5, 6, 7, 8, 9, 18}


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
    ids = {"SPM": {}, "HFRP": {}}
    section = None
    for line in text.splitlines():
        if "SPM (" in line:
            section = "SPM"
        elif "HFRP (" in line:
            section = "HFRP"
        m = re.match(r"#define\s+(MT6899_POWER_DOMAIN_\w+)\s+(\d+)", line)
        if m and section:
            ids[section][int(m.group(2))] = m.group(1)
    return ids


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


def check(root):
    errors, info = [], []
    dtsi_rel = "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
    dtsi = strip_comments(read(root, dtsi_rel))
    hdr = strip_comments(read(
        root, "drivers/pmdomain/mediatek/mt6899-pm-domains.h"))
    power = read(root, "include/dt-bindings/power/mediatek,mt6899-power.h")

    ids = parse_power_ids(power)
    for sec, want in (("SPM", 7), ("HFRP", 25)):
        if sorted(ids[sec]) != list(range(want)):
            errors.append(f"{sec} ids {sorted(ids[sec])} != 0..{want - 1}")
    total = sum(len(v) for v in ids.values())
    if total != 32:
        errors.append(f"total domains {total} != 32")
    info.append(f"domains: SPM={len(ids['SPM'])} HFRP={len(ids['HFRP'])} "
                f"total={total}")

    # --- bp_cfg no header: steps contaveis, nao o define sozinho ---
    steps = len(re.findall(r"\bMT6899_BP_STEP\s*\(", hdr))
    bp_cfg_bodies = re.findall(r"\.bp_cfg\s*=\s*\{([^}]*)\}", hdr)
    if any(b.strip() for b in bp_cfg_bodies) and not steps:
        errors.append(".bp_cfg non-empty without countable MT6899_BP_STEP")
    def define(name):
        m = re.search(rf"#define\s+{name}\s+(\d+)", hdr)
        return int(m.group(1)) if m else None
    vendor = define("MT6899_BP_VENDOR_STEPS")
    ported = define("MT6899_BP_PORTED_STEPS")
    allowed = define("MT6899_SCPSYS_ENABLE_ALLOWED")
    if vendor != VENDOR_STEPS:
        errors.append(f"MT6899_BP_VENDOR_STEPS={vendor} != {VENDOR_STEPS}")
    if ported != steps:
        errors.append(f"MT6899_BP_PORTED_STEPS={ported} != counted {steps}")
    info.append(f"bp steps: counted={steps}/{VENDOR_STEPS} "
                f"ported_define={ported} enable_allowed={allowed}")

    # --- regmaps no DTS real ---
    present = [r for r in REGMAPS
               if r in dtsi or r.replace("-", "_") in dtsi]
    if present and len(present) != len(REGMAPS):
        errors.append(f"partial bus-prot regmaps in DTS: {present}, "
                      f"missing {[r for r in REGMAPS if r not in present]}")
    info.append(f"bus-prot regmaps in DTS: {present or 'none'}")

    bp_complete = (steps == VENDOR_STEPS and len(present) == len(REGMAPS)
                   and allowed == 1)
    if allowed == 1 and not bp_complete:
        errors.append("ENABLE_ALLOWED=1 but bp_cfg incomplete "
                      f"(steps={steps}/{VENDOR_STEPS}, regmaps={present})")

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
                f"bp_cfg: steps {steps}/{VENDOR_STEPS}, regmaps "
                f"{present}, enable_allowed={allowed} -- EMI nemi/semi "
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
