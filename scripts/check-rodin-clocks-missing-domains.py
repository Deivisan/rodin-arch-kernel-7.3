#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Censo fail-closed: 6 dominios de clock MT6899 sem provider real.

NAO-FLASHABLE, HW=0. Oraculo (vendor/patches 0011-0012/0119):
so topckgen e apmixedsys tem driver que registra provider.
Os 6 faltantes, com dados oraculo pinados (backlog-2309
lane04: substring/comentario nao conta mais):

  1. infra_infracfg_ao_reg @0x10001000 label
     infra_infracfg_ao_reg_clk - no+binding, SEM driver 7.3
  2. pericfg_ao @0x11036000 label pericfg_ao_clk - idem
     (consumidores i2c/spi/sensores referenciam &pericfg_ao_clk:
     flip de consumidor sem este provider = defer eterno)
  3. vlp_cksys - AUSENTE: sem no, sem enum no binding, sem
     objeto no Makefile, sem driver (patch 0012 tinha
     clk-mt6899-vlpckgen.c; binding veda o compatible ate
     no+driver+objeto pousarem juntos). Sem reg oraculo na
     arvore: nenhum e inventado aqui.
  4. mmsys0 @0x14000000 dispsys_config_clk /
  5. mmsys1 @0x14200000 dispsys1_config_clk (unico com
     mediatek,mm-hw-ccf) /
  6. ovlsys_config @0x14400000 ovlsys_config_clk - nos+
     binding+skeleton clk-mt6899-mmsys.c que defere
     (-EPROBE_DEFER via dev_err_probe), sem registrar
     provider (gate table vendor fora da arvore)

