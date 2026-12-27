#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Censo fail-closed: 6 dominios de clock MT6899 sem provider real.

NAO-FLASHABLE, HW=0. Oraculo (vendor/patches 0011-0012/0119 e
binding atual): dos dominios de clock do MT6899, so topckgen e
apmixedsys tem driver que registra provider. Os 6 faltantes:

  1. infra_infracfg_ao_reg - no DTS+binding, SEM driver 7.3
  2. pericfg_ao            - no DTS+binding, SEM driver 7.3
     (consumidores i2c/spi/sensores referenciam &pericfg_ao_clk:
     flip de consumidor sem este provider = defer eterno)
  3. vlp_cksys             - AUSENTE: sem no, sem enum no
     binding, sem objeto no Makefile, sem driver (patch 0012
     tinha clk-mt6899-vlpckgen.c; binding atual veda aceitar o
     compatible ate no+driver+objeto pousarem juntos)
  4. mmsys0 / 5. mmsys1 / 6. ovlsys_config - nos+binding+
     skeleton clk-mt6899-mmsys.c que defere (-EPROBE_DEFER),
     sem registrar provider (gate table vendor fora da arvore)

Este checker pina esse estado: qualquer flip okay, provider
registrado no skeleton, driver novo p/ infra/pericfg ou entrada
parcial do vlp (so binding, so no, so objeto) reprova. Dominio
so sai do censo com no+binding+driver+objeto+checker juntos,
medido, com OK do Deivison. Nunca afrouxa p/ passar.
Usage: $0 [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
CLOCK = "Documentation/devicetree/bindings/clock/mediatek,mt6899-clock.yaml"
MMSYS = "Documentation/devicetree/bindings/clock/mediatek,mt6899-mmsys-clock.yaml"
MMSYS_C = "drivers/clk/mediatek/clk-mt6899-mmsys.c"
TOP_C = "drivers/clk/mediatek/clk-mt6899.c"
APM_C = "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
MAKEFILE = "drivers/clk/mediatek/Makefile.mt6899"

# dominio -> (compatible, estado esperado)
SEM_DRIVER = {
    "infra": "mediatek,mt6899-infra_infracfg_ao_reg",
    "pericfg": "mediatek,mt6899-pericfg_ao",
}
SKELETON = {
    "mmsys0": "mediatek,mt6899-mmsys0",
    "mmsys1": "mediatek,mt6899-mmsys1",
    "ovlsys": "mediatek,mt6899-ovlsys_config",
}
VLP = "mediatek,mt6899-vlp_cksys"
assert len(SEM_DRIVER) + len(SKELETON) + 1 == 6


def _nodes(dtsi):
    """compatible -> corpo do no (sem comentarios)."""
    body = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    out = {}
    for m in re.finditer(r"compatible\s*=\s*\"([^\"]+)\"[^;]*;(.*?)\n\t\t\};",
                         body, flags=re.S):
        out[m.group(1)] = m.group(2)
    return out


def check_texts(t):
    """Funcao pura (mutacao em memoria no teste). [] = PASS.

    t: dict com chaves dtsi/clock/mmsys/mmsys_c/top_c/apm_c/makefile
    """
    errs = []
    nodes = _nodes(t["dtsi"])
    drivers = t["top_c"] + t["apm_c"] + t["mmsys_c"]

    for dom, compat in {**SEM_DRIVER, **SKELETON}.items():
        node = nodes.get(compat)
        if node is None:
            errs.append(f"{dom}: no {compat} ausente do clocks.dtsi")
            continue
        if 'status = "disabled"' not in node:
            errs.append(f"{dom}: no sem status disabled (flip sem provider)")
        if "#clock-cells = <1>" not in node:
            errs.append(f"{dom}: #clock-cells != <1>")
        binding = t["clock"] if dom in SEM_DRIVER else t["mmsys"]
        if compat not in binding:
            errs.append(f"{dom}: {compat} fora do enum do binding")
        if "mediatek,hardware-voter" in node:
            errs.append(f"{dom}: hardware-voter proibido (so top/apm)")

    # 1-2: sem driver = compatible nao pode aparecer em drivers/clk
    for dom, compat in SEM_DRIVER.items():
        if compat in drivers:
            errs.append(f"{dom}: driver apareceu sem sair do censo "
                        "(exige no+binding+objeto+checker juntos)")

    # 4-6: skeleton defere e nao registra provider
    for compat in SKELETON.values():
        if compat not in t["mmsys_c"]:
            errs.append(f"skeleton: {compat} sem match no mmsys.c")
    if "-EPROBE_DEFER" not in t["mmsys_c"]:
        errs.append("skeleton: -EPROBE_DEFER sumiu (gate table nao provada)")
    if "of_clk_add_hw_provider" in t["mmsys_c"]:
        errs.append("skeleton: registrou provider sem gate table vendor")

    # 3: vlp_cksys ausente por completo (entrada parcial = FAIL)
    if VLP in t["dtsi"]:
        errs.append("vlp: no no DTS sem driver/objeto/checker juntos")
    if VLP in t["clock"] or VLP in t["mmsys"]:
        errs.append("vlp: compatible no binding sem no/driver juntos")
    if VLP in drivers:
        errs.append("vlp: driver presente sem no/binding/objeto juntos")
    obj = [ln for ln in t["makefile"].splitlines()
           if ln.startswith("obj-")]
    if any("vlpckgen" in ln for ln in obj):
        errs.append("vlp: clk-mt6899-vlpckgen.o no Makefile sem o resto")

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
          "(infra+pericfg sem driver, vlp ausente, "
          "mmsys0/mmsys1/ovlsys skeleton defer), todos disabled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
