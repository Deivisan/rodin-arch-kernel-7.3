#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Coerencia power-domains/reset/PHY MT6899 (rodin 7.3, gates G1/G2).

Quatro lados por provider: binding, no DTS (compatible + #-cells +
status), driver (of_match ou ausencia declarada) e simbolo no
defconfig. E o lado do consumidor: toda referencia
power-domains/phys/resets resolve para provider existente, com
aridade == #-cells do provider, ID de power-domain presente como
filho reg do controlador (macro no header nao basta: buraco HWV
sem filho reprova) e nenhum consumidor okay apontando para
provider disabled ou sem status explicito (status ausente = okay
no DT, entao provider sem status e' fail-open e reprova).

Reset: nao ha provider #reset-cells nem consumidor resets= no
HEAD; qualquer um dos dois reprova ate o inventario abaixo ser
atualizado com binding/driver/defconfig provados (complementa
check-rodin-resets-idx.py, que guarda o indice).

NAO-FLASHABLE, HW=0: leitura de fonte, nao autoriza flip okay.
Uso: $0 [--root <repo-root>]  Exit 0 PASS, 1 FAIL.
"""
import argparse
import re
import sys
from pathlib import Path

# label -> (compatible, celulas, binding, driver-ou-None, simbolo, estado)
# estado: "y"/"m"/"n" exato no rodin_defconfig (fonte unica).
PROVIDERS = {
    "scpsys": ("mediatek,mt6899-power-controller", "power", 1,
               "Documentation/devicetree/bindings/power/"
               "mediatek,mt6899-power-controller.yaml",
               "drivers/pmdomain/mediatek/mt6899-pm-domains.h",
               "MTK_SCPSYS_PM_DOMAINS", "n"),
    "hfrpsys": ("mediatek,mt6899-hfrp-power-controller", "power", 1,
                "Documentation/devicetree/bindings/power/"
                "mediatek,mt6899-power-controller.yaml",
                "drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                "MTK_SCPSYS_PM_DOMAINS", "n"),
    "u2port0": (None, "phy", 1,
                "Documentation/devicetree/bindings/phy/"
                "mediatek,mt6899-xsphy.yaml",
                "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c",
                "PHY_MTK_XSPHY_MT6899", "n"),
    "u3port0": (None, "phy", 1,
                "Documentation/devicetree/bindings/phy/"
                "mediatek,mt6899-xsphy.yaml",
                "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c",
                "PHY_MTK_XSPHY_MT6899", "n"),
    "mipi_tx_config0": ("mediatek,mt6899-mipi-tx", "phy", 0,
                        "Documentation/devicetree/bindings/phy/"
                        "mediatek,mt6899-mipi-tx.yaml",
                        "drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c",
                        "PHY_MTK_MIPI_DPHY_MT6899", "n"),
    "mipi_tx_config1": ("mediatek,mt6899-mipi-tx", "phy", 0,
                        "Documentation/devicetree/bindings/phy/"
                        "mediatek,mt6899-mipi-tx.yaml",
                        "drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c",
                        "PHY_MTK_MIPI_DPHY_MT6899", "n"),
    "ufsphy": ("mediatek,mt6899-ufsphy", "phy", 0,
               "Documentation/devicetree/bindings/phy/"
               "mediatek,mt6899-ufsphy.yaml", None,
               "PHY_MTK_UFS", "n"),
    "pciephy0": ("mediatek,mt6991-pcie-phy", "phy", 0,
                 "Documentation/devicetree/bindings/phy/"
                 "mediatek,mt6991-pcie-phy.yaml", None,
                 "PHY_MTK_PCIE", "m"),
    "pciephy1": ("mediatek,mt6991-pcie-phy", "phy", 0,
                 "Documentation/devicetree/bindings/phy/"
                 "mediatek,mt6991-pcie-phy.yaml", None,
                 "PHY_MTK_PCIE", "m"),
}
# PHY_MTK_PCIE=m e compile-only: nenhum driver casa
# mediatek,mt6991-pcie-phy e os nos seguem disabled; o pin exato
# acima faz qualquer mudanca passar por revisao deste inventario.
# Idem PHY_MTK_XSPHY=y (fallback mediatek,xsphy) com o skeleton
# MT6899 desligado: pinado em check_inventory.
CELLS = {"power": "#power-domain-cells", "phy": "#phy-cells",
         "reset": "#reset-cells"}
CONSUMER = {"power-domains": "power", "phys": "phy", "resets": "reset"}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse_nodes(text):
    """[(label|None, nome, {prop: valor}, [filhos])] via pilha de chaves."""
    roots, stack, buf = [], [], ""
    for tok in re.split(r"([{};])", strip_comments(text)):
        if tok == "{":
            head = buf.strip().split("\n")[-1].strip()
            m = re.match(r"([A-Za-z_]\w*)\s*:\s*(.*)$", head)
            node = [m.group(1) if m else None,
                    m.group(2) if m else head, {}, []]
            (stack[-1][3] if stack else roots).append(node)
            stack.append(node)
            buf = ""
        elif tok == "}":
            if stack:
                stack.pop()
            buf = ""
        elif tok == ";":
            s = buf.strip()
            if stack and "=" in s:
                k, v = s.split("=", 1)
                stack[-1][2][k.strip()] = v.strip()
            buf = ""
        else:
            buf += tok
    return roots


def walk(nodes):
    for n in nodes:
        yield n
        yield from walk(n[3])


def status_of(node):
    v = node[2].get("status", "").strip().strip('"')
    return v or None


def int_cell(v):
    m = re.fullmatch(r"<\s*(0x[0-9a-fA-F]+|\d+)\s*>", v or "")
    return int(m.group(1), 0) if m else None


def check_dts(texts):
    """textos: {path: texto}. Retorna (erros, stats)."""
    errs, by_label, parsed = [], {}, {}
    for path, text in sorted(texts.items()):
        parsed[path] = list(walk(parse_nodes(text)))
        for node in parsed[path]:
            if node[0]:
                by_label.setdefault(node[0], []).append((path, node))
    stats = {"providers": 0, "consumers": 0, "refs": 0}
    # Lado provider: celulas, status explicito, inventario.
    for path, nodes in parsed.items():
        for node in nodes:
            for kind, prop in CELLS.items():
                if prop not in node[2]:
                    continue
                stats["providers"] += 1
                cells = int_cell(node[2][prop])
                if cells is None:
                    errs.append(f"{path} {node[1]}: {prop} nao numerico")
                if status_of(node) != "disabled":
                    errs.append(
                        f"{path} {node[1]}: provider {kind} sem "
                        f"status=\"disabled\" explicito "
                        f"(ausente/okay e fail-open)")
                if kind == "reset":
                    errs.append(
                        f"{path} {node[1]}: provider reset sem "
                        "inventario binding/driver/defconfig provado")
                inv = PROVIDERS.get(node[0] or "")
                if inv and inv[1] == kind:
                    if cells != inv[2]:
                        errs.append(f"{path} {node[1]}: {prop}={cells} "
                                    f"!= inventario {inv[2]}")
                    if inv[0] and inv[0] not in node[2].get(
                            "compatible", ""):
                        # shape-stub hfrpsys nao tem compatible: so o
                        # no real (com reg) e cobrado.
                        if "reg" in node[2]:
                            errs.append(f"{path} {node[1]}: compatible "
                                        f"sem {inv[0]}")
    # IDs de power-domain: filhos reg recursivos do controlador real.
    domain_ids = {}
    for label in ("scpsys", "hfrpsys"):
        ids = set()
        for _path, node in by_label.get(label, []):
            if "reg" not in node[2]:
                continue  # stub de shape, sem filhos
            for child in walk(node[3]):
                if child[1].startswith("power-domain@"):
                    reg = int_cell(child[2].get("reg", ""))
                    if reg is not None:
                        ids.add(reg)
        domain_ids[label] = ids
    # Lado consumidor.
    for path, nodes in parsed.items():
        for node in nodes:
            for prop, kind in CONSUMER.items():
                if prop not in node[2]:
                    continue
                stats["consumers"] += 1
                if kind == "reset":
                    errs.append(f"{path} {node[1]}: resets= sem "
                                "provider reset inventariado")
                for group in re.findall(r"<([^<>]*)>", node[2][prop]):
                    toks = group.split()
                    stats["refs"] += 1
                    if not toks or not re.fullmatch(r"&[A-Za-z_]\w*",
                                                    toks[0]):
                        errs.append(f"{path} {node[1]}: {prop} sem "
                                    "phandle")
                        continue
                    label = toks[0][1:]
                    cands = [n for p, n in by_label.get(label, [])
                             if p == path] or \
                            [n for _p, n in by_label.get(label, [])]
                    if not cands:
                        errs.append(f"{path} {node[1]}: {prop} -> "
                                    f"&{label} inexistente")
                        continue
                    prov = cands[0]
                    cells = int_cell(prov[2].get(CELLS[kind], ""))
                    if cells is None:
                        errs.append(f"{path} {node[1]}: &{label} sem "
                                    f"{CELLS[kind]}")
                        continue
                    if len(toks) - 1 != cells:
                        errs.append(f"{path} {node[1]}: {prop} aridade "
                                    f"{len(toks) - 1} != {CELLS[kind]}"
                                    f"={cells} de &{label}")
                    if status_of(node) == "okay" and \
                            status_of(prov) != "okay":
                        errs.append(f"{path} {node[1]}: consumidor "
                                    f"okay de provider &{label} "
                                    "disabled/sem status")
                    if kind == "power" and cells == 1 and \
                            len(toks) == 2:
                        try:
                            dom = int(toks[1], 0)
                        except ValueError:
                            errs.append(f"{path} {node[1]}: ID "
                                        f"{toks[1]} nao numerico "
                                        "(macro sem resolucao aqui)")
                            continue
                        if dom not in domain_ids.get(label, set()):
                            errs.append(
                                f"{path} {node[1]}: power-domain "
                                f"{dom} sem filho reg em &{label} "
                                "(buraco HWV/inexistente)")
    return errs, stats


def check_inventory(root):
    errs = []
    defconfig = (root / "arch/arm64/configs/rodin_defconfig").read_text()
    for label, (compat, _k, _c, binding, driver, sym, state) in \
            sorted(PROVIDERS.items()):
        bpath = root / binding
        if not bpath.is_file() or (compat and compat not in
                                   bpath.read_text()):
            errs.append(f"{label}: compatible {compat} fora do "
                        f"binding {binding}")
        if driver and compat:
            # pmdomain: of_match e do mtk-pm-domains.c upstream (fora
            # do overlay); o lado local e a tabela de dominios no .h.
            token = {"scpsys": "mt6899_scpsys_data",
                     "hfrpsys": "mt6899_hfrpsys_data"}.get(label, compat)
            if token not in (root / driver).read_text():
                errs.append(f"{label}: {token} fora do driver {driver}")
        if state == "n":
            want = f"# CONFIG_{sym} is not set"
        else:
            want = f"CONFIG_{sym}={state}"
        if want not in defconfig.splitlines():
            errs.append(f"{label}: defconfig sem pin exato {want!r}")
    if "CONFIG_PHY_MTK_XSPHY=y" not in defconfig.splitlines():
        errs.append("xsphy: fallback CONFIG_PHY_MTK_XSPHY=y nao pinado")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parent.parent))
    a = ap.parse_args()
    root = Path(a.root)
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    texts = {str(p.relative_to(root)): p.read_text()
             for p in sorted(dts_dir.glob("mt6899*.dts*"))}
    if not texts:
        print("FAIL: nenhum DTS mt6899* encontrado")
        return 1
    errs, stats = check_dts(texts)
    errs += check_inventory(root)
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print(f"PASS power/reset/PHY: {stats['providers']} providers, "
          f"{stats['consumers']} consumidores, {stats['refs']} refs, "
          "0 reset provider/consumidor, nenhum okay->disabled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