Prova forte: enum vem do YAML parseado (comentario nao
conta), C e lido sem comentarios (defer/provider em
comentario nao conta nem esconde), registro de provider
reprova em qualquer grafia (of_clk_add_provider,
of_clk_add_hw_provider, clk_hw_register, clk_register),
label/reg/status/extras exatos por no, e no canonico unico
e fechado: reabrir por &label ou pelo caminho, duplicar
label/unit/compatible ou um segundo status= mudaria o
status efetivo sem tocar o corpo medido, entao reprova.
Dominio so sai do
censo com no+binding+driver+objeto+checker juntos, medido,
com OK do Deivison. Nunca afrouxa p/ passar.
Usage: $0 [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
CLOCK = "Documentation/devicetree/bindings/clock/mediatek,mt6899-clock.yaml"
MMSYS = "Documentation/devicetree/bindings/clock/mediatek,mt6899-mmsys-clock.yaml"
MMSYS_C = "drivers/clk/mediatek/clk-mt6899-mmsys.c"
TOP_C = "drivers/clk/mediatek/clk-mt6899.c"
APM_C = "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
MAKEFILE = "drivers/clk/mediatek/Makefile.mt6899"

# dominio -> (label, compatible, reg, binding, estado)
ORACLE = {
    "infra": ("infra_infracfg_ao_reg_clk",
              "mediatek,mt6899-infra_infracfg_ao_reg",
              0x10001000, "clock", "sem-driver"),
    "pericfg": ("pericfg_ao_clk", "mediatek,mt6899-pericfg_ao",
                0x11036000, "clock", "sem-driver"),
    "mmsys0": ("dispsys_config_clk", "mediatek,mt6899-mmsys0",
               0x14000000, "mmsys", "skeleton"),
    "mmsys1": ("dispsys1_config_clk", "mediatek,mt6899-mmsys1",
               0x14200000, "mmsys", "skeleton"),
    "ovlsys": ("ovlsys_config_clk",
               "mediatek,mt6899-ovlsys_config",
               0x14400000, "mmsys", "skeleton"),
}
VLP = "mediatek,mt6899-vlp_cksys"
assert len(ORACLE) + 1 == 6
PROVIDER_TOKENS = ("of_clk_add_provider", "of_clk_add_hw_provider",
                   "clk_hw_register", "clk_register")


def _strip_comments(text):
    """Remove comentarios C/DTS sem apagar codigo entre strings.

    Scanner string/char-aware (lote 0386): "/*", "*/" ou "//"
    dentro de string/char nao abre nem fecha comentario, entao
    um token real entre duas strings assim continua visivel ao
    censo. Comentario vira espaco (como na fase de traducao do
    C: nao cola tokens vizinhos) preservando newlines. Literal
    nao terminado na linha e abandonado no newline, para nao
    engolir o resto do arquivo (fail-closed).
    """
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                break
            out.append(" ")
            out.extend("\n" for ch in text[i:end + 2] if ch == "\n")
            i = end + 2
        elif c == "/" and nxt == "/":
            end = text.find("\n", i + 2)
            if end == -1:
                break
            out.append(" ")
            i = end
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] not in (c, "\n"):
                j += 2 if text[j] == "\\" else 1
            if j < n and text[j] == c:
                j += 1
            out.append(text[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _nodes(dtsi):
    """label -> (unit-address, corpo) sem comentarios."""
    body = _strip_comments(dtsi)
    return {m.group(1): (int(m.group(2), 16), m.group(3))
            for m in re.finditer(
                r"(\w+):\s*[\w-]+@([0-9a-fA-F]+)\s*\{([^{}]*)\};",
                body)}


def _enum_of(yaml_text):
    """Enums de properties.compatible do YAML parseado."""
    try:
        doc = yaml.safe_load(yaml_text)
    except Exception:
        return None
    node = ((doc or {}).get("properties") or {}).get("compatible")
    out = set()

    def walk(n):
        if isinstance(n, dict):
            for k, v in n.items():
                if k == "enum" and isinstance(v, list):
                    out.update(x for x in v if isinstance(x, str))
                else:
                    walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(node)
    return out


def check_texts(t):
    """Funcao pura (mutacao em memoria no teste). [] = PASS.

    t: dict com chaves dtsi/clock/mmsys/mmsys_c/top_c/apm_c/makefile
    """
    errs = []
    dtsi_code = _strip_comments(t["dtsi"])
    nodes = _nodes(t["dtsi"])
    enums = {"clock": _enum_of(t["clock"]),
             "mmsys": _enum_of(t["mmsys"])}
    code = {k: _strip_comments(t[k])
            for k in ("mmsys_c", "top_c", "apm_c")}
    drivers = code["top_c"] + code["apm_c"] + code["mmsys_c"]

    for dom, (label, compat, reg, binding, estado) in ORACLE.items():
        if label not in nodes:
            errs.append(f"{dom}: label {label} ausente do clocks.dtsi")
            continue
        unit, node = nodes[label]
        # No unico e fechado: &label { status = "okay"; },
        # reabertura pelo caminho (unit-address repetido),
        # label/compatible duplicados ou um segundo status=
        # no corpo mudam o no efetivo sem tocar o corpo
        # canonico medido abaixo.
        if len(re.findall(rf"\b{label}\s*:", dtsi_code)) != 1 \
                or re.search(rf"&{label}\b\s*\{{", dtsi_code) \
                or len(re.findall(rf"@0*{reg:x}\b", dtsi_code,
                                  re.IGNORECASE)) != 1 \
                or dtsi_code.count(f'"{compat}"') != 1:
            errs.append(f"{dom}: no reaberto/duplicado fora do "
                        "canonico (label/unit/compatible "
                        "nao unicos)")
        if len(re.findall(r"\bstatus\s*=", node)) != 1:
            errs.append(f"{dom}: status duplicado no no "
                        "canonico")
        if unit != reg:
            errs.append(f"{dom}: unit-address {unit:#x} != {reg:#x}")
        m = re.findall(r'compatible\s*=\s*([^;]+);', node)
        got = re.findall(r'"([^"]+)"', m[0]) if len(m) == 1 else []
        want = [compat] + (["syscon"] if binding == "mmsys" else [])
        if got != want:
            errs.append(f"{dom}: compatible {got} != {want}")
        regs = re.findall(
            r"reg\s*=\s*<\s*0\s+(0x[0-9a-fA-F]+)\s+0\s+0x1000\s*>;",
            node)
        if [int(r, 16) for r in regs] != [reg]:
            errs.append(f"{dom}: reg {regs} != oraculo {reg:#x}")
        if len(re.findall(r'status\s*=\s*"disabled"\s*;', node)) != 1:
            errs.append(f"{dom}: status != 1x disabled")
        if len(re.findall(r"#clock-cells\s*=\s*<1>\s*;", node)) != 1:
            errs.append(f"{dom}: #clock-cells != 1x <1>")
        if enums[binding] is None or compat not in enums[binding]:
            errs.append(f"{dom}: {compat} fora do enum parseado "
                        f"do binding {binding}")
        if "mediatek,hardware-voter" in node:
            errs.append(f"{dom}: hardware-voter proibido (so top/apm)")
        mm = "mediatek,mm-hw-ccf" in node
        if mm != (dom == "mmsys1"):
            errs.append(f"{dom}: mm-hw-ccf "
                        f"{'presente' if mm else 'ausente'} "
                        "(so mmsys1 pode ter)")
        if estado == "sem-driver" and compat in drivers:
            errs.append(f"{dom}: driver apareceu sem sair do censo "
                        "(exige no+binding+objeto+checker juntos)")

    # 4-6: skeleton defere em codigo e nao registra provider
    for dom, (_, compat, _, _, estado) in ORACLE.items():
        if estado == "skeleton" and compat not in code["mmsys_c"]:
            errs.append(f"skeleton: {compat} sem match no mmsys.c")
    if "-EPROBE_DEFER" not in code["mmsys_c"] \
            or "dev_err_probe" not in code["mmsys_c"]:
        errs.append("skeleton: defer (dev_err_probe -EPROBE_DEFER) "
                    "sumiu do codigo")
    for tok in PROVIDER_TOKENS:
        if tok in code["mmsys_c"]:
            errs.append(f"skeleton: {tok} registra provider sem "
                        "gate table vendor")

    # 3: vlp_cksys ausente por completo (entrada parcial = FAIL)
    if VLP in _strip_comments(t["dtsi"]):
        errs.append("vlp: no no DTS sem driver/objeto/checker juntos")
    if any(e and VLP in e for e in enums.values()):
        errs.append("vlp: compatible no enum sem no/driver juntos")
    if VLP in drivers:
        errs.append("vlp: driver presente sem no/binding/objeto juntos")
    obj = [ln for ln in t["makefile"].splitlines()
           if ln.startswith("obj-")]
    if any("vlpckgen" in ln for ln in obj):
        errs.append("vlp: clk-mt6899-vlpckgen.o no Makefile sem o resto")
    # Lote-0435: o Makefile so era lido p/ vlpckgen -- tirar
    # clk-mt6899-mmsys.o da linha obj passava rc=0 e o
    # skeleton nem compilava (censo afirmando defer de driver
    # ausente; idem objeto novo de dominio sem-driver).
    # Linha obj exata e unica: objeto entra/sai com o censo.
    if obj != ["obj-$(CONFIG_COMMON_CLK_MT6899) += clk-mt6899.o "
               "clk-mt6899-apmixedsys.o clk-mt6899-mmsys.o"]:
        errs.append(f"makefile: linha obj {obj} != exata "
                    "(top+apmixedsys+mmsys, nada mais)")

    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    rels = {"dtsi": DTSI, "clock": CLOCK, "mmsys": MMSYS,
            "mmsys_c": MMSYS_C, "top_c": TOP_C, "apm_c": APM_C,
            "makefile": MAKEFILE}
    texts = {}
    for key, rel in rels.items():
        p = root / rel
        if not p.is_file():
            print(f"FAIL: ausente {rel}", file=sys.stderr)
            return 1
        texts[key] = p.read_text()
    errs = check_texts(texts)
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS clocks-missing-domains: 6/6 sem provider real "
          "(infra/pericfg sem driver, vlp ausente, "
          "mmsys0/mmsys1/ovlsys skeleton defer; label/reg/enum "
          "oraculo), todos disabled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
