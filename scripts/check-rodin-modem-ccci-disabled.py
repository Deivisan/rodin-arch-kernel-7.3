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
# Onda2/3 (base 92db9afa): 3 furos medidos com PASS neste
# checker -- (1) os pools reserved-memory do dpmaif em
# mt6899-rodin.dts (ccci-dpmaif-*-memory, disabled) podiam
# flipar p/ okay e alocar memoria do modem sem driver;
# (2) no proibido (ccci-scp/slbc) e prop pendurada num
# override &ccifdriver so eram banidos no dtsi, nao no .dts,
# e um 2o override era ignorado (so o 1o era lido);
# (3) rodin-73-net-rmnet.config e um 4o espelho parcial
# (RMNET/WWAN off, sem WWAN_DEBUGFS) que este checker nao lia:
# flip/remocao nele passava. Agora: 4 espelhos exatos, pools
# disabled sem consumidor memory-region, proibicoes valem nos
# dois arquivos e em TODOS os overrides.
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
NET_FRAGMENT = "arch/arm64/configs/rodin-73-net-rmnet.config"
MIRRORS = (DEFCONFIG, SEED, FRAGMENT, NET_FRAGMENT)
# Conjunto OFF exato pinado nos 4 espelhos (medido na base
# 7f75f7fa: WWAN=m e RMNET=m em defconfig+seed, WWAN_DEBUGFS
# off, nenhum fragmento citava a familia; em 92db9afa o
# fragmento net-rmnet pinava RMNET/WWAN sem WWAN_DEBUGFS).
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
# Pools reserved-memory do modem em mt6899-rodin.dts: disabled
# e sem consumidor; okay alocaria memoria p/ driver inexistente.
# label -> (node, compatible, size exato sem espacos)
POOLS = {
    "dpmaif_resv_cache_mem": (
        "ccci-dpmaif-cache-memory",
        "mediatek,dpmaif-resv-cache-mem", "<0x00x00190000>"),
    "dpmaif_resv_nocache_mem": (
        "ccci-dpmaif-nocache-memory",
        "mediatek,dpmaif-resv-nocache-mem", "<0x00x0050000>"),
}
BANNED_PROPS = ("clocks", "power-domains", "-supply", "resets",
                "iommus", "firmware-name", "memory-region")
BANNED_NODES = ("ccci-scp@", "slbc@", "mediatek,slbc")

# Forma DT exata (lane4 2246): allowlist ordenada (prop, valor
# normalizado) de cada no/pool/override. Lista de banidos nao
# basta: prop nova fora dela (mediatek,md-*), filho sem status,
# compatible com fallback, IRQ trocada e no-map no pool errado
# passavam com PASS nos dois checkers (mutantes medidos).
# Qualquer prop/filho/valor fora da forma = FAIL fail-closed.
EXACT_NODES = {
    "mddriver": (("compatible", '"mediatek,mddriver"'),
                 ("reg", "<0 0x0d180000 0 0x2000>"),
                 ("status", '"disabled"')),
    "ccifdriver": (("compatible", '"mediatek,ccci_ccif"'),
                   ("reg", "<0 0x10209000 0 0x1000>, "
                           "<0 0x1020a000 0 0x1000>"),
                   ("reg-names", '"ap", "md"'),
                   ("interrupts",
                    "<GIC_SPI 878 IRQ_TYPE_LEVEL_HIGH>, "
                    "<GIC_SPI 879 IRQ_TYPE_LEVEL_HIGH>"),
                   ("interrupt-names", '"ap", "md"'),
                   ("mediatek,sram-size", "<512>"),
                   ("status", '"disabled"')),
    "dpmaif": (("compatible", '"mediatek,dpmaif"'),
               ("reg", "<0 0x10014000 0 0>"),
               ("status", '"disabled"')),
}
EXACT_POOLS = {
    "dpmaif_resv_cache_mem": (
        ("compatible", '"mediatek,dpmaif-resv-cache-mem"'),
        ("size", "<0x0 0x00190000>"),
        ("alignment", "<0x0 0x10000>"),
        ("alloc-ranges", "<0x0 0x40000000 0x0 0xf0000000>"),
        ("status", '"disabled"')),
    "dpmaif_resv_nocache_mem": (
        ("compatible", '"mediatek,dpmaif-resv-nocache-mem"'),
        ("no-map", None),
        ("size", "<0x0 0x0050000>"),
        ("alignment", "<0x0 0x10000>"),
        ("alloc-ranges", "<0x0 0x40000000 0x0 0xf0000000>"),
        ("status", '"disabled"')),
}
EXACT_OVERRIDE = (("status", '"disabled"'),)


def _exact_form(errs, where, body, want):
    """Body == allowlist exata: sem filho, sem prop extra,
    compatible unico exato, status exato, valores pinados."""
    if "{" in body or "}" in body:
        errs.append(f"{where}: filho extra na forma DT exata")
        return
    got = []
    for stmt in body.split(";"):
        stmt = stmt.strip()
        if not stmt:
            continue
        m = re.fullmatch(r"([#\w,.-]+)(?:\s*=\s*(.+))?",
                         stmt, flags=re.S)
        if not m:
            errs.append(f"{where}: statement fora da forma: "
                        f"{stmt!r}")
            return
        val = " ".join(m.group(2).split()) if m.group(2) else None
        got.append((m.group(1), val))
    if got != list(want):
        errs.append(f"{where}: forma DT exata divergente: "
                    f"{got} != {list(want)}")



