#!/usr/bin/env python3
# Fail-closed: modem CCCI MT6899 (rodin, Linux 7.3) segue disabled.
#
# NAO-FLASHABLE, HW=0. Nao ha driver CCCI na 7.3 (mtk_t7xx e PCIe,
# nao o modem integrado); os 3 nos descritos do inventario 6.6
# (mddriver/ccifdriver/dpmaif) tem de ficar status="disabled" no
# dtsi E re-pinados disabled em mt6899-rodin.dts, sem clocks/
# power-domains/supplies pendurados (provider nao portado), sem
# nos ccci-scp/slbc descritos (size/compatible desconhecidos) e
# sem simbolo CCCI habilitado no defconfig. Lane1918: o stack
# estrangeiro WWAN/RMNET (modem PCIe/Qualcomm, sem provider no
# rodin) estava =m no defconfig+seed, sem fragmento espelho e
# fora deste checker (orfao: CI so roda tests/test_73_real_*.py).
# Agora os 3 espelhos (defconfig, seed-off, fragmento
# modem-failclosed) pinam o mesmo conjunto OFF exato e qualquer
# simbolo da familia modem habilitado em qualquer espelho, pin
# apagado ou divergencia entre espelhos quebra aqui antes de
# virar credito de placar ou boot.
# Usage: check-rodin-modem-ccci-disabled.py [tree-root]
# Exit 0 = PASS, 1 = FAIL com motivos.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"
FRAGMENT = "arch/arm64/configs/rodin-73-modem-failclosed.config"
MIRRORS = (DEFCONFIG, SEED, FRAGMENT)
# Conjunto OFF exato pinado nos 3 espelhos (medido na base
# 7f75f7fa: WWAN=m e RMNET=m em defconfig+seed, WWAN_DEBUGFS
# off, nenhum fragmento citava a familia).
OFF_PINS = ("RMNET", "WWAN", "WWAN_DEBUGFS")
# Familia modem estrangeira: habilitada em qualquer espelho =
# FAIL, mesmo simbolo novo fora do canon (T7XX/MHI/CCCI...).
MODEM_FAMILY = re.compile(
    r"^(?:# )?CONFIG_([A-Z0-9_]*(?:CCCI|WWAN|RMNET|T7XX|MHI)[A-Z0-9_]*)"
    r"(?:=([ym])| is not set)$", re.M)
# label -> (node, compatible, reg exato sem espacos)
NODES = {
    "mddriver": ("mddriver@d180000", "mediatek,mddriver",
                 "<00x0d18000000x2000>"),
    "ccifdriver": ("ccifdriver@10209000", "mediatek,ccci_ccif",
                   "<00x1020900000x1000>,<00x1020a00000x1000>"),
    "dpmaif": ("dpmaif@10014000", "mediatek,dpmaif",
               "<00x1001400000>"),  # size 0: nao inventado
}
BANNED_PROPS = ("clocks", "power-domains", "-supply", "resets",
                "iommus", "firmware-name")
BANNED_NODES = ("ccci-scp@", "slbc@", "mediatek,slbc")


def _node_body(dtsi, label, node):
    m = re.search(rf"{label}:\s*{re.escape(node)}\s*\{{(.*?)\n\}};",
                  dtsi, re.S)
    return m.group(1) if m else None


def check_texts(txt):
    """txt: {rel: conteudo} -> lista de erros (vazia = PASS)."""
    errs = [f"missing file {rel}"
            for rel in (DTSI, RODIN) + MIRRORS if rel not in txt]
    if errs:
        return errs
    dtsi, rodin, cfg = txt[DTSI], txt[RODIN], txt[DEFCONFIG]
    # comentarios nao sao descricao: remove /* */ antes de procurar
    dtsi_code = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    for label, (node, compat, reg) in NODES.items():
        body = _node_body(dtsi_code, label, node)
        if body is None:
            errs.append(f"no {label} ({node}) ausente")
            continue
        if f'compatible = "{compat}";' not in body:
            errs.append(f"{label}: compatible != {compat}")
        got = re.search(r"reg\s*=\s*(.*?);", body, re.S)
        if not got or re.sub(r"\s+", "", got.group(1)) != reg:
            errs.append(f"{label}: reg divergente do inventario")
        if 'status = "disabled";' not in body:
            errs.append(f"{label}: nao disabled no dtsi")
        if 'status = "okay"' in body:
            errs.append(f"{label}: status okay no dtsi")
        for prop in BANNED_PROPS:
            if re.search(rf"\b{re.escape(prop)}\s*=", body):
                errs.append(f"{label}: prop pendurada {prop}=")
        m = re.search(rf"&{label}\s*\{{([^}}]*)\}}", rodin)
        if not m or 'status = "disabled";' not in m.group(1):
            errs.append(f"&{label} override disabled ausente rodin.dts")
        elif 'status = "okay"' in m.group(1):
            errs.append(f"&{label} override okay em rodin.dts")
    for needle in BANNED_NODES:
        if needle in dtsi_code:
            errs.append(f"{needle} descrito sem size/compatible medidos")
    if "mediatek,sram-size = <512>;" not in dtsi_code:
        errs.append("ccifdriver: mediatek,sram-size != <512>")
    for sym in re.findall(r"^CONFIG_([A-Z0-9_]*CCCI[A-Z0-9_]*)=[ym]",
                          cfg, re.M):
        errs.append(f"CONFIG_{sym} habilitado sem driver CCCI")
    # 3 espelhos: mesmo conjunto da familia, tudo OFF explicito.
    seen = {}
    for rel in MIRRORS:
        found = {}
        for sym, val in MODEM_FAMILY.findall(txt[rel]):
            if sym in found:
                errs.append(f"{rel}: CONFIG_{sym} duplicado")
            found[sym] = val or "n"
            if val:
                errs.append(f"{rel}: CONFIG_{sym}={val} modem "
                            "estrangeiro sem provider")
        seen[rel] = found
        for pin in OFF_PINS:
            if found.get(pin) != "n":
                errs.append(f"{rel}: pin OFF CONFIG_{pin} ausente "
                            "ou habilitado")
        extra = sorted(set(found) - set(OFF_PINS))
        if extra:
            errs.append(f"{rel}: simbolo modem fora do canon "
                        + ",".join(extra))
    if len({tuple(sorted(v.items())) for v in seen.values()}) != 1:
        errs.append("espelhos modem divergentes: "
                    + "; ".join(f"{r}={sorted(v.items())}"
                                for r, v in seen.items()))
    return errs


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    txt = {rel: (root / rel).read_text()
           for rel in (DTSI, RODIN) + MIRRORS
           if (root / rel).is_file()}
    errs = check_texts(txt)
    if errs:
        print("FAIL modem-ccci: " + "; ".join(errs))
        return 1
    print("PASS modem-ccci mddriver/ccifdriver/dpmaif disabled "
          "dtsi+rodin sem provider pendurado sem ccci-scp/slbc "
          "WWAN/RMNET OFF exato nos 3 espelhos HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
