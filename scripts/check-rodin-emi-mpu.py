#!/usr/bin/env python3
"""Gate fail-closed: EMI-MPU/devapc MT6899 x reserved-memory (7.3).

NAO-FLASHABLE, HW=0, somente leitura. Complementa
check-rodin-emi-busprot.py (steps SCPSYS/HFRPSYS + syscons EMI
nemi/semi disabled) e check-rodin-reserved-memory.py (pools):
nenhum dos dois cruza uma tabela de regioes MPU com os donos
reserved-memory, nem cobre o teto do CONFIG_MTK_DEVAPC.

Fatos na main (medidos, nao presumidos):
  - nao ha no/binding/driver EMI-MPU nem devapc na arvore overlay;
    os unicos nos EMI sao os syscons emi_nemicfg_ao@10270000 e
    emi_semicfg_ao@1030e000 (disabled, gate bus-prot);
  - reserved-memory (mt6899-rodin.dts) tem 5 filhos: 4 pools
    dinamicos disabled (mkp, dpmaif cache/nocache, ssmr CMA) e
    pmsg@6ec00000 fixo no-map sem compatible/status;
  - CONFIG_MTK_DEVAPC=m no rodin_defconfig e no seed-off.config
    (divida foreign-driver conhecida do roundtrip), sem no DTS
    para sondar. Teto fail-closed: nunca =y (probe em boot sem
    provider/binding provado) e nunca no devapc/emi-mpu.

Tabela de donos (label -> dono, janela permitida):
  mkp_mem               mkp        alloc 0x40000000/0x10000
  dpmaif_resv_cache_mem modem-ccci alloc 0x40000000/0xf0000000
  dpmaif_resv_nocache_mem modem-ccci alloc idem, no-map
  ssmr_cma_mem          cma-ssmr   sem alloc-range (dinamico puro)
  pmsg_mem              pmsg       fixo 0x6ec00000/0x410000 no-map

Regra: qualquer declaracao de regiao MPU (no compatible
*emi-mpu*/*devapc*/*memory-protection*, prop mediatek,mpu-regions
ou filho region@N com mediatek,mpu-owner) e validada contra a
tabela -- dono tem que ser label reserved-memory, faixa dentro da
janela do dono, tamanho <= pool, regioes sem sobreposicao entre
si -- E mesmo bem-formada reprova: sem provider/binding/driver
provados, regiao MPU declarada e claim sem dono de hardware.
Sobreposta ou sem dono reprova com o motivo especifico. No ou
label *emi-mpu*/*devapc*/*memory-protection* sem compatible
tambem reprova: declaracao do no ja e o claim, compatible
ausente nao o esconde do gate. /delete-node/ e /delete-property/
em qualquer DTS tambem reprovam: apagam no DT compilado o que o
texto auditado mostra (pmsg/status escapavam assim).

Exit 0 = pass, 1 = gate violado, 2 = entrada ruim.
"""
import argparse
import re
import sys
from pathlib import Path

# label -> (no, dono, janela (base,tamanho)|None, size pool, status)
OWNERS = {
    "mkp_mem": ("mkp-kernel-code-protection-memory", "mkp",
                (0x40000000, 0x10000), 0x10000, "disabled"),
    "dpmaif_resv_cache_mem": ("ccci-dpmaif-cache-memory", "modem-ccci",
                              (0x40000000, 0xF0000000), 0x190000,
                              "disabled"),
    "dpmaif_resv_nocache_mem": ("ccci-dpmaif-nocache-memory",
                                "modem-ccci",
                                (0x40000000, 0xF0000000), 0x50000,
                                "disabled"),
    "ssmr_cma_mem": ("ssmr-reserved-cma-memory", "cma-ssmr",
                     None, 0x10000000, "disabled"),
    "pmsg_mem": ("pmsg@6ec00000", "pmsg",
                 (0x6EC00000, 0x410000), 0x410000, None),
}
MPU_COMPAT = re.compile(r"emi-mpu|devapc|memory-protection", re.I)
# declaracao de no (nome ou label) do claim, com ou sem compatible:
# "devapc@10270000 {", "emi_mpu: protecao@0 {", "x-emi-mpu {"
MPU_NODE = re.compile(
    r"(?:(?P<label>[\w-]*(?:emi[_-]mpu|devapc|memory-protection)"
    r"[\w-]*)\s*:\s*[\w@-]+"
    r"|(?P<node>[\w-]*(?:emi-mpu|devapc|memory-protection)[\w-]*)"
    r"(?:@[0-9a-fA-F]+)?)\s*\{", re.I)


