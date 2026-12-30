#!/usr/bin/env python3
# Fail-closed: ordem de carga ccci_ccif (modem CCCI MT6899, 7.3).
#
# NAO-FLASHABLE, HW=0, HEAD base 5579580. Contexto medido (6.6):
# ccifdriver ficou unbound porque ccci_ccif.ko nunca foi carregado
# e isso sozinho explica MD_BOOT_HS1_FAIL. Na 7.3 nao ha driver
# CCCI, nem provider de clocks/power-domains/supplies, nem
# reserved-memory medida: entao a ordem canonica futura fica
# registrada como dado e NENHUMA superficie de carga pode existir
# ainda. Qualquer entrada de carga hoje = probe sem provider ou
# ordem invertida reproduzindo o HS1_FAIL.
#
# Ordem canonica quando houver provider medido + OK do Deivison:
#   1. ccci_ccif  (HIF de controle: sram 512, SPI 878/879)
#   2. mddriver   (sequencer/power do MD; DO_START so apos HS1)
#   3. dpmaif     (data path/ccmni, consumidor do HIF)
# Consumidor sem ccif pronto deve -EPROBE_DEFER, nunca subir
# antes nem disparar DO_START.
#
# Superficies banidas ate la (qualquer uma = FAIL):
#  - CONFIG_*CCCI*/*CCIF* =[ym] em qualquer config escaneada
#  - ccci_ccif/ccci-ccif em lista de carga (modules-load.d,
#    modprobe.d, initramfs, *.conf/*.list de modulos)
#  - softdep/MODULE_SOFTDEP/MODULE_ALIAS envolvendo ccci_ccif
#    (autoload por modalias furaria a ordem e o disabled)
#  - phandle &ccifdriver fora da definicao e do override
#    disabled (consumidor forcaria probe/ordem implicita);
#    idem &mddriver/&dpmaif e os pools &dpmaif_resv_*_mem:
#    so &ccifdriver era vigiado fora do rodin.dts, entao um
#    &dpmaif/&mddriver { status="okay"; clocks/memory-region }
#    num fragmento incluido DEPOIS do pin disabled do
#    rodin.dts (pinmux/scp/touch-focaltech, ou connsys/pcie/
#    scpsys apos o modem.dtsi no mt6899.dtsi) vencia o merge
#    do dtc com PASS em todos os checkers modem (disabled/
#    skeleton/diag so leem modem.dtsi+rodin.dts) -- medido
#    PASS neste checker antes do fecho. Idem 2o override
#    &label okay no rodin.dts (so o 1o era lido) e status
#    duplicado no corpo do dtsi (okay apos disabled).
#  - reabertura do no por caminho, sem &label: um
#    &soc { ccifdriver@10209000 { status="okay"; }; };
#    no rodin.dts apos o pin (ou fragmento soc incluido
#    apos o modem.dtsi) funde no mesmo no e o status
#    posterior vence o disabled no merge do dtc, sem
#    nenhum token &ccifdriver p/ a vigia de phandle ver;
#    idem 2a definicao do no no proprio modem.dtsi (so a
#    1a era lida). Medido PASS nos dois mutantes antes
#    do fecho; definicao legitima = 1 por no, so no dtsi.
#  - /delete-property/ dentro do proprio override
#    &ccifdriver { status="disabled"; /delete-property/
#    status; } no rodin.dts (idem corpo do no no dtsi):
#    o checker lia o disabled, mas o dtc apaga a
#    propriedade no merge e no sem status = habilitado
#    (of_device_is_available), probe sem provider fora
#    da ordem. Medido PASS + DTB sem status (lote-0430).
#  - driver registrando "mediatek,ccci_ccif" em .c escaneado
#    (incl. drivers/misc/mediatek: era o ponto cego -- o
#    skeleton real mora la, registrava os 3 compatibles em
#    ordem invertida mddriver<ccif<dpmaif com
#    MODULE_DEVICE_TABLE/modalias de autoload e o checker
#    PASSava sem nunca ver o arquivo)
#  - unica excecao: o skeleton canonico
#    drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c, e so se
#    of_match estiver na ordem canonica com .data de stage,
#    probe retornar -ENODEV e nao houver
#    MODULE_DEVICE_TABLE/MODULE_ALIAS (autoload); todo return
#    do skeleton esta na whitelist {-ENODEV, ret} (caca-1253:
#    `return (0);` condicional escapava do regex return 0 e
#    bindava o skeleton fora da ordem canonica) e `return ret`
#    exige procedencia: toda escrita em ret e -ENODEV ou a
#    chamada do gate (lote-0382: `int ret = 0; return ret;`
#    com -ENODEV literal morto depois PASSava e bindava)
#  - ccifdriver/mddriver/dpmaif nao-disabled no dtsi/rodin.dts
# Usage: check-rodin-ccci-ccif-load-order.py [tree-root]
# Exit 0 = PASS, 1 = FAIL com motivos.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
LOAD_ORDER = ("ccci_ccif", "mddriver", "dpmaif")
NODES = ("mddriver", "ccifdriver", "dpmaif")
CONFIG_ON = re.compile(
    r"^CONFIG_[A-Z0-9_]*(?:CCCI|CCIF)[A-Z0-9_]*=[ym]$", re.M)
