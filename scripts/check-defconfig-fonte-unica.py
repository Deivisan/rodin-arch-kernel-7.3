#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate fonte-unica do rodin_defconfig (base pinada 5579580). HW=0.

LIMITE DECLARADO: isto NAO e o regen Kconfig real
(olddefconfig -> savedefconfig). Esse exige a arvore kernel completa
(13044 arquivos na base) + flex/bison, indisponiveis nesta lane
(so arquivos baixados via gh API, sem clone/build pesado). O header
do proprio defconfig diz o mesmo: seed, regerar na arvore pinada
(deivihome) antes de consolidar. Este gate prova o que e provavel
sem a arvore e que o regen pressupoe:

  1. rodin_defconfig sem simbolo duplicado (mesmo valor ou nao),
     sem conflito (=y/=m vs "# CONFIG_X is not set"), sem linha
     malformada e sem CONFIG_X=n literal (savedefconfig nunca emite).
  2. Idempotencia estrutural da forma canonica: parse -> serializa
     -> parse -> serializa; diff da 2a passagem vazio. (Ordem =
     ordem do arquivo; ordem Kconfig real so o regen prova.)
  3. Fragmentos rodin-73-*.config sao espelho: valor divergente do
     defconfig ou de outro fragmento = FAIL (merge order nunca
     decide). Simbolo so-no-fragmento: conjunto exato medido
     ONLY_FRAGMENT_BASELINE (3 simbolos/4 ocorrencias, todos n).
     Antes era so contado: typo/unknown so-no-fragmento
     (CONFIG_USBB=m, renomear espelho de dono unico p/ ...X,
     flip n->y do baseline) passava neste gate e no caca2 --
     kconfig descarta simbolo desconhecido em silencio e o
     espelho some sem finding. Proposta nova/consolidacao exige
     atualizar o baseline no mesmo commit (padrao BASELINE_DUP
     do caca2); troca mantendo a contagem tambem FAILa.
  4. Entrada vazia/truncada/malformada reprova (fail-closed):
     defconfig com menos de MIN_DEFCONFIG_SYMS simbolos ou sem a
     ancora CONFIG_ARCH_MEDIATEK=y, scan de fragmentos abaixo de
     MIN_FRAGMENTS, fragmento totalmente vazio (0 bytes/whitespace;
     so-comentario documentado, ex. hw-ccf-voter, e legitimo),
     valor fora de y/m/numero/"string fechada" e nao-UTF8: FAIL/ERRO
     claro, nunca PASS nem traceback. (Real medido: 2044
     simbolos, 55 fragmentos; os minimos sao piso anti-truncamento
     com margem, nao pin de contagem.)
  5. Parser unico (rodin_defconfig_parse.py, compartilhado com
     regen/check-regen): quase-not-set, valor fora da gramatica
     Kconfig e arquivo-fonte fora do canon em arch/arm64/configs/
     sao FAIL (antes passavam/invisiveis nos tres gates).

Sem DEBT/allowlist: qualquer finding = FAIL. Complementa
check-rodin-defconfig-roundtrip.py (que tem DEBT e atuacao perigosa).

Uso: check-defconfig-fonte-unica.py [--root <dir-com-arch/arm64/configs>]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rodin_defconfig_parse import parse, serialize, unknown_sources  # noqa: E402

CFG_DIR = "arch/arm64/configs"
DEFCONFIG = "rodin_defconfig"
MIN_DEFCONFIG_SYMS = 1000
MIN_FRAGMENTS = 10
ANCORA = ("CONFIG_ARCH_MEDIATEK", "y")
# (simbolo, valor, fragmento) so-no-fragmento medidos em ef920da:
# proposta nao consolidada conhecida, nada alem disso.
ONLY_FRAGMENT_BASELINE = frozenset({
    ("CONFIG_WLAN", "n",
     "rodin-73-connsys.config"),
    ("CONFIG_MTK_CCCI_MT6899", "n",
     "rodin-73-modem-ccci-skeleton.config"),
    ("CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH", "n",
     "rodin-73-display-touch.config"),
    ("CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH", "n",
     "rodin-73-touch-dual.config"),
})


