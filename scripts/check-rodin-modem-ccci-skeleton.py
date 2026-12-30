#!/usr/bin/env python3
"""Onda5: CCCI skeleton fail-closed audit (rodin MT6899, 7.3).

Usage: check-rodin-modem-ccci-skeleton.py <tree-root>
NAO-FLASHABLE, HW=0: offline/source-level only; authorises no
boot, IPC, firmware load, flash, reboot or UFS write.

Asserts, all fail-closed:
 - mt6899-modem.dtsi: exactly the 3 pinned nodes (mddriver,
   ccifdriver, dpmaif), each exactly one status="disabled",
   pinned compatible/reg, no memory-region/clocks/
   power-domains/regulator consumer wiring; reg windows do
   not overlap each other.
 - mt6899-rodin.dts reserved-memory: both ccci-dpmaif pools
   pinned (compatible/size/alignment/alloc-ranges), exactly
   one status="disabled", no fixed reg; no &dpmaif_resv_*
   consumer reference anywhere in either DTS file.
 - overlap: every alloc-range/fixed-reg pair among reserved
   children that overlaps is reported, and is tolerable ONLY
   while every dynamic side is disabled (the dpmaif pools'
   alloc-range covers mkp and pmsg by vendor design).
 - driver: probe returns -ENODEV, of_match is exactly the 3
   pinned compatibles in canonical ccif < mddriver < dpmaif
   order with matching stage .data, no MODULE_DEVICE_TABLE/
   MODULE_ALIAS autoload surface, and no boot/IPC/firmware/
   hardware
   token appears (ioremap, IRQ, clock, regulator, mailbox,
   rpmsg, request_firmware, DO_START, ...).
 - driver forma exata (caca-1253): todo return do driver esta
   na whitelist por sequencia exata (-ENODEV x3 no gate, ret,
   -ENODEV final) -- `return (0);` condicional, 0x0, +0 ou
   ret=0 bindam o skeleton e escapavam do regex return 0;
   a tabela mt6899_ccci_windows[] e golden pin (id/nome/
   base/size exatos, espelho do dtsi: endereco trocado
   passava); a guarda unsigned do indice de stage_names e
   forma exata unica (ternario vivo, 1 indice, sem if(0&&..)
   morto com indice desguardado).
 - config: Kconfig bool (never tristate/module) with no
   default y/m; fragment
   pins exactly "# CONFIG_MTK_CCCI_MT6899 is not set".
 - build wiring (reposicao-1612): Makefile.mt6899-ccci is
   exactly obj-$(CONFIG_MTK_CCCI_MT6899) -- obj-y/obj-m or
   any extra obj line would build the skeleton past the
   config-off pin (no checker read that fragment before);
   Kconfig has no select/imply/def_bool/def_tristate (a
   select would arm a foreign stack the day the skeleton
   is enabled, def_bool would flip it on by itself); the
   driver declares no MODULE_FIRMWARE (firmware packaging
   surface for a modem with no measured firmware path).
 - pin fragmento x resto (noite-0400 lane08): o simbolo local
   MTK_CCCI_MT6899 so existe no fragmento skeleton. Qualquer
   atribuicao dele (=y/=m/is not set, mesmo com comentario ou
   espaco a direita) em rodin_defconfig, seed-off.config ou
   qualquer outro arch/arm64/configs/*.config e FAIL: os
   checkers de espelho so liam 4 arquivos, entao um =y num
   fragmento vizinho passava e o merge_config ligaria o
   esqueleto sem provider medido nem OK do Deivison; no
   defconfig/seed o pin ainda quebra o regen (088b456).
"""
import re
import sys
from pathlib import Path

