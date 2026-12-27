#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""UFS MT6899 binding+build fail-closed (NAO-FLASHABLE, HW=0).

Prova, so lendo texto: (1) bindings ufs/ufsphy/ufscfg existem,
fechados (unevaluatedProperties: false), status const disabled e
required, exemplo disabled sem okay; (2) mt6899-storage.dtsi tem os
6 nos de storage disabled 1x, compatibles mt6899-* (identidade
de patches/rodin/0014+0015) e
NENHUM fallback mt8183-ufs*, reg/IRQ/phys exatos e nenhuma prop
de provider/vendor nos nos UFS (clocks/resets/supplies/bootmode
em no disabled = preparo de probe, FAIL);
(3) rodin.dts sem override okay e bootargs sem root= (sem mount);
(4) defconfig com SCSI_UFS_MEDIATEK/BSG, PHY_MTK_UFS e BLK_DEV_SD
desligados (sem driver/PHY, sem passthrough, sem /dev/sd*).
Arquivo ausente ou qualquer duvida = FAIL. Nunca toca dispositivo.
"""
import argparse
import pathlib
import re
import sys

BINDINGS = {
    "Documentation/devicetree/bindings/ufs/mediatek,mt6899-ufs.yaml":
        "mediatek,mt6899-ufshci",
    "Documentation/devicetree/bindings/phy/mediatek,mt6899-ufsphy.yaml":
        "mediatek,mt6899-ufsphy",
    "Documentation/devicetree/bindings/clock/mediatek,mt6899-ufscfg.yaml":
        "mediatek,mt6899-ufscfg_ao",
}
NODES = {
    "ufscfg_ao_clk": "mediatek,mt6899-ufscfg_ao",
    "ufscfg_pdn_clk": "mediatek,mt6899-ufscfg_pdn",
    "mmc1": "mediatek,mt6899-mmc",
    "mmc2": "mediatek,mt6899-mmc",
    "ufsphy": "mediatek,mt6899-ufsphy",
    "ufshci": "mediatek,mt6899-ufshci",
}
OFF = ("CONFIG_SCSI_UFS_MEDIATEK", "CONFIG_SCSI_UFS_BSG",
       "CONFIG_PHY_MTK_UFS", "CONFIG_BLK_DEV_SD")
# Valores exatos do vendor via mt6899-storage.dtsi (F-BND/F-UFS):
# reg ou IRQ trocado descreve outro hardware = FAIL, nao "quase".
EXACT = {
    "ufscfg_ao_clk": ("reg = <0 0x112b8000 0 0x1000>;",
                      "#clock-cells = <1>;"),
    "ufscfg_pdn_clk": ("reg = <0 0x112bb000 0 0x1000>;",
                       "#clock-cells = <1>;"),
    "ufsphy": ("reg = <0 0x112a0000 0 0x10000>;",
               "#phy-cells = <0>;", "mediatek,mphy-ver = <1>;"),
    "ufshci": ("reg = <0 0x112b0000 0 0x2a00>;",
               "phys = <&ufsphy>;", 'phy-names = "ufsphy";',
               "<GIC_SPI 707 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 716 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 717 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 718 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 719 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 720 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 721 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 722 IRQ_TYPE_LEVEL_HIGH>",
               "<GIC_SPI 723 IRQ_TYPE_LEVEL_HIGH>"),
}
FORBIDDEN_PROPS = ("clocks", "clock-names", "resets", "reset-names",
                   "power-domains", "bootmode", "freq-table-hz",
                   "clk-scale-up-vcore-min")


def block(text, label):
    m = re.search(rf"\b{label}\s*:\s*[\w@-]+\s*\{{", text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def check_binding(text, compat, errs, name):
    if "$id:" not in text or "$schema:" not in text:
        errs.append(f"{name}: sem $id/$schema")
    if compat not in text:
        errs.append(f"{name}: compatible {compat} ausente")
    if "mt8183-ufs" in re.sub(r"no mediatek,mt8183[^\n]*", "", text):
        errs.append(f"{name}: fallback mt8183-ufs proibido")
    if not re.search(r"(?m)^unevaluatedProperties:\s*false\s*$", text):
        errs.append(f"{name}: nao e fail-closed (unevaluatedProperties)")
    if not re.search(r"(?ms)^\s+status:\s*\n\s+const:\s*disabled\s*$", text):
        errs.append(f"{name}: status nao e const disabled")
    req = re.search(r"(?ms)^required:\s*\n((?:\s+-\s+.+\n)+)", text)
    if not req or not re.search(r"(?m)^\s+-\s+status\s*$", req.group(1)):
        errs.append(f"{name}: required sem status (no sem status = okay)")
    ex = text.split("examples:", 1)
    if len(ex) != 2 or 'status = "disabled"' not in ex[1]:
        errs.append(f"{name}: exemplo sem status disabled")
    elif re.search(r'status\s*=\s*"(okay|ok)"', ex[1]):
        errs.append(f"{name}: exemplo com status okay")
    # Exemplo nao pode inventar prop fora do schema (mini-instancia).
    props = set(re.findall(r'(?m)^  "?([\w#,-]+)"?:\s*$',
                           text.split("required:")[0]))
    # #address/#size-cells sao do wrapper soc do exemplo (reg
    # 2-cell, fase B), nao prop do no descrito.
    props |= {"#address-cells", "#size-cells"}
    if len(ex) == 2:
        for prop in re.findall(r"(?m)^\s+([\w#,-]+)\s*=", ex[1]):
            if prop not in props:
                errs.append(f"{name}: exemplo prop desconhecida {prop}")


def evaluate(bindings, storage_text, rodin_text, defconfig_text):
    """bindings: {relpath: texto}; retorna erros (vazia = OK)."""
    errs = []
    text = {"storage": storage_text, "rodin": rodin_text,
            "defconfig": defconfig_text}
    for rel, compat in BINDINGS.items():
        if rel not in bindings:
            errs.append(f"binding ausente: {rel}")
        else:
            check_binding(bindings[rel], compat, errs, rel)
    storage = re.sub(r"/\*.*?\*/", "", text["storage"], flags=re.S)
    if "mt8183-ufs" in storage:
        errs.append("storage: fallback mt8183-ufs proibido")
    if re.search(r'status\s*=\s*"(okay|ok)"', storage):
        errs.append("storage: status okay/ok presente")
    for label, compat in NODES.items():
        if len(re.findall(rf"\b{label}\s*:", storage)) != 1:
            errs.append(f"{label}: label != 1x")
            continue
        body = block(storage, label)
        if body is None or f'compatible = "{compat}"' not in body:
            errs.append(f"{label}: compatible != {compat}")
            continue
        if len(re.findall(r'status\s*=\s*"disabled"\s*;', body)) != 1 \
                or len(re.findall(r"status\s*=", body)) != 1:
            errs.append(f"{label}: status disabled != 1x")
        for frag in EXACT.get(label, ()):
            if body.count(frag) != 1:
                errs.append(f"{label}: fragmento exato != 1x: {frag}")
        if label == "ufshci":
            # Sequencia exata, nao so extremos+contagem: SPI do
            # meio trocado/duplicado/fora de ordem descreve outro
            # hardware e passava verde.
            spis = [int(n) for n in
                    re.findall(r"GIC_SPI (\d+)", body)]
            if spis != [707, *range(716, 724)]:
                errs.append("ufshci: SPIs != [707, 716-723] "
                            f"ordenados: {spis}")
            if body.count("IRQ_TYPE_LEVEL_HIGH") != 9:
                errs.append("ufshci: IRQ_TYPE_LEVEL_HIGH != 9x")
        if label in EXACT:
            for prop in FORBIDDEN_PROPS:
                if re.search(rf"(?m)^\s*{re.escape(prop)}\s*=", body):
                    errs.append(f"{label}: prop de provider/vendor "
                                f"proibida em disabled: {prop}")
            if re.search(r"(?m)^\s*[\w-]+-supply\s*=", body) or \
                    "mediatek,ufs-" in body:
                errs.append(f"{label}: supply/mediatek,ufs-* "
                            "proibido em disabled")
    rodin = re.sub(r"/\*.*?\*/", "", text["rodin"], flags=re.S)
    for label in NODES:
        for m in re.finditer(rf"&{label}\s*\{{([^}}]*)\}}", rodin):
            if re.search(r'status\s*=\s*"(okay|ok)"', m.group(1)):
                errs.append(f"rodin: override &{label} okay")
    if re.search(r'bootargs\s*=\s*"[^"]*\broot=', rodin):
        errs.append("rodin: bootargs com root= (mount proibido HW=0)")
    for sym in OFF:
        if text["defconfig"].count(f"# {sym} is not set") != 1:
            errs.append(f"defconfig: {sym} nao esta 'is not set' 1x")
        if re.search(rf"^{sym}=[ym]$", text["defconfig"], re.M):
            errs.append(f"defconfig: {sym}=y/m proibido (HW=0)")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parent.parent))
    root = pathlib.Path(ap.parse_args().root)
    dts = root / "arch/arm64/boot/dts/mediatek"
    paths = [root / rel for rel in BINDINGS] + [
        dts / "mt6899-storage.dtsi", dts / "mt6899-rodin.dts",
        root / "arch/arm64/configs/rodin_defconfig"]
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        print("\n".join("FAIL ausente: " + p for p in missing),
              file=sys.stderr)
        return 1
    errs = evaluate({rel: (root / rel).read_text() for rel in BINDINGS},
                    (dts / "mt6899-storage.dtsi").read_text(),
                    (dts / "mt6899-rodin.dts").read_text(),
                    (root / "arch/arm64/configs/rodin_defconfig")
                    .read_text())
    if errs:
        print("\n".join("FAIL " + e for e in errs), file=sys.stderr)
        return 1
    print("OK ufs binding fail-closed: 3 bindings disabled-only, "
          "6 nos disabled sem fallback mt8183, sem root=, "
          "UFS_MEDIATEK/BSG/PHY_MTK_UFS/BLK_DEV_SD off (HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
