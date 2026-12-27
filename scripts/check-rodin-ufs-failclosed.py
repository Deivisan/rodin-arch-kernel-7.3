#!/usr/bin/env python3
"""UFS MT6899 fail-closed (NAO-FLASHABLE, HW=0): fonte real, sem HW.

Exige ufscfg_ao/pdn + ufsphy + ufshci exatamente 1x e disabled no
mt6899-storage.dtsi, nenhum override okay em rodin.dts/mt6899.dtsi e
CONFIG_SCSI_UFS_MEDIATEK/BSG/PHY_MTK_UFS off no defconfig. Arquivo
ausente, status ausente/duplicado ou flip = FAIL. Nada aqui acessa
dispositivo, UFS ou GPT.
"""
import argparse
import pathlib
import re
import sys

NODES = {
    "ufscfg_ao_clk": "mediatek,mt6899-ufscfg_ao",
    "ufscfg_pdn_clk": "mediatek,mt6899-ufscfg_pdn",
    "ufsphy": "mediatek,mt6899-ufsphy",
    "ufshci": "mediatek,mt6899-ufshci",
}
OFF = ("CONFIG_SCSI_UFS_MEDIATEK", "CONFIG_SCSI_UFS_BSG",
       "CONFIG_PHY_MTK_UFS")


def block(text, label):
    m = re.search(rf"\b{label}\s*:\s*[\w@-]+\s*\{{", text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    root = pathlib.Path(ap.parse_args().root)
    dts = root / "arch/arm64/boot/dts/mediatek"
    files = {
        "storage": dts / "mt6899-storage.dtsi",
        "rodin": dts / "mt6899-rodin.dts",
        "soc": dts / "mt6899.dtsi",
        "defconfig": root / "arch/arm64/configs/rodin_defconfig",
    }
    errs = []
    text = {}
    for name, path in files.items():
        if not path.is_file():
            errs.append(f"ausente: {path}")
        else:
            text[name] = path.read_text(errors="strict")
    if errs:
        print("\n".join("FAIL " + e for e in errs), file=sys.stderr)
        return 1
    # Sem comentarios: status citado em comentario nao conta nem esconde.
    storage = re.sub(r"/\*.*?\*/", "", text["storage"], flags=re.S)
    if re.search(r'status\s*=\s*"(okay|ok)"', storage):
        errs.append("storage: status okay/ok presente")
    for label, compat in NODES.items():
        if len(re.findall(rf"\b{label}\s*:", storage)) != 1:
            errs.append(f"{label}: label != 1x")
            continue
        body = block(storage, label)
        if body is None:
            errs.append(f"{label}: bloco nao fecha")
            continue
        if f'compatible = "{compat}"' not in body:
            errs.append(f"{label}: compatible != {compat}")
        if len(re.findall(r'status\s*=\s*"disabled"\s*;', body)) != 1:
            errs.append(f"{label}: status disabled != 1x")
        if len(re.findall(r"status\s*=", body)) != 1:
            errs.append(f"{label}: status duplicado")
    for name in ("rodin", "soc"):
        body = re.sub(r"/\*.*?\*/", "", text[name], flags=re.S)
        for label in NODES:
            for m in re.finditer(rf"&{label}\s*\{{([^}}]*)\}}", body):
                if re.search(r'status\s*=\s*"(okay|ok)"', m.group(1)):
                    errs.append(f"{name}: override &{label} okay")
    for sym in OFF:
        if text["defconfig"].count(f"# {sym} is not set") != 1:
            errs.append(f"defconfig: {sym} nao esta 'is not set' 1x")
        if re.search(rf"^{sym}=[ym]$", text["defconfig"], re.M):
            errs.append(f"defconfig: {sym}=y/m proibido (HW=0)")
    if errs:
        print("\n".join("FAIL " + e for e in errs), file=sys.stderr)
        return 1
    print("OK ufs fail-closed: 4 nos disabled, sem override, "
          "UFS_MEDIATEK/BSG/PHY_MTK_UFS off (NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
