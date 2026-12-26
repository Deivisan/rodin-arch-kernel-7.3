#!/usr/bin/env python3
"""Fail-closed checker da serie patches/rodin (7.3 rodin MT6899).

NAO-FLASHABLE, HW=0. So leitura: nunca aplica patch (sem git am/apply),
nunca toca DTS. Exit 0 so se tudo consistente; qualquer duvida = exit 1.

Uso:
  check_series.py --patches-dir DIR [--series F] [--sha256sums F]
                  [--map renumber-map.tsv] [--acknowledge-proposto-gate]

Sem --map: series/SHA256SUMS/disco tem que ser o mesmo conjunto.
Com --map (old<TAB>new por linha): renomeacao virtual sobre o disco;
series/SHA propostos sao derivados e conferidos contra o conteudo real.
Blockers de conteudo (sempre): gt9916r of_match duplicado na serie,
scpsys sem mt6899-pm-domains.h no patch, Subject [PATCH n/m] stale.
Enable PROPOSTO 0113-0122 na serie: FAIL salvo --acknowledge-proposto-gate
(reconhecer != aplicar; aplicar exige gate B1-B7 + OK do Deivison).
"""
import argparse, hashlib, re, sys
from pathlib import Path

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--patches-dir", required=True)
    ap.add_argument("--series"); ap.add_argument("--sha256sums")
    ap.add_argument("--map", dest="mapfile")
    ap.add_argument("--acknowledge-proposto-gate", action="store_true")
    a = ap.parse_args()
    d = Path(a.patches_dir); errs = []
    if not d.is_dir(): print(f"FAIL NO_DIR {d}"); return 1
    disk = sorted(p.name for p in d.glob("*.patch"))
    if not disk: print("FAIL EMPTY"); return 1

    rename = {}
    if a.mapfile:
        for ln in Path(a.mapfile).read_text().splitlines():
            if not ln.strip() or ln.startswith("#"): continue
            parts = ln.split("\t")
            if len(parts) < 2: errs.append(f"MAP_BAD_LINE {ln!r}"); continue
            rename[parts[0]] = parts[1]
        for old in rename:
            if old not in disk: errs.append(f"MAP_OLD_MISSING {old}")
    # nome efetivo -> arquivo real
    eff = {}
    for name in disk:
        new = rename.get(name, name)
        if new in eff: errs.append(f"DUP_EFFECTIVE {new} <- {eff[new]} + {name}")
        eff[new] = name
    names = sorted(eff)

    # prefixos unicos e contiguos 0001..N
    nums = []
    for n in names:
        m = re.match(r"^(\d{4})-", n)
        if not m: errs.append(f"BAD_PREFIX {n}"); continue
        nums.append(int(m.group(1)))
    if len(nums) != len(set(nums)):
        dup = sorted({x for x in nums if nums.count(x) > 1})
        errs.append(f"DUP_PREFIX {['%04d' % x for x in dup]}")
    if sorted(nums) != list(range(1, len(nums) + 1)):
        errs.append(f"NONCONTIGUOUS max={max(nums) if nums else 0} count={len(nums)}")

    # series
    series_path = Path(a.series) if a.series else d / "series"
    if a.mapfile and not a.series:
        series = names  # proposta derivada do mapa
    elif series_path.is_file():
        series = [l.strip() for l in series_path.read_text().splitlines() if l.strip()]
    else:
        errs.append(f"NO_SERIES {series_path}"); series = []
    for n in names:
        if n not in series: errs.append(f"ORPHAN_NOT_IN_SERIES {n}")
    for n in series:
        if n not in eff: errs.append(f"SERIES_MISSING_ON_DISK {n}")
    if series != sorted(series): errs.append("SERIES_NOT_SORTED")

    # SHA256SUMS
    sha_path = Path(a.sha256sums) if a.sha256sums else d / "SHA256SUMS"
    if a.mapfile and not a.sha256sums:
        sums = {n: sha(d / eff[n]) for n in names}
    elif sha_path.is_file():
        sums = {}
        for ln in sha_path.read_text().splitlines():
            if not ln.strip(): continue
            m = re.match(r"^([0-9a-f]{64})  (.+)$", ln)
            if not m: errs.append(f"SHA_BAD_LINE {ln!r}"); continue
            sums[m.group(2)] = m.group(1)
    else:
        errs.append(f"NO_SHA256SUMS {sha_path}"); sums = {}
    for n in names:
        if n not in sums: errs.append(f"SHA_MISSING {n}")
        elif sums[n] != sha(d / eff[n]): errs.append(f"SHA_MISMATCH {n}")
    for n in sums:
        if n not in eff: errs.append(f"SHA_EXTRA {n}")

    # blockers de conteudo sobre a serie efetiva
    gt9916r_of = []
    scpsys_header_seen = False
    for n in names:
        txt = (d / eff[n]).read_text(errors="replace")
        if re.search(r'^\+\s*\{ \.compatible = "goodix,gt9916r"', txt, re.M):
            gt9916r_of.append(n)
        if "diff --git a/drivers/pmdomain/mediatek/mt6899-pm-domains.h" in txt:
            scpsys_header_seen = True
        elif "mt6899-pm-domains.h" in txt and not scpsys_header_seen:
            errs.append(f"SCPSYS_HEADER_NOT_IN_PATCH {n} "
                        "(inclui mt6899-pm-domains.h mas nenhum patch "
                        "anterior da serie o adiciona; nao compila)")
        # numerador tem que bater com o prefixo; denominador e o tamanho
        # historico do lote (86/102/104/112/118/122/124), nao o total
        m = re.search(r"^Subject: \[PATCH (\d+)/(\d+)\]", txt, re.M)
        if m and int(m.group(1)) != int(n[:4]):
            errs.append(f"SUBJECT_NUMBER_STALE {n} subject={m.group(1)}/{m.group(2)} "
                        f"prefixo={int(n[:4])}")
        if re.search(r"^From 0{40} ", txt, re.M):
            errs.append(f"ZERO_FROM_HASH {n} (format-patch nao regenerado)")
    if len(gt9916r_of) > 1:
        errs.append(f"DUP_GT9916R_OF_MATCH {gt9916r_of} "
                    "(0020 ja registra; regenerar o novo sem esse hunk)")

    # ordem de dependencia: storm guard antes do fix de oscilacao
    idx = {n: i for i, n in enumerate(series)}
    guard = [n for n in names if "IRQ-storm-guard" in n]
    fix = [n for n in names if "storm-guard-oscillation" in n]
    if guard and fix and idx.get(fix[0], 0) < idx.get(guard[0], 0):
        errs.append("ORDER_STORM_FIX_BEFORE_GUARD")

    # gate enable PROPOSTO: reconhecer nao e aplicar
    proposto = [n for n in series if 113 <= int(n[:4]) <= 122 and "PROPOSTO" in n]
    if proposto and not a.acknowledge_proposto_gate:
        errs.append(f"ENABLE_PROPOSTO_GATE {len(proposto)} patches 0113-0122 na serie; "
                    "NAO aplicar sem gate B1-B7 + OK Deivison "
                    "(--acknowledge-proposto-gate so reconhece)")

    if errs:
        for e in errs: print("FAIL", e)
        print(f"RESULT FAIL {len(errs)} erro(s), {len(names)} patches efetivos")
        return 1
    print(f"RESULT PASS {len(names)} patches, series==disco==SHA256SUMS, "
          f"prefixos 0001-{len(names):04d} contiguos, nada aplicado")
    return 0

if __name__ == "__main__":
    sys.exit(main())
