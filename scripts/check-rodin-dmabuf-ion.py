#!/usr/bin/env python3
# Fail closed: dma-buf heaps rodin (MT6899) -- NAO-FLASHABLE, HW=0.
#
# Estado real @5ba6784: rodin_defconfig e seed-off.config ligam
# UDMABUF=y, DMABUF_HEAPS=y e DMABUF_HEAPS_SYSTEM=m (heap system,
# /dev/dma_heap/system, caminho moderno pos-ION), com
# DMABUF_HEAPS_CMA e TEE_DMABUF_HEAPS pinados off (sem CMA: ver
# check-rodin-dma-cma-disabled.py; sem TEE provado). Nenhum checker
# pinava o lado ON: um drop silencioso de DMABUF_HEAPS_SYSTEM
# quebraria o heap system sem nenhum gate, e SYSTEM=m->y mudaria o
# layout de modulos fora do resolved-config-allowlist.
#
# ION legado nao existe mais no upstream (removido; substituido por
# dma-buf heaps) e nao ha nenhuma linha CONFIG_ION* na arvore:
# qualquer linha CONFIG_ION* em config completo ou fragmento e
# ressurreicao vendor/stale e FAIL, nunca skip.
#
# Regras, nos dois configs completos, exatamente 1x cada:
#   CONFIG_UDMABUF=y, CONFIG_DMABUF_HEAPS=y,
#   CONFIG_DMABUF_HEAPS_SYSTEM=m,
#   # CONFIG_DMABUF_HEAPS_CMA is not set,
#   # CONFIG_TEE_DMABUF_HEAPS is not set.
# Qualquer outro CONFIG_DMABUF_HEAPS_<X> sem pin off exato = FAIL
# (so o heap system existe; heap novo exige prova propria).
# Fragmentos: TODO arquivo sob configs/ e sob kernel/configs/
# (make <nome>.config mergeia kernel/configs/<nome>.config via
# merge_config.sh: fragmento la com ION/CMA passava invisivel),
# recursivo, qualquer nome/
# extensao -- fragmento evil.conf/sem extensao/.CONFIG e mergeavel
# igual e nao pode passar invisivel; symlink de diretorio idem):
# mencao a familia so com o mesmo valor exato acima;
# CONFIG_ION* em qualquer lugar = FAIL, inclusive token ION fora do
# prefixo (CONFIG_MTK_ION, CONFIG_VENDOR_ION_HEAP: ressurreicao
# vendor nao usa necessariamente o prefixo) e sufixo minusculo
# (simbolo Kconfig aceita [A-Za-z0-9_]). Heap extra
# (DMABUF_HEAPS_<X>/TEE_DMABUF_HEAPS_<X>) so passa com o pin off
# exato '# ... is not set': '=y # comentario', '=y#x', '="y"' e
# '# CONFIG_X=y' nao sao off (merge/kconfig leem o 1o char do
# valor; comentario com '=' nao credita pin). 'CONFIG_X is not
# set' sem '# ' tambem nao e off: kconfig descarta linha sem '#'
# e sem '=', e o merge so converte a forma com '#'; creditar 'n'
# a ela forjava pin off invisivel aos dois. Fronteira de linha
# exotica (CR solto/VT/FF/U+2028: splitlines separa, kconfig so
# le \n), BOM em inicio de linha e ultima linha sem \n (unset
# exige 'is not set\n') forjavam pin invisivel ao kconfig = FAIL.
# Idem whitespace de borda: strip() creditava pin indentado
# (' CONFIG_DMABUF_HEAPS_SYSTEM=m', kconfig/merge ancoram em
# ^CONFIG_ e ignoram) e off com espaco final ('is not set ',
# quebra o strcmp 'is not set\n'). Mencao a familia fora da
# forma canonica exata (espaco antes do '=', '#CONFIG_X',
# simbolo minusculo) tambem e FAIL, nunca skip.
# Arquivo ausente/vazio, pin ausente/duplicado/valor errado = FAIL.
#
# Usage: check-rodin-dmabuf-ion.py [--root <repo-root>]
import argparse
import re
import sys
from pathlib import Path

EXACT = {
    "UDMABUF": "y",
    "DMABUF_HEAPS": "y",
    "DMABUF_HEAPS_SYSTEM": "m",
    "DMABUF_HEAPS_CMA": "n",
    "TEE_DMABUF_HEAPS": "n",
}
FULL_CONFIGS = ("rodin_defconfig", "seed-off.config")
LINE = re.compile(r"^(?:# )?CONFIG_([A-Za-z0-9_]+)(?:=(.*)| is not set)$")
MENTION = re.compile(r"^(?:#\s*)?CONFIG_([A-Za-z0-9_]+)")
EXOTIC = re.compile(r"[\r\v\f\x1c-\x1e\x85\u2028\u2029]")


def value_of(line, m):
    """'n' so no pin off exato '# CONFIG_X is not set'; a mesma
    frase sem '# ' vira sentinela != 'n' (kconfig/merge ignoram
    a linha, logo nao credita off). '# CONFIG_X=v' vira '#v'
    (nunca credita pin nem off: e comentario)."""
    if m.group(2) is None:
        return "n" if line.strip().startswith("# ") \
            else "is-not-set-sem-hash"
    return "#" + m.group(2) if line.strip().startswith("#") else m.group(2)