LOAD_TOKEN = re.compile(r"\bccci[_-]ccif\b")
LOAD_LIST = re.compile(
    r"(modules-load|modprobe|initramfs|modules\.order|"
    r"\.conf$|\.list$)")
SOFTDEP = re.compile(
    r"(softdep|MODULE_SOFTDEP|MODULE_ALIAS)[^\n]*ccci[_-]ccif|"
    r"ccci[_-]ccif[^\n]*(softdep|MODULE_SOFTDEP|MODULE_ALIAS)")
DRIVER_COMPAT = re.compile(r'"mediatek,ccci_ccif"')
SKELETON = "drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c"
CANON_COMPAT = ("mediatek,ccci_ccif", "mediatek,mddriver",
                "mediatek,dpmaif")
CANON_STAGE = ("MTK_CCCI_STAGE_CCIF", "MTK_CCCI_STAGE_MDDRIVER",
               "MTK_CCCI_STAGE_DPMAIF")
AUTOLOAD = re.compile(r"MODULE_(?:DEVICE_TABLE|ALIAS)\b")


def _skeleton_errs(rel, code):
    """Skeleton so passa canonico e fail-closed; senao erros."""
    errs = []
    got = re.findall(r'\.compatible\s*=\s*"([^"]+)"', code)
    if tuple(got) != CANON_COMPAT:
        errs.append(f"{rel}: of_match {got} fora da ordem "
                    "canonica " + "<".join(LOAD_ORDER))
    stages = re.findall(r"\.data\s*=\s*\(void \*\)"
                        r"(MTK_CCCI_STAGE_\w+)", code)
    if tuple(stages) != CANON_STAGE:
        errs.append(f"{rel}: .data de stage {stages} != "
                    f"{list(CANON_STAGE)}")
    if AUTOLOAD.search(code):
        errs.append(f"{rel}: MODULE_DEVICE_TABLE/ALIAS = "
                    "modalias de autoload fura ordem/disabled")
    if not re.search(r"probe[^{]*\{(?:[^{}]|\{[^{}]*\})*"
                     r"return\s+-ENODEV\s*;", code, flags=re.S):
        errs.append(f"{rel}: probe sem -ENODEV (bind possivel)")
    # Whitelist de forma, nao grafia de sucesso: return (0),
    # 0x0, +0 ou return solto sao bind fora da ordem.
    returns = [re.sub(r"\s+", "", e)
               for e in re.findall(r"\breturn\b([^;]*);", code)]
    if "-ENODEV" not in returns or \
            any(r not in ("-ENODEV", "ret") for r in returns):
        errs.append(f"{rel}: returns {returns} fora da "
                    "whitelist {-ENODEV, ret} (bind possivel)")
    # `return ret` so e fail-closed com procedencia provada:
    # o gate so retorna -ENODEV (whitelist acima), entao toda
    # escrita em ret tem de ser -ENODEV ou a chamada do gate.
    # Parametro/++/--/&ret escrevem sem atribuicao visivel.
    writes = [re.sub(r"\s+", "", w) for w in re.findall(
        r"\bret\s*(?:\+\+|--|[-+*/%&|^]=|=(?!=))\s*([^;]*);",
        code)]
    if any(w != "-ENODEV" and not re.fullmatch(
            r"mtk_ccci_gate_providers\(.*\)", w) for w in writes) \
            or re.search(r"[(,]\s*int\s+ret\b|(?<!&)&\s*ret\b"
                         r"|\bret\s*(?:\+\+|--)", code):
        errs.append(f"{rel}: escritas em ret {writes} sem "
                    "procedencia -ENODEV/gate (bind possivel)")
    return errs


def _strip_comments(text):
    # Ciente de string: /* */ dentro de "..." e literal p/ o
    # dtc/compilador, nao comentario. Sem isso, um
    # foo="/*"; ccifdriver@10209000{status="okay";};
    # bar="*/"; sob /soc no rodin.dts era apagado pelo strip
    # regex e a reabertura real vencia o pin disabled com
    # PASS (medido lote-0405). String nao cruza linha.
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] not in '"\n':
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n) if j < n and text[j] == '"' else j
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return re.sub(r"(?m)^\s*#.*$", "", "".join(out))