class BadInput(Exception):
    pass


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def balanced(text, start):
    """Corpo { ... } a partir de start (logo apos o '{')."""
    depth, i = 1, start
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return None if depth else text[start:i - 1]


def cells(prop):
    return [int(x, 0) for x in prop.split()]


def u64(v, i):
    return (v[i] << 32) | v[i + 1]


def prop_cells(body, name):
    m = re.search(rf"(?<![\w-]){name}\s*=\s*<([^>]*)>", body)
    return cells(m.group(1)) if m else None


def parse_reserved(rodin, errors, info):
    """Confere a tabela de donos contra o reserved-memory real."""
    m = re.search(r"reserved-memory\s*\{", rodin)
    if not m:
        raise BadInput("reserved-memory ausente em mt6899-rodin.dts")
    body = balanced(rodin, m.end())
    if body is None:
        raise BadInput("reserved-memory desbalanceado")
    children = {}
    for cm in re.finditer(r"(?:(\w+):\s*)?([\w@-]+)\s*\{([^{}]*)\};",
                          body):
        label, name, props = cm.groups()
        if name in children:
            errors.append(f"reserved-memory: filho duplicado {name}")
        children[name] = (label, props)
    want = {v[0] for v in OWNERS.values()}
    if set(children) != want:
        errors.append(f"reserved-memory filhos {sorted(children)} != "
                      f"tabela de donos {sorted(want)} (dono novo sem "
                      "linha na tabela MPU = sem dono)")
    for label, (name, owner, window, size, status) in OWNERS.items():
        if name not in children:
            continue
        got_label, props = children[name]
        if got_label != label:
            errors.append(f"{name}: label {got_label!r} != {label!r} "
                          "(owner phandle da tabela quebraria)")
        sts = re.findall(r'status\s*=\s*"([^"]*)"', props)
        if status is None:
            if sts:
                errors.append(f"{name}: status {sts} (pmsg fixo nao "
                              "tem status; disabled liberaria a faixa)")
        elif sts != [status]:
            errors.append(f"{name}: status {sts} != [{status!r}] "
                          "(pool do dono {owner} nao esta disabled)")
        if window and name == "pmsg@6ec00000":
            reg = prop_cells(props, "reg")
            got = (u64(reg, 0), u64(reg, 2)) if reg and len(reg) == 4 \
                else None
            if got != window:
                errors.append(f"pmsg reg {got} != janela do dono "
                              f"{window}")
            # prop exata, nao substring: "no-map-extra;" nao e no-map
            if not re.search(r"(?<![\w-])no-map\s*;", props):
                errors.append("pmsg sem no-map (faixa do dono exposta "
                              "ao page allocator)")
        elif window:
            alloc = prop_cells(props, "alloc-ranges")
            got = (u64(alloc, 0), u64(alloc, 2)) \
                if alloc and len(alloc) == 4 else None
            if got != window:
                errors.append(f"{name}: alloc-ranges {got} != janela "
                              f"do dono {owner} {window}")
        v = prop_cells(props, "size")
        if name != "pmsg@6ec00000" and (
                not v or len(v) != 2 or u64(v, 0) != size):
            errors.append(f"{name}: size != {size:#x} do dono {owner}")
        info.append(f"dono {label} ({owner}): janela="
                    f"{window and hex(window[0]) + '/' + hex(window[1])}"
                    f" size={size:#x} status={status}")
    return children