def _status_exact(errs, where, body):
    # Exatamente 1 status e ==disabled: duplicado ("ok" depois de
    # "disabled") vence no merge do dtc e ligava o no com PASS;
    # /delete-property/ status idem (sem status = enabled).
    vals = re.findall(r'status\s*=\s*"([^"]*)"\s*;', body)
    if vals != ["disabled"]:
        errs.append(f"{where}: status exato != [disabled]: {vals}")


def _node_body(dtsi, label, node):
    m = re.search(rf"{label}:\s*{re.escape(node)}\s*\{{(.*?)"
                  rf"\n\s*\}};", dtsi, re.S)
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
    rodin_code = re.sub(r"/\*.*?\*/", "", rodin, flags=re.S)
    for label, (node, compat, reg) in NODES.items():
        if len(re.findall(rf"\b{label}\s*:", dtsi_code)) != 1:
            errs.append(f"{label}: definicao duplicada/ausente dtsi")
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
        _status_exact(errs, f"{label} dtsi", body)
        _exact_form(errs, f"{label} dtsi", body,
                    EXACT_NODES[label])
        for prop in BANNED_PROPS:
            if re.search(rf"\b{re.escape(prop)}\s*=", body):
                errs.append(f"{label}: prop pendurada {prop}=")
        # TODOS os overrides: um 2o &label okay/com prop vence
        # no merge do dtc, nao pode passar atras do 1o disabled.
        overs = re.findall(rf"&{label}\s*\{{([^}}]*)\}}", rodin_code)
        if not overs:
            errs.append(f"&{label} override disabled ausente rodin.dts")
        for over in overs:
            if 'status = "disabled";' not in over:
                errs.append(f"&{label} override sem disabled rodin.dts")
            if 'status = "okay"' in over:
                errs.append(f"&{label} override okay em rodin.dts")
            _status_exact(errs, f"&{label} override", over)
            _exact_form(errs, f"&{label} override", over,
                        EXACT_OVERRIDE)
            for prop in BANNED_PROPS:
                if re.search(rf"\b{re.escape(prop)}\s*=", over):
                    errs.append(f"&{label}: prop pendurada {prop}=")
    for label, (node, compat, size) in POOLS.items():
        if len(re.findall(rf"\b{label}\s*:", rodin_code)) != 1:
            errs.append(f"{label}: definicao duplicada/ausente rodin")
        body = _node_body(rodin_code, label, node)
        if body is None:
            errs.append(f"pool {label} ({node}) ausente rodin.dts")
            continue
        if f'compatible = "{compat}";' not in body:
            errs.append(f"{label}: compatible != {compat}")
        got = re.search(r"size\s*=\s*(.*?);", body, re.S)
        if not got or re.sub(r"\s+", "", got.group(1)) != size:
            errs.append(f"{label}: size divergente do inventario")
        if 'status = "disabled";' not in body:
            errs.append(f"{label}: pool nao disabled rodin.dts")
        if 'status = "okay"' in body:
            errs.append(f"{label}: pool okay aloca memoria do modem")
        _status_exact(errs, f"pool {label}", body)
        _exact_form(errs, f"pool {label}", body,
                    EXACT_POOLS[label])
        if re.search(rf"memory-region\s*=\s*<[^>]*&{label}\b",
                     rodin_code + dtsi_code):
            errs.append(f"{label}: consumidor memory-region sem driver")
        for over in re.findall(rf"&{label}\s*\{{([^}}]*)\}}",
                                rodin_code):
            if 'status = "okay"' in over:
                errs.append(f"&{label} override okay em rodin.dts")
            _status_exact(errs, f"&{label} override", over)
            _exact_form(errs, f"&{label} override", over,
                        EXACT_OVERRIDE)
    for needle in ("/delete-property/", "/delete-node/"):
        if needle in dtsi_code or needle in rodin_code:
            errs.append(f"{needle} apaga status/no disabled (fail-open)")
    for needle in BANNED_NODES:
        if needle in dtsi_code or needle in rodin_code:
            errs.append(f"{needle} descrito sem size/compatible medidos")
    if "mediatek,sram-size = <512>;" not in dtsi_code:
        errs.append("ccifdriver: mediatek,sram-size != <512>")
    for sym in re.findall(r"^CONFIG_([A-Z0-9_]*CCCI[A-Z0-9_]*)=[ym]",
                          cfg, re.M):
        errs.append(f"CONFIG_{sym} habilitado sem driver CCCI")
    # 4 espelhos: mesmo conjunto da familia, tudo OFF explicito.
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
          "dtsi+rodin pools dpmaif disabled sem consumidor "
          "sem provider pendurado sem ccci-scp/slbc "
          "WWAN/RMNET OFF exato nos 4 espelhos HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