def check_texts(txt):
    """txt: {rel: conteudo} -> lista de erros (vazia = PASS)."""
    errs = [f"missing file {rel}" for rel in (DTSI, RODIN)
            if rel not in txt]
    if errs:
        return errs
    # 1. nos disabled no dtsi e re-pinados no rodin.dts:
    # status exato unico e TODOS os overrides (um 2o okay
    # vence o merge do dtc atras do 1o disabled).
    dtsi = _strip_comments(txt[DTSI])
    rodin = _strip_comments(txt[RODIN])
    for label in NODES:
        m = re.search(rf"{label}:\s*{label}@[0-9a-f]+\s*"
                      rf"\{{(.*?)\n\}};", dtsi, re.S)
        if not m:
            errs.append(f"no {label} ausente no dtsi")
        elif re.findall(r'status\s*=\s*"([^"]*)"\s*;',
                        m.group(1)) != ["disabled"] or \
                re.search(r"/delete-(?:property|node)/",
                          m.group(1)):
            errs.append(f"{label}: status dtsi != [disabled] "
                        "ou /delete-*/ no corpo do no")
        overs = re.findall(rf"&{label}\s*\{{([^}}]*)\}}", rodin)
        if not overs:
            errs.append(f"&{label} override disabled ausente")
        for over in overs:
            if re.findall(r'status\s*=\s*"([^"]*)"\s*;',
                          over) != ["disabled"] or \
                    re.search(r"/delete-(?:property|node)/",
                              over):
                errs.append(f"&{label} override rodin.dts "
                            "status != [disabled] ou "
                            "/delete-*/ apaga o pin no dtc")
    # 2. phandle/override de qualquer no modem ou pool fora
    # do override disabled do rodin.dts: fragmento incluido
    # depois do pin venceria o merge (okay/clocks/mem-region)
    # sem nenhum checker modem ler o arquivo.
    for rel, text in txt.items():
        if rel == DTSI or not rel.endswith((".dts", ".dtsi")):
            continue
        code = _strip_comments(text)
        for label in NODES + ("dpmaif_resv_cache_mem",
                              "dpmaif_resv_nocache_mem"):
            for m in re.finditer(rf"&{label}\b([^{{;]*)", code):
                tail = m.group(1).strip()
                if rel == RODIN and tail == "" \
                        and label in NODES:
                    continue  # o proprio override disabled
                errs.append(f"{rel}: phandle &{label} fora do "
                            "pin disabled forca probe/ordem "
                            "sem provider medido")
    # 2b. reabertura por caminho de no (sem &label): o merge
    # do dtc funde ccifdriver@10209000 reaberto sob &soc (ou
    # duplicado no dtsi) no no canonico e o status posterior
    # vence o pin disabled. So a definicao unica no dtsi e
    # legitima; override &label { nao casa (lookbehind &).
    for rel, text in txt.items():
        if not rel.endswith((".dts", ".dtsi")):
            continue
        code = _strip_comments(text)
        for label in NODES:
            opens = re.findall(
                rf"(?<!&)\b{label}(?:@[0-9a-fA-F]+)?\s*\{{",
                code)
            if len(opens) > (1 if rel == DTSI else 0):
                errs.append(f"{rel}: no {label} reaberto/"
                            "duplicado por caminho fura o "
                            "pin disabled no merge do dtc")
    # 3. superficies de carga / config / driver
    for rel, text in txt.items():
        code = _strip_comments(text)
        if rel.startswith("arch/arm64/configs/"):
            for sym in CONFIG_ON.findall(code):
                errs.append(f"{rel}: {sym} sem driver/provider")
        if (LOAD_LIST.search(rel) or
                re.search(r"(?m)^\s*(insmod|modprobe)\b",
                          code)) and \
                LOAD_TOKEN.search(code):
            errs.append(f"{rel}: entrada de carga ccci_ccif "
                        "antes de provider medido")
        if SOFTDEP.search(code):
            errs.append(f"{rel}: softdep/alias ccci_ccif "
                        "furaria ordem canonica " +
                        "<".join(LOAD_ORDER))
        if rel == SKELETON:
            errs.extend(_skeleton_errs(rel, code))
        elif rel.endswith(".c") and DRIVER_COMPAT.search(code):
            errs.append(f"{rel}: driver mediatek,ccci_ccif "
                        "registrado sem clocks/power medidos")
        if rel.endswith(".c") and AUTOLOAD.search(code) and \
                DRIVER_COMPAT.search(code) and rel != SKELETON:
            errs.append(f"{rel}: modalias de autoload ccci_ccif "
                        "furaria ordem canonica")
    return errs


SCAN_DIRS = ("arch/arm64/boot/dts/mediatek", "arch/arm64/configs",
             "drivers/soc/mediatek", "drivers/misc/mediatek",
             "drivers/net", "scripts",
             "tests", "etc", "rootfs", "initramfs")
SCAN_SUFFIXES = (".dtsi", ".dts", ".config", ".conf", ".list",
                 ".c", ".py", ".sh")
SELF = ("check-rodin-ccci-ccif-load-order.py",
        "test_73_real_ccci_ccif_load_order.py")


def collect(root):
    txt = {}
    for rel in (DTSI, RODIN):
        p = root / rel
        if p.is_file():
            txt[rel] = p.read_text(errors="replace")
    for d in SCAN_DIRS:
        base = root / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.name in SELF:
                continue
            if p.suffix in SCAN_SUFFIXES or "defconfig" in p.name:
                txt[str(p.relative_to(root))] = \
                    p.read_text(errors="replace")
    return txt


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    errs = check_texts(collect(root))
    if errs:
        print("FAIL ccci-ccif-load-order: " + "; ".join(errs))
        return 1
    print("PASS ccci-ccif sem superficie de carga, nos disabled, "
          "ordem canonica " + "<".join(LOAD_ORDER) + " HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