def occurrences(text, sym):
    """All values for sym: 'n' for the exact off pin, else raw value."""
    vals = []
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if m and m.group(1) == sym:
            vals.append(value_of(line, m))
    return vals


def scan_shape(errors, name, text):
    """Pin que o splitlines credita mas o kconfig (fgets por \n,
    unset com strcmp 'is not set\n') nao le = FAIL."""
    if EXOTIC.search(text):
        errors.append(f"{name}: fronteira de linha exotica "
                      f"(so \\n separa linha no kconfig)")
    if text.startswith("\ufeff") or "\n\ufeff" in text:
        errors.append(f"{name}: BOM em inicio de linha "
                      f"(kconfig nao casa o pin apos o BOM)")
    if text and not text.endswith("\n"):
        errors.append(f"{name}: sem newline final (ultima linha "
                      f"invisivel ao kconfig)")
    for line in text.splitlines():
        stripped = line.strip()
        m = MENTION.match(stripped)
        if not m:
            continue
        sym, upper = m.group(1), m.group(1).upper()
        if not (upper in EXACT
                or upper.startswith(("DMABUF_HEAPS_",
                                     "TEE_DMABUF_HEAPS_"))
                or upper == "ION" or upper.startswith("ION_")
                or upper.endswith("_ION") or "_ION_" in upper):
            continue
        if line != stripped or not LINE.match(stripped) \
                or sym != upper:
            errors.append(
                f"{name}: CONFIG_{sym} fora da forma canonica "
                f"(whitespace de borda/malformado/minusculo nao "
                f"credita pin nem passa invisivel)")


def scan_family(errors, name, text):
    """ION legado e heaps extras: proibidos em qualquer config."""
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if not m:
            continue
        sym, val = m.group(1), value_of(line, m)
        upper = sym.upper()
        if (upper == "ION" or upper.startswith("ION_")
                or upper.endswith("_ION") or "_ION_" in upper):
            errors.append(
                f"{name}: CONFIG_{sym}={val} (ION legado removido do "
                f"upstream; heap moderno e DMABUF_HEAPS_SYSTEM)")
        if ((upper.startswith("DMABUF_HEAPS_")
                or upper.startswith("TEE_DMABUF_HEAPS_"))
                and upper not in EXACT and val != "n"):
            errors.append(
                f"{name}: CONFIG_{sym}={val} (heap extra sem prova; "
                f"so DMABUF_HEAPS_SYSTEM=m e pin off exato)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    cfg = Path(args.root) / "arch/arm64/configs"
    errors = []
    if not cfg.is_dir():
        print(f"FAIL dmabuf-ion: configs ausente: {cfg}")
        return 1
    for name in FULL_CONFIGS:
        path = cfg / name
        if not path.is_file() or not path.stat().st_size:
            errors.append(f"{name}: arquivo ausente/vazio")
            continue
        text = path.read_bytes().decode()  # sem traducao de newline: CR cru visivel
        scan_shape(errors, name, text)
        for sym, want in EXACT.items():
            vals = occurrences(text, sym)
            if vals != [want]:
                errors.append(
                    f"{name}: CONFIG_{sym} pin exato ausente/errado "
                    f"(esperado 1x ={want}, achado {vals})")
        scan_family(errors, name, text)
    full = {cfg / name for name in FULL_CONFIGS}
    frag_roots = [(cfg, "")]
    kcfg = Path(args.root) / "kernel/configs"
    if kcfg.exists() and not kcfg.is_dir():
        errors.append("kernel/configs: nao e diretorio "
                      "(caminho de merge ilegivel)")
    elif kcfg.is_dir():
        frag_roots.append((kcfg, "kernel/configs/"))
    fragments = []
    for base, prefix in frag_roots:
        for path in sorted(base.rglob("*")):
            if path.is_symlink() and path.is_dir():
                errors.append(
                    f"{prefix}{path.relative_to(base)}: symlink de "
                    f"diretorio nao varrido (fragmento invisivel)")
            elif path.is_file() and path not in full:
                fragments.append((path, prefix
                                  + str(path.relative_to(base))))
    for path, label in sorted(fragments, key=lambda t: t[1]):
        text = path.read_bytes().decode()  # sem traducao de newline: CR cru visivel
        scan_shape(errors, label, text)
        for sym, want in EXACT.items():
            vals = occurrences(text, sym)
            if vals and vals != [want]:
                errors.append(
                    f"{label}: CONFIG_{sym}={vals} "
                    f"(fragmento so pode repetir o pin ={want})")
        scan_family(errors, label, text)
    if errors:
        for e in errors:
            print(f"FAIL dmabuf-ion: {e}")
        return 1
    print("OK dmabuf-ion: UDMABUF=y DMABUF_HEAPS=y "
          "DMABUF_HEAPS_SYSTEM=m, CMA/TEE heaps off, zero ION legado "
          "(defconfig+seed+fragmentos+kernel/configs) "
          "NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
