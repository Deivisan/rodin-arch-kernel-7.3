#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Inventario fail-closed dos providers de clock MT6899 (7.3).

NAO-FLASHABLE, HW=0, issues #6 (G2) e #23 (providers). Os
checkers vizinhos conferem fatias (ids do header entre si,
bound do indice, binding clock/mmsys, dominios faltantes),
mas nenhum fecha o inventario inteiro nos 4 lados:
binding x no DTS x driver (of_match) x defconfig, com todo
id consumido existindo num header dt-bindings.

Antes desta lane, pericfg_ao 38 e imp_iic_wrap 1/3 so
existiam como numero cru no DTS + pin dentro do
check-rodin-clk-index-bounds.py: nenhum header declarava o
id, entao renumerar o DTS e o pin juntos passava. Agora o
id mora em mt6899-pericfg-clk.h / mt6899-imp-iic-wrap-clk.h
e este checker reprova (exit 1) se:

- provider #clock-cells novo/desconhecido aparece no DTS,
  com ou sem label e com <1> ou <0x1> (inventario fechado
  abaixo; *-shape.dts sao stubs de dtc,
  fora do inventario de providers, dentro como consumidores);
- compatible do no != inventario, ou some do binding;
- provider #clock-cells=<1> sem status="disabled" (fixed
  clock #clock-cells=<0> e a unica excecao implicita),
  inclusive via override de board/overlay que sobrescreve
  a definicao disabled sem passar pelo &label auditavel:
  &label { status="okay"; }, referencia por caminho
  &{/soc/no@endereco} { ... }, reabertura do no pelo
  nome@endereco, ou /delete-property/ status (apagar o
  disabled habilita por padrao);
- consumidor com phandle cru (clocks = <0x.. id>) sem
  &label auditavel, ou referencia id fora do conjunto
  declarado do
  provider no header (orfa), macro de outro namespace, ou
  provider sem conjunto declarado (infra/ufscfg/afe);
- consumidor habilitado de provider disabled: status
  "okay", "ok" (alias valido no DT) ou ausente (habilitado
  por padrao); so "disabled" explicito passa;
- driver some do of_match (topckgen/apmixedsys/mmsys),
  esqueleto sem driver ganha of_match calado, objeto some
  do Makefile.mt6899 ou CONFIG_COMMON_CLK_MT6899 != y;
- id pericfg/imp renumera (mapa exato, ABI do DTS).

Esqueletos declarados (sem driver, sem consumidor, sem id
inventado): infra_infracfg_ao_reg, ufscfg_ao/pdn, afe_clk.
mmsys registra nada e defere; topckgen defere no guard de
pais; apmixedsys registra provider sem habilitar hardware
(prepare e quem escreve, e o no esta disabled + binding
const disabled). Nada aqui autoriza flip.