MODEM_NODES = {  # label -> (compatible, [(base, size), ...])
    "mddriver": ("mediatek,mddriver", [(0x0D180000, 0x2000)]),
    "ccifdriver": ("mediatek,ccci_ccif",
                   [(0x10209000, 0x1000), (0x1020A000, 0x1000)]),
    "dpmaif": ("mediatek,dpmaif", [(0x10014000, 0)]),
}
POOLS = {  # node name -> (label, compatible, size, align, alloc)
    "ccci-dpmaif-cache-memory": (
        "dpmaif_resv_cache_mem", "mediatek,dpmaif-resv-cache-mem",
        0x190000, 0x10000, (0x40000000, 0xF0000000)),
    "ccci-dpmaif-nocache-memory": (
        "dpmaif_resv_nocache_mem", "mediatek,dpmaif-resv-nocache-mem",
        0x50000, 0x10000, (0x40000000, 0xF0000000)),
}
FORBIDDEN_DRIVER = (
    "ioremap", "request_irq", "devm_request", "clk_prepare",
    "clk_enable", "regulator_enable", "request_firmware",
    "firmware_request", "mbox_", "rpmsg", "DO_START",
    "writel", "readl", "dma_alloc", "of_reserved_mem",
    "memory-region", "nvram", "NVRAM",
)
PATHS = {
    "modem": "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi",
    "rodin": "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "driver": "drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c",
    "kconfig": "drivers/misc/mediatek/ccci/Kconfig.mt6899-ccci",
    "makefile": "drivers/misc/mediatek/ccci/Makefile.mt6899-ccci",
    "fragment": "arch/arm64/configs/rodin-73-modem-ccci-skeleton.config",
    "defconfig": "arch/arm64/configs/rodin_defconfig",
    "seed": "arch/arm64/configs/seed-off.config",
}
CONFIGS_DIR = "arch/arm64/configs"
# Whitelist de returns do driver, sequencia exata: gate de
# providers (disabled, sem clocks/power-domains, final),
# propagacao do erro do gate no probe e recusa final. Qualquer
# outra forma (return (0), 0x0, +0, return solto, ret=0) e
# bind possivel do skeleton: FAIL, nao regex de grafia.
DRIVER_RETURNS = ["-ENODEV", "-ENODEV", "-ENODEV", "ret",
                  "-ENODEV"]
# Golden pin da tabela de janelas do driver (espelho exato do
# mt6899-modem.dtsi pinado acima): id, nome, base, size.
DRIVER_WINDOWS = [
    ("MT6899_CCCI_MDDRIVER", "mddriver", 0x0D180000, 0x2000),
    ("MT6899_CCCI_CCIF_AP", "ccif-ap", 0x10209000, 0x1000),
    ("MT6899_CCCI_CCIF_MD", "ccif-md", 0x1020A000, 0x1000),
    ("MT6899_CCCI_DPMAIF", "dpmaif", 0x10014000, 0),
]
DRIVER_STAGE_NAMES = [
    ("MTK_CCCI_STAGE_CCIF", "ccci_ccif"),
    ("MTK_CCCI_STAGE_MDDRIVER", "mddriver"),
    ("MTK_CCCI_STAGE_DPMAIF", "dpmaif"),
]
# Atribuicao do simbolo local em qualquer forma que o
# merge_config/kconfig aceitaria ou que um regen reemitiria:
# =y/=m/=n ou "# ... is not set", com espaco/comentario a
# direita (a forma canonica ja caia nos espelhos; a evasiva
# com comentario a direita escapava do $ do MODEM_FAMILY).
SYMBOL_ASSIGN = re.compile(
    r"^\s*#?\s*CONFIG_MTK_CCCI_MT6899\s*(?:=|is not set\b)",
    flags=re.M)


def audit_config_scan(configs):
    """configs: {rel-path: texto} de configs que NAO sao o
    fragmento skeleton. Retorna erros: o simbolo local nao
    pode aparecer atribuido em nenhum deles."""
    err = []
    for rel in sorted(configs):
        if rel == PATHS["fragment"]:
            continue
        for ln in configs[rel].splitlines():
            if SYMBOL_ASSIGN.match(ln):
                err.append(
                    f"config: MTK_CCCI_MT6899 fora do fragmento "
                    f"skeleton em {rel}: {ln.strip()!r} (simbolo "
                    f"local; flip exige provider+OK, regen "
                    f"088b456)")
    return err