def audit(root, only_fragment_baseline=ONLY_FRAGMENT_BASELINE):
    cfg = pathlib.Path(root) / CFG_DIR
    findings = unknown_sources(p.name for p in cfg.glob("*"))
    defc_path = cfg / DEFCONFIG
    entries = parse(defc_path.read_text(encoding="utf-8"),
                    DEFCONFIG, findings)
    defc = dict(entries)
    if len(entries) < MIN_DEFCONFIG_SYMS:
        findings.append(f"{DEFCONFIG} vazio/truncado: {len(entries)} "
                        f"simbolos < minimo {MIN_DEFCONFIG_SYMS}")
    if defc.get(ANCORA[0]) != ANCORA[1]:
        findings.append(f"{DEFCONFIG} sem ancora "
                        f"{ANCORA[0]}={ANCORA[1]} (truncado?)")

    # Idempotencia: 2a passagem parse->serializa tem diff vazio.
    canon1 = serialize(entries)
    findings2 = []
    canon2 = serialize(parse(canon1, "canonico", findings2))
    if canon1 != canon2 or findings2:
        findings.append("idempotencia: diff nao-vazio na 2a passagem "
                        f"({findings2 or 'serializacao divergiu'})")

    frag_owner, only_frag, only_occ = {}, [], set()
    frags = sorted(cfg.glob("rodin-73-*.config"))
    if len(frags) < MIN_FRAGMENTS:
        findings.append(f"scan de fragmentos vazio/truncado: "
                        f"{len(frags)} rodin-73-*.config < minimo "
                        f"{MIN_FRAGMENTS}")
    for frag in frags:
        frag_text = frag.read_text(encoding="utf-8")
        if not frag_text.strip():
            findings.append(f"{frag.name} vazio/truncado: "
                            f"0 bytes/whitespace")
        frag_entries = parse(frag_text, frag.name, findings)
        for sym, val in frag_entries:
            if sym in defc and defc[sym] != val:
                findings.append(f"{frag.name}: conflito {sym}={val} "
                                f"vs {DEFCONFIG} ={defc[sym]}")
            if sym in frag_owner and frag_owner[sym][1] != val:
                findings.append(f"{frag.name}: conflito {sym}={val} vs "
                                f"{frag_owner[sym][0]} ={frag_owner[sym][1]}")
            frag_owner.setdefault(sym, (frag.name, val))
            if sym not in defc:
                only_frag.append(f"{sym}@{frag.name}")
                only_occ.add((sym, val, frag.name))
    for sym, val, frag_name in sorted(only_occ
                                      - only_fragment_baseline):
        findings.append(
            f"{frag_name}: so-no-fragmento fora do baseline exato "
            f"{sym}={val} (typo/unknown que o kconfig descarta, "
            f"espelho renomeado ou flip de proposta; proposta "
            f"legitima atualiza ONLY_FRAGMENT_BASELINE no mesmo "
            f"commit)")
    for sym, val, frag_name in sorted(only_fragment_baseline
                                      - only_occ):
        findings.append(
            f"{frag_name}: so-no-fragmento do baseline sumiu "
            f"{sym}={val} (consolidou no defconfig ou apagou? "
            f"atualizar ONLY_FRAGMENT_BASELINE no mesmo commit)")
    stats = {"defconfig_syms": len(defc), "fragments": len(frags),
             "fragment_syms": len(frag_owner), "only_fragment": only_frag}
    return findings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".",
                    help="raiz com arch/arm64/configs (default: .)")
    args = ap.parse_args(argv)
    try:
        findings, stats = audit(args.root)
    except (OSError, UnicodeDecodeError) as e:
        print(f"ERRO IO/entrada ilegivel (nao-UTF8?): {e}",
              file=sys.stderr)
        return 2
    for f in findings:
        print(f"FAIL {f}")
    print(f"defconfig={stats['defconfig_syms']} simbolos, "
          f"fragmentos={stats['fragments']} "
          f"({stats['fragment_syms']} simbolos), "
          f"so-no-fragmento={len(stats['only_fragment'])} "
          f"{stats['only_fragment']}")
    print("PASS fonte-unica (sem regen Kconfig real: ver limite no "
          "docstring)" if not findings else
          f"FAIL fonte-unica: {len(findings)} finding(s)")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
