#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Itemiza objetos built-in por subsistema (21 do ledger) -- lane42.

NAO-FLASHABLE, HW=0/190. Nao move placar nem afirma celula nova:
so classifica, a partir de System.map + built-in.a (ar) +
modules.builtin/*.ko de um .kernel-out, cada subsistema em
objeto-na-Image / so-modulo(=m, teto parcial) / sem-objeto, e
reprova (fail-closed) quando a classe real diverge da declarada
na tabela abaixo (derivada do rodin_defconfig canonico de
scripts/check-rodin-doc-cells.py: =y->image, =m->modulo,
not set->sem-objeto; paths reais da arvore no comentario).
Objeto =m NUNCA satisfaz "na Image". System.map ausente/vazio
= FAIL. Simbolo/objeto casando 2 subsistemas = FAIL (double-count).
Saida deterministica ordenada, sem timestamp.
"""
import argparse, pathlib, re, sys

# nome -> (declarado, regex simbolo System.map, regex objeto .o/.ko)
TABLE = {
 "audio": ("sem-objeto", r"mt6899_afe", r"mt6899-afe\.o$"),  # sound/soc/mediatek/mt6899/
 "boot-dt": ("image", r"__dtb_mt6899_rodin", r"mt6899-rodin\.dtb\.o$"),  # arch/arm64/boot/dts/mediatek/
 "camera": ("sem-objeto", r"mt6899_camisp|mtk_camsys", r"camisp.*\.o$"),  # drivers/media/platform/mediatek/
 "charger": ("modulo", r"mt6375_chg|mt6363_charger", r"(mt6375-rodin|mt6363-charger-rodin)\.o$"),  # drivers/mfd/,power/supply/
 "clocks": ("image", r"clk_mt6899", r"clk-mt6899.*\.o$"),  # drivers/clk/mediatek/
 "display": ("modulo", r"mtk_dsi_mt6899", r"mtk_dsi_mt6899\.o$"),  # drivers/gpu/drm/mediatek/
 "fingerprint": ("sem-objeto", r"goodix_fp|xiaomi_spi_tee", r"(goodix-fp|xiaomi-spi-tee).*\.o$"),
 "gpu": ("modulo", r"panthor|mt6899_mali", r"(panthor|mali).*\.o$"),  # drivers/gpu/
 "gps-connsys": ("sem-objeto", r"mt6899_consys|connsys_gps", r".*consys.*\.o$"),  # drivers/misc/mediatek/connectivity/
 "iommu-smi": ("sem-objeto", r"mt6899_smi|mtk_iommu_mt6899", r"(mtk-iommu|mt6899-smi).*\.o$"),  # drivers/iommu/
 "modem-ccci": ("sem-objeto", r"ccci_ccif|mt6899_ccci", r"ccci.*\.o$"),  # drivers/misc/mediatek/ccci/
 "nfc": ("modulo", r"nfc_mt6899|p61_nfc", r"nfc-mt6899-rodin\.o$"),  # drivers/nfc/
 "opp-cpufreq": ("modulo", r"mediatek_cpufreq_hw|mt6899_cpufreq", r"mediatek-cpufreq-hw\.o$"),  # drivers/cpufreq/
 "pinctrl": ("image", r"pinctrl_mt6899|mtk_eint_mt6899", r"(pinctrl-mt6899|mtk-eint-mt6899)\.o$"),  # drivers/pinctrl/mediatek/
 "sensores": ("sem-objeto", r"mt6899_sensorhub|scp_sensorhub", r"mtk_scp_mt6899\.o$"),  # drivers/remoteproc/
 "suspend": ("sem-objeto", r"mt6899_suspend", r"mt6899-suspend.*\.o$"),
 "termica-lvts": ("sem-objeto", r"mt6899_lvts", r"mt6899-lvts\.o$"),  # drivers/thermal/
 "touch": ("modulo", r"focaltech_ft3683g|goodix_gt9916r", r"(focaltech-ft3683g|goodix-gt9916r)\.o$"),  # drivers/input/touchscreen/
 "ufs": ("sem-objeto", r"mt6899_ufshci|ufshci_mediatek", r"ufshci-mediatek\.o$"),  # drivers/ufs/host/
 "usb": ("image", r"mt6899_mtu3|mtu3_mt6899", r"mtu3.*\.o$"),  # drivers/usb/mtu3/
 "wifi-bt": ("sem-objeto", r"mt6899_wifi|mt6899_wlan", r"mt6899-wifi.*\.o$"),  # drivers/net/wireless/mediatek/
}
assert len(TABLE) == 21, len(TABLE)

def ar_members(data):
    """Nomes dos membros de um arquivo ar (formato System V/GNU)."""
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("built-in.a sem magic ar")
    names, off, longnames = [], 8, b""
    while off + 60 <= len(data):
        hdr = data[off:off+60]
        if hdr[58:60] != b"`\n":
            raise ValueError("header ar malformado")
        name = hdr[0:16].decode("ascii", "strict").strip()
        size = int(hdr[48:58].decode("ascii").strip())
        body = data[off+60:off+60+size]
        if name == "//":
            longnames = body
        elif name.startswith("/") and name[1:].isdigit():
            end = longnames.find(b"/\n", int(name[1:]))
            names.append(longnames[int(name[1:]):end].decode())
        elif name not in ("/",):
            names.append(name.rstrip("/"))
        off += 60 + size + (size & 1)
    return names

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help=".kernel-out (ou fixture)")
    ap.add_argument("--expect", action="append", default=[],
                    help="sobrescreve declarado: nome=image|modulo|sem-objeto")
    a = ap.parse_args()
    out, errors = pathlib.Path(a.out), []
    declared = {k: v[0] for k, v in TABLE.items()}
    for e in a.expect:
        k, _, v = e.partition("=")
        if k not in TABLE or v not in ("image", "modulo", "sem-objeto"):
            print(f"FAIL: --expect invalido: {e}"); return 1
        declared[k] = v
    smap = out / "System.map"
    if not smap.is_file() or smap.stat().st_size == 0:
        print("FAIL: System.map ausente/vazio (nunca rc=0 sem mapa)"); return 1
    symbols = []
    for ln, line in enumerate(smap.read_text(errors="strict").splitlines(), 1):
        m = re.fullmatch(r"[0-9a-fA-F]+ [A-Za-z] (\S+)", line.strip())
        if not m:
            errors.append(f"System.map:{ln} malformada: {line!r}")
        else:
            symbols.append(m.group(1))
    if not symbols:
        print("FAIL: System.map sem simbolos"); return 1
    builtin_objs, module_objs = [], []
    for p in sorted(out.rglob("built-in.a")):
        try:
            builtin_objs += ar_members(p.read_bytes())
        except Exception as exc:
            errors.append(f"{p}: {exc}")
    mb = out / "modules.builtin"
    if mb.is_file():  # lista de built-ins: stem.ko -> stem.o na Image
        builtin_objs += [pathlib.Path(l.strip()).stem + ".o"
                         for l in mb.read_text().splitlines() if l.strip()]
    module_objs = [p.stem + ".o" for p in sorted(out.rglob("*.ko"))]
    mo = out / "modules.order"  # lista de =m do build (nunca Image)
    if mo.is_file():
        module_objs += [pathlib.Path(l.strip()).stem + ".o"
                        for l in mo.read_text().splitlines() if l.strip()]
    # ambiguidade: mesmo simbolo/objeto em 2+ subsistemas = double-count
    for kind, items, idx in (("simbolo", symbols, 1),
                             ("objeto", builtin_objs + module_objs, 2)):
        for it in sorted(set(items)):
            hits = [k for k in sorted(TABLE) if re.search(TABLE[k][idx], it)]
            if len(hits) > 1:
                errors.append(f"ambiguidade {kind} {it}: {','.join(hits)}")
    rows = []
    for name in sorted(TABLE):
        _, sym_re, obj_re = TABLE[name]
        in_image = any(re.search(sym_re, s) for s in symbols) or \
                   any(re.search(obj_re, o) for o in builtin_objs)
        in_mod = any(re.search(obj_re, o) for o in module_objs)
        classe = "image" if in_image else "modulo" if in_mod else "sem-objeto"
        rows.append((name, declared[name], classe))
        if classe != declared[name]:
            errors.append(f"{name}: declarado={declared[name]} real={classe}"
                          + (" (=m nao satisfaz Image)" if declared[name] == "image"
                             and classe == "modulo" else ""))
    print("subsistema\tdeclarado\tclasse")
    for r in rows:
        print("\t".join(r))
    for e in errors:
        print(f"FAIL: {e}")
    print("RESULTADO: " + ("FAIL" if errors else "PASS") +
          f" image={sum(c=='image' for _,_,c in rows)}"
          f" modulo={sum(c=='modulo' for _,_,c in rows)}"
          f" sem-objeto={sum(c=='sem-objeto' for _,_,c in rows)} HW=0")
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