# Unica linha de build permitida no fragmento Makefile: o
# objeto so entra via simbolo local (off no fragmento). obj-y
# compilaria o skeleton com CONFIG off, obj-m criaria a
# superficie de modulo/autoload que o bool existe p/ negar.
MAKEFILE_OBJ = "obj-$(CONFIG_MTK_CCCI_MT6899) += mtk-ccci-mt6899.o"


def audit_build_wiring(makefile, kconfig, driver):
    """Makefile/Kconfig/driver: superficie de build fail-closed.

    makefile/kconfig/driver sao os textos reais dos fragmentos
    e do .c. Retorna erros (vazia = PASS)."""
    err = []
    obj = [" ".join(ln.split()) for ln in makefile.splitlines()
           if re.match(r"\s*(obj|lib|subdir)-", ln)]
    if obj != [MAKEFILE_OBJ]:
        err.append(f"makefile: linhas de build {obj} != "
                   f"[{MAKEFILE_OBJ!r}] (obj-y/obj-m fura o "
                   f"pin CONFIG off / bool sem modulo)")
    for kw in ("select", "imply", "def_bool", "def_tristate"):
        if re.search(rf"^\s*{kw}\b", kconfig, flags=re.M):
            err.append(f"kconfig: {kw} proibido (select/imply "
                       f"arma stack estrangeiro ao ligar o "
                       f"skeleton; def_bool/def_tristate liga "
                       f"sem fragmento nem OK)")
    if re.search(r"\bMODULE_FIRMWARE\b", strip_comments(driver)):
        err.append("driver: MODULE_FIRMWARE proibido (superficie "
                   "de firmware sem path medido nem provider)")
    return err


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def node_body(text, label):
    """Body of `label: name@addr { ... };` (no nested nodes)."""
    m = re.search(rf"(?<![\w-]){label}\s*:\s*[\w@.-]+\s*\{{(.*?)\}};",
                  text, flags=re.S)
    return m.group(1) if m else None


def cells(body, prop):
    # reg may carry several <...> groups: reg = <..>, <..>;
    m = re.search(rf"(?<![\w-]){prop}\s*=\s*((?:<[^>]*>\s*,?\s*)+);",
                  body)
    if not m:
        return None
    return [int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+",
                                          m.group(1))]


def u64pairs(v):
    return [((v[i] << 32) | v[i + 1], (v[i + 2] << 32) | v[i + 3])
            for i in range(0, len(v) - 3, 4)]


def overlaps(a, b):
    return a[1] > 0 and b[1] > 0 and a[0] < b[0] + b[1] \
        and b[0] < a[0] + a[1]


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


def statuses(body):
    return re.findall(r'status\s*=\s*"([^"]*)"', body)