def parse_mpu_regions(dts_text, errors):
    """Regioes MPU declaradas em qualquer .dts/.dtsi/.dtso.

    Formato auditado (nenhum existe na main):
      region@N { reg = <0 base 0 size>;
                 mediatek,mpu-owner = <&label_reserved>; };
    Retorna [(arquivo, base, size, owner_label|None)].
    """
    regions = []
    reserved_seen = 0
    for fname, txt in sorted(dts_text.items()):
        # Merge do DTS escapa da 1a declaracao auditada em
        # parse_reserved: "&pmsg_mem { status = \"disabled\"; };",
        # "&mkp_mem { status = \"okay\"; };", "&{/reserved-memory/
        # pmsg@6ec00000} { ... }", "/delete-node/ &pmsg_mem;" e uma
        # 2a "reserved-memory { ... }" (pool novo sem dono) passavam
        # verdes reabrindo/apagando o dono fora da tabela. Fail-closed:
        # dono so existe na declaracao unica auditada.
        n_res = len(re.findall(r"(?<![\w-])reserved-memory\s*\{", txt))
        if n_res and reserved_seen + n_res > 1:
            errors.append(f"{fname}: reserved-memory redeclarado "
                          "(merge DTS com pool fora da tabela de "
                          "donos auditada)")
        reserved_seen += n_res
        # /delete-node/ nu dentro do pai ("/delete-node/
        # pmsg@6ec00000;" no reserved-memory) e /delete-property/
        # dentro do filho ("/delete-property/ status;" apos
        # status="disabled") apagam no DT compilado o que o texto
        # auditado mostra: pmsg some (faixa liberada) e pool
        # disabled volta a okay implicito, com PASS. O checker le
        # texto, nao o DT mesclado: qualquer delete-* torna o
        # auditado != compilado. Nenhum existe na arvore real.
        for dele in re.findall(r"/delete-(?:node|property)/", txt):
            errors.append(f"{fname}: {dele} (delete DTS apaga no/"
                          "prop auditado fora da tabela de donos; "
                          "texto auditado != DT compilado)")
        for label in OWNERS:
            if re.search(rf"&{label}\s*\{{", txt) or re.search(
                    rf"/delete-node/\s*&{label}\b", txt):
                errors.append(f"{fname}: override/delete-node "
                              f"&{label} reabre dono reserved-memory "
                              "fora da declaracao auditada (status/"
                              "reg/no-map escapariam da tabela)")
        if re.search(r"&\{/reserved-memory(?:/[^}]*)?\}\s*\{", txt) \
                or re.search(r"/delete-node/\s*&\{/reserved-memory",
                             txt):
            errors.append(f"{fname}: override/delete-node por path "
                          "&{/reserved-memory...} reabre dono fora "
                          "da declaracao auditada")
        for m in re.finditer(r"region@[0-9a-fA-F]+\s*\{", txt):
            body = balanced(txt, m.end()) or ""
            reg = prop_cells(body, "reg")
            if not reg or len(reg) != 4:
                errors.append(f"{fname}: region@ sem reg <0 base 0 "
                              "size> auditavel (fail-closed)")
                continue
            own = re.search(r"mediatek,mpu-owner\s*=\s*<&(\w+)>", body)
            regions.append((fname, u64(reg, 0), u64(reg, 2),
                            own.group(1) if own else None))
        if "mediatek,mpu-regions" in txt:
            errors.append(f"{fname}: mediatek,mpu-regions solta (tabela "
                          "MPU sem no/provider auditavel)")
        for comp in re.findall(r'compatible\s*=\s*([^;]*);', txt):
            for s in re.findall(r'"([^"]*)"', comp):
                if MPU_COMPAT.search(s):
                    errors.append(
                        f"{fname}: compatible {s!r} sem provider/"
                        "binding/driver EMI-MPU/devapc provado na "
                        "arvore (claim sem dono de hardware)")
        # no/label declarado sem compatible escapava de tudo acima:
        # "devapc@10270000 { status = \"okay\"; };" passava verde
        for m in MPU_NODE.finditer(txt):
            errors.append(
                f"{fname}: no {m.group('node') or m.group('label')!r} "
                "declarado sem "
                "provider/binding/driver EMI-MPU/devapc provado "
                "(claim sem dono de hardware, compatible ou nao)")
        for ref in re.findall(r"&(emi_mpu|devapc\w*)\s*\{", txt):
            errors.append(f"{fname}: override &{ref} sem no/provider "
                          "EMI-MPU provado")
        if re.search(r"/delete-node/\s*&?(emi_mpu|devapc)", txt):
            errors.append(f"{fname}: /delete-node/ emi-mpu/devapc "
                          "(remocao de gate)")
    return regions


def check_regions(regions, errors, info):
    for fname, base, size, owner in regions:
        tag = f"{fname}: regiao MPU {base:#x}/{size:#x}"
        if size == 0 or base + size >= 1 << 64:
            errors.append(f"{tag}: tamanho zero/overflow")
            continue
        if owner is None:
            errors.append(f"{tag}: sem dono (mediatek,mpu-owner "
                          "ausente; regiao orfa reprova)")
            continue
        if owner not in OWNERS:
            errors.append(f"{tag}: dono &{owner} nao e label "
                          "reserved-memory da tabela (sem dono)")
            continue
        _, dono, window, pool, _ = OWNERS[owner]
        if window is None:
            errors.append(f"{tag}: dono {owner} ({dono}) nao tem "
                          "alloc-range/fixo; faixa fixa inventada "
                          "sobre pool dinamico puro")
        elif not (window[0] <= base and
                  base + size <= window[0] + window[1]):
            errors.append(f"{tag}: fora da janela do dono {owner} "
                          f"({dono}) {window[0]:#x}/{window[1]:#x}")
        if size > pool:
            errors.append(f"{tag}: size > pool do dono {owner} "
                          f"({pool:#x})")
    for i, (fa, ba, sa, oa) in enumerate(regions):
        for fb, bb, sb, ob in regions[i + 1:]:
            if ba < bb + sb and bb < ba + sa:
                errors.append(
                    f"regioes MPU sobrepostas: {fa} {ba:#x}/{sa:#x} "
                    f"(dono {oa}) x {fb} {bb:#x}/{sb:#x} (dono {ob}) "
                    "-- sobreposicao reprova mesmo com donos validos")
    if regions:
        errors.append(f"{len(regions)} regiao(oes) MPU declarada(s) "
                      "sem provider/binding/driver provado: tabela "
                      "bem-formada nao habilita (fail-closed)")
    info.append(f"regioes MPU declaradas: {len(regions)} "
                f"(provadas: 0, provider: nenhum)")