Usage: check-rodin-clk-orphan-ids.py [tree-root]
"""
import re
import sys
from pathlib import Path

# label -> (compatible, cells, prefixo de ids no header|None,
#           estado: driver|defer|sem-driver|fixed)
PROVIDERS = {
    "clk26m": ("fixed-clock", 0, None, "fixed"),
    "clk13m": ("fixed-clock", 0, None, "fixed"),
    "ulposc": ("fixed-clock", 0, None, "fixed"),
    "topckgen_clk": ("mediatek,mt6899-topckgen", 1,
                     "CLK_TOP_", "defer"),
    "apmixedsys_clk": ("mediatek,mt6899-apmixedsys", 1,
                       "CLK_APMIXED_", "driver"),
    "infra_infracfg_ao_reg_clk": (
        "mediatek,mt6899-infra_infracfg_ao_reg", 1, None,
        "sem-driver"),
    "pericfg_ao_clk": ("mediatek,mt6899-pericfg_ao", 1,
                       "CLK_PERAOP_", "sem-driver"),
    "dispsys_config_clk": ("mediatek,mt6899-mmsys0", 1,
                           "CLK_MMSYS0_", "defer"),
    "dispsys1_config_clk": ("mediatek,mt6899-mmsys1", 1,
                            "CLK_MMSYS1_", "defer"),
    "ovlsys_config_clk": ("mediatek,mt6899-ovlsys_config", 1,
                          "CLK_OVLSYS_", "defer"),
    "imp_iic_wrap_c_clk": ("mediatek,mt6899-imp_iic_wrap_c",
                           1, "CLK_IMP_IIC_WRAP_C_",
                           "sem-driver"),
    "imp_iic_wrap_s_clk": ("mediatek,mt6899-imp_iic_wrap_s",
                           1, "CLK_IMP_IIC_WRAP_S_",
                           "sem-driver"),
    "imp_iic_wrap_w_clk": ("mediatek,mt6899-imp_iic_wrap_w",
                           1, "CLK_IMP_IIC_WRAP_W_",
                           "sem-driver"),
    "imp_iic_wrap_n_clk": ("mediatek,mt6899-imp_iic_wrap_n",
                           1, "CLK_IMP_IIC_WRAP_N_",
                           "sem-driver"),
    "ufscfg_ao_clk": ("mediatek,mt6899-ufscfg_ao", 1, None,
                      "sem-driver"),
    "ufscfg_pdn_clk": ("mediatek,mt6899-ufscfg_pdn", 1, None,
                       "sem-driver"),
    "afe_clk": ("mediatek,mt6899-audiosys", 1, None,
                "sem-driver"),
    "mipi_tx_config0": ("mediatek,mt6899-mipi-tx", 0, None,
                        "sem-driver"),
    "mipi_tx_config1": ("mediatek,mt6899-mipi-tx", 0, None,
                        "sem-driver"),
}
EXACT_IDS = {
    "CLK_PERAOP_DMA_B_I2C": 38,
    "CLK_IMP_IIC_WRAP_C_MAIN": 1,
    "CLK_IMP_IIC_WRAP_S_MAIN": 1,
    "CLK_IMP_IIC_WRAP_W_MAIN": 1,
    "CLK_IMP_IIC_WRAP_N_MAIN": 3,
}
HEADERS = ("mt6899-clk.h", "mt6899-mmsys-clk.h",
           "mt6899-pericfg-clk.h", "mt6899-imp-iic-wrap-clk.h")
BINDINGS = (
    "Documentation/devicetree/bindings/clock/"
    "mediatek,mt6899-clock.yaml",
    "Documentation/devicetree/bindings/clock/"
    "mediatek,mt6899-mmsys-clock.yaml",
    "Documentation/devicetree/bindings/clock/"
    "mediatek,mt6899-imp-iic-wrap.yaml",
    "Documentation/devicetree/bindings/clock/"
    "mediatek,mt6899-ufscfg.yaml",
    "Documentation/devicetree/bindings/sound/"
    "mediatek,mt6899-audio.yaml",
    "Documentation/devicetree/bindings/phy/"
    "mediatek,mt6899-mipi-tx.yaml",
)
DRIVERS = ("drivers/clk/mediatek/clk-mt6899.c",
           "drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
           "drivers/clk/mediatek/clk-mt6899-mmsys.c")


def strip_comments(text):
    # String/char-aware: "/*" dentro de string nao abre
    # comentario (senao clocks entre decoys some do censo).
    out, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch in "\"'":
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                j += 1
                if text[j - 1] == ch:
                    break
            out.append(text[i:j])
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " "
                               for c in text[i:j]))
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" ")
            i = j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def blocks(text):
    """(label|None, nome, corpo direto sem filhos) recursivo."""
    out, pos = [], 0
    pat = re.compile(r"(?:\b([a-z][a-z0-9_]*)\s*:\s*)?"
                     r"(&\{[^}]+\}|&?[a-zA-Z0-9_,.@/-]+)"
                     r"\s*\{")
    while True:
        m = pat.search(text, pos)
        if not m:
            return out
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth:
            return out
        body = text[m.end():i - 1]
        direct, depth = "", 0
        for ch in body:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            elif depth == 0:
                direct += ch
        out.append((m.group(1), m.group(2), direct))
        out.extend(blocks(body))
        pos = i


def parse_defines(text):
    return {k: int(v, 0) for k, v in re.findall(
        r"^#define\s+(CLK_[A-Z0-9_]+)\s+(0[xX][0-9a-fA-F]+|\d+)"
        r"\s*$", text, flags=re.M)}


def check(dts_texts, header_texts, binding_texts, driver_texts,
          defconfig, makefile):
    errors, notes = [], []
    defines = {}
    for text in header_texts.values():
        defines.update(parse_defines(text))
    for name, val in EXACT_IDS.items():
        if defines.get(name) != val:
            errors.append(f"{name}={defines.get(name)} != {val} "
                          "(id orfao/renumerado)")
    bindings = "\n".join(binding_texts.values())
    drivers = strip_comments("\n".join(driver_texts.values()))

    seen = {}
    consumers = []
    # Overrides sem &label (referencia por caminho ou
    # reabertura do no pelo nome@endereco): julgados depois
    # do censo, quando o nome de cada provider e conhecido.
    overrides = []
    for fname, raw in sorted(dts_texts.items()):
        shape = fname.endswith("-shape.dts")
        for label, name, direct in blocks(strip_comments(raw)):
            if name.startswith("&") and not shape and \
                    name[1:] in PROVIDERS:
                compat, pcells, _, estado = PROVIDERS[name[1:]]
                rstatus = re.search(
                    r'status\s*=\s*"([^"]+)"', direct)
                if estado != "fixed" and rstatus and \
                        rstatus.group(1) != "disabled":
                    errors.append(
                        f"{fname}: referencia {name} status="
                        f"{rstatus.group(1)!r} habilita provider "
                        "disabled (override de board/overlay)")
                if estado != "fixed" and re.search(
                        r"/delete-property/\s*status\s*;",
                        direct):
                    errors.append(
                        f"{fname}: referencia {name} apaga o "
                        "status disabled (habilita por padrao)")
                rcompat = re.search(
                    r'compatible\s*=\s*"([^"]+)"', direct)
                if rcompat and rcompat.group(1) != compat:
                    errors.append(
                        f"{fname}: referencia {name} compatible "
                        f"{rcompat.group(1)!r} != {compat!r}")
                rcells = re.search(
                    r"#clock-cells\s*=\s*<\s*"
                    r"(0[xX][0-9a-fA-F]+|\d+)\s*>",
                    direct)
                if "#clock-cells" in direct and not rcells:
                    errors.append(
                        f"{fname}: referencia {name} "
                        "#clock-cells em formato nao auditavel")
                if rcells and int(rcells.group(1), 0) != pcells:
                    errors.append(
                        f"{fname}: referencia {name} "
                        f"#clock-cells=<{rcells.group(1)}> "
                        f"!= <{pcells}>")
            if not shape and name.startswith("&{"):
                overrides.append(
                    (fname,
                     name[2:-1].rstrip("/").split("/")[-1],
                     name, direct))
            elif not shape and not name.startswith("&") \
                    and "#clock-cells" not in direct:
                # Reabertura de no existente (merge por
                # nome@endereco): a definicao do provider
                # tem #clock-cells e fica fora daqui.
                overrides.append((fname, name, name, direct))
            cells = re.search(
                r"#clock-cells\s*=\s*<\s*"
                r"(0[xX][0-9a-fA-F]+|\d+)\s*>", direct)
            if "#clock-cells" in direct and not shape and \
                    not name.startswith("&"):
                if not cells:
                    errors.append(
                        f"{fname}: {name} #clock-cells em "
                        "formato nao auditavel")
                elif not label:
                    errors.append(
                        f"{fname}: provider {name} sem label "
                        "fora do inventario fechado")
                else:
                    compat = re.search(
                        r'compatible\s*=\s*"([^"]+)"', direct)
                    status = re.search(
                        r'status\s*=\s*"([^"]+)"', direct)
                    seen.setdefault(label, []).append(
                        (fname,
                         compat.group(1) if compat else None,
                         int(cells.group(1), 0),
                         status.group(1) if status else None,
                         name))
            for prop in ("clocks", "assigned-clocks",
                         "assigned-clock-parents"):
                for m in re.finditer(
                        rf"(?<![-\w]){prop}\s*=\s*([^;]+);",
                        direct):
                    status = re.search(
                        r'status\s*=\s*"([^"]+)"', direct)
                    for grp in re.findall(r"<([^>]*)>",
                                          m.group(1)):
                        toks = grp.split()
                        if toks and not toks[0].startswith("&"):
                            errors.append(
                                f"{fname}: {name} {prop} com "
                                f"phandle cru <{' '.join(toks)}> "
                                "sem &label auditavel")
                        if toks and toks[0].startswith("&"):
                            consumers.append(
                                (fname, name,
                                 status.group(1) if status
                                 else None,
                                 toks[0][1:], toks[1:]))

    for label in sorted(set(seen) - set(PROVIDERS)):
        errors.append(f"provider &{label} fora do inventario "
                      "fechado (binding/driver/header?)")
    for label, (compat, cells, prefix, estado) in \
            PROVIDERS.items():
        nodes = seen.get(label, [])
        if len(nodes) != 1:
            errors.append(f"&{label}: {len(nodes)} nos no DTS "
                          "(esperado 1)")
            continue
        fname, dcompat, dcells, status, _nname = nodes[0]
        if dcompat != compat:
            errors.append(f"{fname}: &{label} compatible "
                          f"{dcompat!r} != {compat!r}")
        if dcells != cells:
            errors.append(f"{fname}: &{label} #clock-cells="
                          f"<{dcells}> != <{cells}>")
        if estado != "fixed" and status != "disabled":
            errors.append(f"{fname}: &{label} status="
                          f"{status!r} != disabled")
        if compat != "fixed-clock" and compat not in bindings:
            errors.append(f"&{label}: {compat} fora dos "
                          "bindings de clock")
        if estado in ("driver", "defer") and \
                f'"{compat}"' not in drivers:
            errors.append(f"&{label}: {compat} sem of_match "
                          "no driver")
        if estado == "sem-driver" and \
                f'"{compat}"' in drivers:
            errors.append(f"&{label}: esqueleto {compat} "
                          "ganhou of_match sem sair do censo")
        if prefix and not any(k.startswith(prefix)
                              and not k.endswith("_NR_CLK")
                              for k in defines):
            errors.append(f"&{label}: sem ids {prefix}* "
                          "em header dt-bindings")

    by_node_name = {nodes[0][4]: label
                    for label, nodes in seen.items()
                    if len(nodes) == 1}
    for fname, node_name, origem, direct in overrides:
        label = by_node_name.get(node_name)
        if label is None:
            continue
        compat, pcells, _, estado = PROVIDERS[label]
        if estado == "fixed":
            continue
        ostatus = re.search(r'status\s*=\s*"([^"]+)"', direct)
        if ostatus and ostatus.group(1) != "disabled":
            errors.append(
                f"{fname}: override {origem} status="
                f"{ostatus.group(1)!r} habilita provider "
                f"disabled &{label} sem &label auditavel")
        if re.search(r"/delete-property/\s*status\s*;",
                     direct):
            errors.append(
                f"{fname}: override {origem} apaga o status "
                f"disabled de &{label} (habilita por padrao)")
        ocompat = re.search(r'compatible\s*=\s*"([^"]+)"',
                            direct)
        if ocompat and ocompat.group(1) != compat:
            errors.append(
                f"{fname}: override {origem} compatible "
                f"{ocompat.group(1)!r} != {compat!r}")
        ocells = re.search(
            r"#clock-cells\s*=\s*<\s*"
            r"(0[xX][0-9a-fA-F]+|\d+)\s*>", direct)
        if "#clock-cells" in direct and not ocells:
            errors.append(
                f"{fname}: override {origem} #clock-cells "
                "em formato nao auditavel")
        if ocells and int(ocells.group(1), 0) != pcells:
            errors.append(
                f"{fname}: override {origem} #clock-cells="
                f"<{ocells.group(1)}> != <{pcells}>")

    if not consumers:
        errors.append("zero consumidores clocks (skip?)")
    for fname, name, status, label, args in consumers:
        if label not in PROVIDERS:
            # phandle nao-provider (ex.: dsiphy0 stub do shape)
            if fname.endswith("-shape.dts") and not args:
                continue
            errors.append(f"{fname}: {name} clocks=&{label} "
                          "provider desconhecido")
            continue
        compat, cells, prefix, estado = PROVIDERS[label]
        if len(args) != cells:
            errors.append(f"{fname}: {name} <&{label} "
                          f"{' '.join(args)}> != #clock-cells"
                          f"=<{cells}>")
            continue
        if status in (None, "ok", "okay") and \
                estado != "fixed":
            errors.append(f"{fname}: {name} status="
                          f"{status!r} habilitado consumindo "
                          f"provider disabled &{label}")
        if cells == 0:
            continue
        if prefix is None:
            errors.append(f"{fname}: {name} consome &{label} "
                          "sem conjunto de ids declarado")
            continue
        tok = args[0]
        if re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", tok):
            idx = int(tok, 0)
        elif tok in defines:
            if not tok.startswith(prefix):
                errors.append(f"{fname}: {name} macro {tok} "
                              f"fora do namespace &{label}")
                continue
            idx = defines[tok]
        else:
            errors.append(f"{fname}: {name} id {tok!r} "
                          "desconhecido")
            continue
        declared = {v for k, v in defines.items()
                    if k.startswith(prefix)
                    and not k.endswith("_NR_CLK")}
        if idx not in declared:
            errors.append(f"{fname}: {name} <&{label} {idx}> "
                          f"orfa, fora de {sorted(declared)}")

    for obj in ("clk-mt6899.o", "clk-mt6899-apmixedsys.o",
                "clk-mt6899-mmsys.o"):
        if obj not in makefile:
            errors.append(f"{obj} fora do Makefile.mt6899")
    if not re.search(r"^CONFIG_COMMON_CLK_MT6899=y$",
                     defconfig, flags=re.M):
        errors.append("CONFIG_COMMON_CLK_MT6899 != y no "
                      "rodin_defconfig")
    notes.append(f"{len(PROVIDERS)} providers, "
                 f"{len(consumers)} especificadores")
    return errors, notes


def main(argv):
    root = Path(argv[1]).resolve() if len(argv) > 1 else \
        Path(__file__).resolve().parent.parent
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dts = {p.name: p.read_text()
           for p in sorted(dts_dir.glob("mt6899*.dts*"))}
    hdrs = {n: (root / "include/dt-bindings/clock" / n)
            .read_text() for n in HEADERS}
    binds = {b: (root / b).read_text() for b in BINDINGS}
    drvs = {d: (root / d).read_text() for d in DRIVERS}
    errors, notes = check(
        dts, hdrs, binds, drvs,
        (root / "arch/arm64/configs/rodin_defconfig")
        .read_text(),
        (root / "drivers/clk/mediatek/Makefile.mt6899")
        .read_text())
    for note in notes:
        print(f"NOTA: {note}")
    for err in errors:
        print(f"FAIL: {err}")
    if errors:
        return 1
    print("PASS: providers de clock coerentes nos 4 lados, "
          "sem id orfao")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