def audit_texts(texts, extra_configs=None):
    """texts: dict PATHS-key -> str. extra_configs: {rel: str}
    dos demais arch/arm64/configs/*.config. (errors, overlaps)."""
    err, ovl = [], []
    modem = strip_comments(texts["modem"])
    rodin = strip_comments(texts["rodin"])

    # --- modem nodes: pinned, disabled, unwired, disjoint ---
    windows = []
    for label, (compat, regs) in MODEM_NODES.items():
        body = node_body(modem, label)
        if body is None:
            err.append(f"modem: node {label} ausente")
            continue
        if modem.count(f"{label}:") != 1:
            err.append(f"modem: node {label} duplicado")
        if statuses(body) != ["disabled"]:
            err.append(f"modem: {label} status={statuses(body)} != [disabled]")
        if f'compatible = "{compat}"' not in body:
            err.append(f"modem: {label} compatible != {compat}")
        _exact_form(err, f"modem: {label}", body,
                    EXACT_NODES[label])
        got = u64pairs(cells(body, "reg") or [])
        if got != regs:
            err.append(f"modem: {label} reg={got} != {regs}")
        # AP/MD windows+IRQs are named only on ccif (2 regs,
        # 2 SPIs); a swapped/missing name would let a future
        # driver map the MD window as AP.  Other nodes: none.
        for prop in ("reg-names", "interrupt-names"):
            want = '"ap", "md"' if label == "ccifdriver" else None
            m = re.search(rf"{prop}\s*=\s*([^;]+);", body)
            got_names = m.group(1).strip() if m else None
            if got_names != want:
                err.append(f"modem: {label} {prop}={got_names} "
                           f"!= {want}")
        for prop in ("memory-region", "clocks", "power-domains",
                     "*-supply"):
            if prop.strip("*-") in body:
                err.append(f"modem: {label} com {prop} (consumer wiring)")
        windows += [(label, r) for r in regs]
    for i, (la, ra) in enumerate(windows):
        for lb, rb in windows[i + 1:]:
            if overlaps(ra, rb):
                err.append(f"modem: reg overlap {la}{ra} x {lb}{rb}")

    # Overrides &label no rodin.dts: forma exata so
    # status="disabled" (prop/filho extra arma o bloco sem
    # tocar o dtsi; este checker nao lia overrides).
    for label in MODEM_NODES:
        overs = re.findall(rf"&{label}\s*\{{([^}}]*)\}}", rodin)
        if not overs:
            err.append(f"modem: &{label} override ausente rodin")
        for over in overs:
            _exact_form(err, f"modem: &{label} override", over,
                        EXACT_OVERRIDE)

    # --- reserved-memory children: parse generically ---
    m = re.search(r"reserved-memory\s*\{(.*?)\n\t\};", rodin, flags=re.S)
    if not m:
        err.append("rodin: reserved-memory ausente")
        children = {}
    else:
        children = {}
        for lab, name, body in re.findall(
                r"(\w+)\s*:\s*([\w@.-]+)\s*\{(.*?)\};",
                m.group(1), flags=re.S):
            children[name] = (lab, body)
    ranges = {}  # name -> (range, is_dynamic, disabled)
    for name, (lab, body) in children.items():
        alloc = cells(body, "alloc-ranges")
        reg = cells(body, "reg")
        if alloc:
            ranges[name] = (u64pairs(alloc)[0], True,
                            statuses(body) == ["disabled"])
        elif reg:
            ranges[name] = (u64pairs(reg)[0], False,
                            statuses(body) == ["disabled"])
    for name, (lab, compat, size, align, alloc) in POOLS.items():
        if name not in children:
            err.append(f"reserved: pool {name} ausente")
            continue
        got_lab, body = children[name]
        if got_lab != lab:
            err.append(f"reserved: {name} label {got_lab} != {lab}")
        if statuses(body) != ["disabled"]:
            err.append(f"reserved: {name} status={statuses(body)}")
        if f'compatible = "{compat}"' not in body:
            err.append(f"reserved: {name} compatible != {compat}")
        if lab in EXACT_POOLS:
            _exact_form(err, f"reserved: {name}", body,
                        EXACT_POOLS[lab])
        sz = cells(body, "size") or []
        if len(sz) != 2 or ((sz[0] << 32) | sz[1]) != size:
            err.append(f"reserved: {name} size != {size:#x}")
        al = cells(body, "alignment") or []
        if len(al) != 2 or ((al[0] << 32) | al[1]) != align:
            err.append(f"reserved: {name} alignment != {align:#x}")
        if u64pairs(cells(body, "alloc-ranges") or []) != [alloc]:
            err.append(f"reserved: {name} alloc-ranges != {alloc}")
        if cells(body, "reg") is not None:
            err.append(f"reserved: {name} com reg fixo (carve-out)")
        # consumer flip: &label anywhere outside its definition
        for src_name, src in (("modem", modem), ("rodin", rodin)):
            if f"&{lab}" in src:
                err.append(f"reserved: consumer &{lab} em {src_name}")
    if "memory-region" in modem:
        err.append("modem: memory-region presente (consumer)")

    # --- overlap: report all; tolerate only all-dynamic-disabled ---
    names = sorted(ranges)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ra, da, disa = ranges[a]
            rb, db, disb = ranges[b]
            if overlaps(ra, rb):
                ovl.append(f"{a} {ra} x {b} {rb}")
                if (da and not disa) or (db and not disb):
                    err.append(
                        f"overlap com pool habilitado: {a} x {b}")

    # --- driver: -ENODEV, pinned match, no hw/boot/IPC/fw ---
    drv = strip_comments(texts["driver"])
    if not re.search(r"probe[^{]*\{(?:[^{}]|\{[^{}]*\})*"
                     r"return\s+-ENODEV\s*;", drv, flags=re.S):
        err.append("driver: probe nao retorna -ENODEV")
    # Whitelist exata: grafia de sucesso nao importa, so as
    # formas pinadas passam, na ordem pinada.
    returns = [re.sub(r"\s+", "", e)
               for e in re.findall(r"\breturn\b([^;]*);", drv)]
    if returns != DRIVER_RETURNS:
        err.append(f"driver: returns {returns} != whitelist "
                   f"{DRIVER_RETURNS} (bind possivel)")
    # ret so nasce do gate, so e testado e so e propagado:
    # ret=0 + return ret manteria a whitelist e bindaria.
    if len(re.findall(r"\bret\b", drv)) != 3 or \
            "int ret = mtk_ccci_gate_providers(&pdev->dev);" \
            not in drv or \
            not re.search(r"if \(ret\)\s*return ret;", drv):
        err.append("driver: ret fora da forma exata "
                   "(init do gate + if (ret) return ret)")
    if re.search(r"\bgoto\b", drv):
        err.append("driver: goto presente (fluxo nao pinado)")
    # Golden pin das janelas: endereco/size/nome trocado na
    # tabela (sem consumidor hoje) envenena o port futuro e
    # divergia do dtsi pinado sem nenhum checker ver.
    got_windows = [(i, n, int(b, 0), int(s, 0)) for i, n, b, s
                   in re.findall(
                       r"\[(MT6899_CCCI_\w+)\]\s*=\s*\{\s*"
                       r'"([^"]+)",\s*(0x[0-9a-fA-F]+|\d+),\s*'
                       r"(0x[0-9a-fA-F]+|\d+)\s*\}", drv)]
    if got_windows != DRIVER_WINDOWS:
        err.append(f"driver: janelas {got_windows} != golden "
                   f"{DRIVER_WINDOWS}")
    if drv.count("mt6899_ccci_windows") != 2:
        err.append("driver: mt6899_ccci_windows fora da forma "
                   "exata (tabela + static_assert)")
    got_names = re.findall(
        r'\[(MTK_CCCI_STAGE_\w+)\]\s*=\s*"([^"]+)"', drv)
    if got_names != DRIVER_STAGE_NAMES:
        err.append(f"driver: stage_names {got_names} != "
                   f"{DRIVER_STAGE_NAMES}")
    # Guarda unsigned viva e unica: substring solta passava
    # com a guarda morta em if (0 && ...) e o indice
    # desguardado (stage negativo = leitura fora da tabela).
    guard = re.findall(
        r"\(unsigned int\)stage < MTK_CCCI_NR_STAGES \?\s*"
        r'mtk_ccci_stage_names\[stage\] : "unknown"', drv)
    if len(guard) != 1 or \
            drv.count("mtk_ccci_stage_names[stage]") != 1:
        err.append("driver: guarda unsigned de stage_names "
                   "ausente/duplicada ou indice desguardado")
    if re.search(r"\bif\s*\(\s*(?:0|false)\b|\b0\s*&&", drv):
        err.append("driver: guarda morta if (0/false/0 && ...)"
                   " presente")
    got_compat = re.findall(r'\.compatible\s*=\s*"([^"]+)"', drv)
    # Canonical order, not just the set: ccif HIF first, MD
    # sequencer second, dpmaif data path last (6.6 HS1 class).
    want = ["mediatek,ccci_ccif", "mediatek,mddriver",
            "mediatek,dpmaif"]
    if got_compat != want:
        err.append(f"driver: of_match {got_compat} != canonico "
                   f"{want} (ccif<mddriver<dpmaif)")
    stages = re.findall(r"\.data\s*=\s*\(void \*\)"
                        r"(MTK_CCCI_STAGE_\w+)", drv)
    want_stages = ["MTK_CCCI_STAGE_CCIF",
                   "MTK_CCCI_STAGE_MDDRIVER",
                   "MTK_CCCI_STAGE_DPMAIF"]
    if stages != want_stages:
        err.append(f"driver: stage .data {stages} != "
                   f"{want_stages}")
    if re.search(r"MODULE_(?:DEVICE_TABLE|ALIAS)\b", drv):
        err.append("driver: MODULE_DEVICE_TABLE/ALIAS = "
                   "modalias de autoload proibido")
    for tok in FORBIDDEN_DRIVER:
        if tok in drv:
            err.append(f"driver: token proibido {tok!r}")

    # --- config: default off + fragment pin exato ---
    if not re.search(r"config MTK_CCCI_MT6899\s*\n\s*bool\b",
                     texts["kconfig"]):
        err.append("kconfig: MTK_CCCI_MT6899 bool ausente")
    if re.search(r"^\s*tristate\b", texts["kconfig"], flags=re.M):
        err.append("kconfig: tristate proibido (modulo = "
                   "superficie de autoload)")
    if re.search(r"^\s*default\s+[ym]\b", texts["kconfig"], flags=re.M):
        err.append("kconfig: default y/m proibido")
    err += audit_build_wiring(texts.get("makefile", ""),
                              texts["kconfig"], texts["driver"])
    frag = [ln.strip() for ln in texts["fragment"].splitlines()
            if "MTK_CCCI_MT6899" in ln and not ln.strip().startswith("# rodin")]
    if frag != ["# CONFIG_MTK_CCCI_MT6899 is not set"]:
        err.append(f"fragment: pin != off exato: {frag}")

    # --- pin fragmento x resto: simbolo so no skeleton ---
    scan = {}
    for key in ("defconfig", "seed"):
        if key in texts:
            scan[PATHS[key]] = texts[key]
    if extra_configs:
        scan.update(extra_configs)
    err += audit_config_scan(scan)
    return err, ovl


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    root = Path(argv[1])
    texts = {}
    for key, rel in PATHS.items():
        p = root / rel
        if not p.is_file():
            print(f"FAIL: ausente {rel}")
            return 1
        texts[key] = p.read_text()
    # Todos os fragmentos vizinhos entram no scan do pin:
    # merge_config aceita qualquer um deles por ultimo.
    extra = {}
    for p in sorted((root / CONFIGS_DIR).glob("*.config")):
        rel = f"{CONFIGS_DIR}/{p.name}"
        if rel != PATHS["fragment"]:
            extra[rel] = p.read_text()
    err, ovl = audit_texts(texts, extra)
    for o in ovl:
        print(f"overlap (tolerado: pools disabled): {o}")
    if err:
        for e in err:
            print(f"FAIL: {e}")
        return 1
    print("PASS: CCCI skeleton -ENODEV, nodes+pools disabled, "
          f"{len(ovl)} overlap(s) so entre disabled/fixo, "
          f"simbolo local so no fragmento ({len(extra)} configs "
          f"vizinhos + defconfig/seed limpos)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