def check_config(defconfig, seed_off, fragment, errors, info):
    for nome, txt in (("rodin_defconfig", defconfig),
                      ("seed-off.config", seed_off)):
        vals = re.findall(r"(?m)^CONFIG_MTK_DEVAPC=(\w+)$", txt)
        off = "# CONFIG_MTK_DEVAPC is not set" in txt
        if vals == ["y"]:
            errors.append(f"{nome}: CONFIG_MTK_DEVAPC=y (probe em "
                          "boot sem no/binding devapc provado)")
        elif vals not in (["m"], []) or (not vals and not off):
            errors.append(f"{nome}: CONFIG_MTK_DEVAPC {vals} fora do "
                          "teto conhecido (=m foreign-driver ou off; "
                          "mudanca exige provider provado)")
        info.append(f"{nome}: MTK_DEVAPC={vals or 'off'}")
    if fragment is None:
        errors.append("arch/arm64/configs/rodin-73-emi-mpu.config "
                      "ausente (pin do teto DEVAPC/EMI-MPU)")
    elif re.findall(r"(?m)^CONFIG_MTK_DEVAPC=(\w+)$",
                    fragment) != ["m"]:
        # pin unico =m: "=m" seguido de "=y" passava no search antigo
        # e o loop abaixo isenta MTK_DEVAPC
        errors.append("rodin-73-emi-mpu.config sem pin unico "
                      "CONFIG_MTK_DEVAPC=m (espelho do teto; =y, "
                      "duplicado ou ausente quebra o espelho)")
    for nome, txt in (("rodin_defconfig", defconfig),
                      ("seed-off.config", seed_off),
                      ("fragmento", fragment or "")):
        for sym in re.findall(r"(?m)^CONFIG_(\w*(?:EMI_MPU|DEVAPC)\w*)"
                              r"=[ym]$", txt):
            if sym != "MTK_DEVAPC":
                errors.append(f"{nome}: CONFIG_{sym} ligado sem "
                              "provider EMI-MPU provado")


def audit(dts_text, defconfig, seed_off, fragment):
    """Puro/testavel: textos -> (errors, info)."""
    errors, info = [], []
    if "mt6899-rodin.dts" not in dts_text:
        raise BadInput("mt6899-rodin.dts ausente")
    parse_reserved(dts_text["mt6899-rodin.dts"], errors, info)
    regions = parse_mpu_regions(dts_text, errors)
    check_regions(regions, errors, info)
    check_config(defconfig, seed_off, fragment, errors, info)
    return errors, info


def read(root, rel, required=True):
    p = root / rel
    if not p.is_file():
        if required:
            raise BadInput(f"missing: {rel}")
        return None
    return p.read_text(encoding="utf-8", errors="strict")


def check(root):
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    if not dts_dir.is_dir():
        raise BadInput(f"missing: {dts_dir}")
    dts_text = {f.name: strip_comments(
        f.read_text(encoding="utf-8", errors="strict"))
        for f in sorted(dts_dir.glob("*.dts*"))}
    return audit(
        dts_text,
        read(root, "arch/arm64/configs/rodin_defconfig"),
        read(root, "arch/arm64/configs/seed-off.config"),
        read(root, "arch/arm64/configs/rodin-73-emi-mpu.config",
             required=False))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".", help="repo root (cwd)")
    args = ap.parse_args(argv)
    try:
        errors, info = check(Path(args.root))
    except BadInput as e:
        print(f"BAD-INPUT: {e}")
        return 2
    for line in info:
        print(f"INFO {line}")
    for e in errors:
        print(f"FAIL {e}")
    print("PASS emi-mpu gate (fail-closed, 0 regioes provadas)"
          if not errors else
          f"FAIL emi-mpu gate: {len(errors)} violacao(oes)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
