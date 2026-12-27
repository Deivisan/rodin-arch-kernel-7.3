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
  6. Inventario + fragmento orfao (lane45): saida deterministica
     fragmento -> nº simbolos -> referenciado por quem (nome
     explicito em scripts/ ou .github/workflows/, excluindo este
     gate e seu auto-teste; glob rodin-73-*.config NAO conta como referencia, senao
     nenhum fragmento seria orfao por construcao). Fragmento sem
     referencia explicita e fora de ORFAOS_ALLOWLIST = FAIL
     nomeando o fragmento. A allowlist so dispensa a orfandade:
     cada entrada e espelho integral medido (zero simbolo
     so-no-fragmento; divergencia segue FAIL pelo item 3) citado
     em docs/real/73-defconfig-fragmentos.md e/ou tests/; entrada
     obsoleta (fragmento sumiu, ganhou referencia ou ganhou
     simbolo so-no-fragmento) = FAIL p/ limpar no mesmo commit.
     Root parcial sem scripts/ nem .github/workflows/ (harness de
     mutante so com configs) nao avalia orfandade -- nao ha como
     provar referencia -- e declara orfaos_avaliados=False nas
     stats/saida; no repo real (CI) avalia sempre.

Sem DEBT: qualquer finding = FAIL (allowlist de orfaos acima e
validada, nao dispensa divergencia). Complementa
check-rodin-defconfig-roundtrip.py (que tem DEBT e atuacao perigosa).

Uso: check-defconfig-fonte-unica.py [--root <dir-com-arch/arm64/configs>]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import ast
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
# Fragmentos sem referencia explicita em scripts/|.github/workflows/
# medidos em 6244500 (lane45): todos espelho integral do defconfig
# (0 simbolo so-no-fragmento) e citados em
# docs/real/73-defconfig-fragmentos.md; motivo por fragmento abaixo.
# Nao e DEBT de divergencia: o gate revalida espelho integral e
# obsolescencia a cada run (ver item 6 do docstring).
ORFAOS_ALLOWLIST = {
    "rodin-73-alsa-ext.config":
        "espelho ALSA externo; tests/test_rodin_audio_ext_disabled.py",
    "rodin-73-apmixedsys.config":
        "espelho PLL apmixedsys; tests/test_apmixedsys_mt6899.py",
    "rodin-73-charger-onda5.config":
        "espelho charger onda5 fail-closed; so docs/fragmentos",
    "rodin-73-cpufreq-cooling.config":
        "espelho cpufreq/cooling; tests/test_cpufreq_cooling_gate.py",
    "rodin-73-fingerprint.config":
        "espelho fingerprint off; tests/test_check_fingerprint_disabled.py",
    "rodin-73-firmware.config":
        "espelho firmware-loader off; so docs/fragmentos",
    "rodin-73-gps-nmea.config":
        "espelho GPS NMEA; tests/test_rodin_connsys_nmea.py",
    "rodin-73-input-ext.config":
        "espelho input estrangeiro; checker por glob, so docs/fragmentos",
    "rodin-73-opp-cpufreq.config":
        "espelho OPP/cpufreq; lab/orch4-power + docs/fragmentos",
    "rodin-73-pcie-host.config":
        "espelho PCIe host; tests/test_pcie_host_mt6991.py",
    "rodin-73-pcie.config":
        "espelho PCIe; tests/test_73_real_pci_ext.py",
    "rodin-73-scpsys.config":
        "espelho scpsys; lab/orch4-power + docs/fragmentos",
    "rodin-73-sndcodec-ext.config":
        "espelho codec estrangeiro off; tests/test_73_real_sndcodec_ext.py",
}
REF_DIRS = ("scripts", ".github/workflows")
# Gate + auto-teste excluidos do scan de referencias: ambos citam os
# nomes dos fragmentos (allowlist/mutantes) e contariam como
# auto-referencia -- medido em 41c59fe (alsa-ext "referenciado" so
# pelo teste; mutante orfao idem). Referencia real em outro
# script/workflow continua contando.
SELF = frozenset({
    "scripts/check-defconfig-fonte-unica.py",
    "scripts/test_check_defconfig_fonte_unica.py",
})


def _code_text(rel, text):
    """Texto que conta como referencia: codigo, nao prosa.

    .py: strings de codigo via AST, sem docstrings (comentario nem
    entra no AST); .py ilegivel = sem credito. Demais (yml/sh):
    linhas que nao sao comentario. Antes o nome em comentario ou
    docstring de qualquer script contava como dono do fragmento:
    fragmento orfao + "# cita rodin-73-x.config" num checker
    qualquer passava sem allowlist justificada (mesmo furo que o
    censo-total rodada3 fechou p/ pins). Medido em 8afb8f1: regra
    estrita preserva o estado atual (13 orfaos allowlist seguem
    sem referencia; os 47 referenciados seguem referenciados).
    """
    if rel.endswith(".py"):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return ""
        docs = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef,
                                 ast.AsyncFunctionDef, ast.ClassDef)) \
                    and node.body and isinstance(node.body[0], ast.Expr) \
                    and isinstance(node.body[0].value, ast.Constant) \
                    and isinstance(node.body[0].value.value, str):
                docs.add(id(node.body[0].value))
        return "\n".join(n.value for n in ast.walk(tree)
                         if isinstance(n, ast.Constant)
                         and isinstance(n.value, str)
                         and id(n) not in docs)
    return "\n".join(line for line in text.splitlines()
                     if not line.lstrip().startswith("#"))


def _refs(root, frag_names, files):
    """{fragmento: [arquivos que citam o nome]} + avaliado?.

    files: dict relpath->texto (prova em memoria) ou None (disco).
    Gate + auto-teste excluidos (SELF): citam os orfaos/mutantes e
    contariam como auto-referencia.
    """
    if files is not None:
        ref_texts = {k: v for k, v in files.items()
                     if k not in SELF and any(
                         k.startswith(d + "/") for d in REF_DIRS)}
    else:
        ref_texts = {}
        for d in REF_DIRS:
            base = pathlib.Path(root) / d
            if not base.is_dir():
                continue
            for p in sorted(base.rglob("*")):
                if not p.is_file():
                    continue
                rel = p.relative_to(root).as_posix()
                if rel in SELF:
                    continue
                try:
                    ref_texts[rel] = p.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue  # binario/ilegivel nao referencia nome
    code = {k: _code_text(k, v) for k, v in ref_texts.items()}
    refs = {name: sorted(k for k, v in code.items()
                         if name in v)
            for name in frag_names}
    return refs, bool(ref_texts)


def audit(root, only_fragment_baseline=ONLY_FRAGMENT_BASELINE,
          _files=None):
    """_files: dict relpath->texto p/ provar em memoria (HEAD sem
    materializar a arvore); None = ler do disco em root."""
    cfg = pathlib.Path(root) / CFG_DIR
    if _files is not None:
        cfg_names = sorted(k[len(CFG_DIR) + 1:] for k in _files
                           if k.startswith(CFG_DIR + "/")
                           and "/" not in k[len(CFG_DIR) + 1:])
        read_cfg = lambda name: _files[f"{CFG_DIR}/{name}"]  # noqa: E731
    else:
        cfg_names = [p.name for p in cfg.glob("*")]
        read_cfg = lambda name: (cfg / name).read_text(  # noqa: E731
            encoding="utf-8")
    findings = unknown_sources(cfg_names)
    entries = parse(read_cfg(DEFCONFIG), DEFCONFIG, findings)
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
    frag_names = sorted(n for n in cfg_names
                        if n.startswith("rodin-73-")
                        and n.endswith(".config"))
    if len(frag_names) < MIN_FRAGMENTS:
        findings.append(f"scan de fragmentos vazio/truncado: "
                        f"{len(frag_names)} rodin-73-*.config < minimo "
                        f"{MIN_FRAGMENTS}")
    frag_syms, frag_only = {}, {}
    for frag_name in frag_names:
        frag_text = read_cfg(frag_name)
        if not frag_text.strip():
            findings.append(f"{frag_name} vazio/truncado: "
                            f"0 bytes/whitespace")
        frag_entries = parse(frag_text, frag_name, findings)
        frag_syms[frag_name] = len(frag_entries)
        frag_only[frag_name] = [s for s, _ in frag_entries
                                if s not in defc]
        for sym, val in frag_entries:
            if sym in defc and defc[sym] != val:
                findings.append(f"{frag_name}: conflito {sym}={val} "
                                f"vs {DEFCONFIG} ={defc[sym]}")
            if sym in frag_owner and frag_owner[sym][1] != val:
                findings.append(f"{frag_name}: conflito {sym}={val} vs "
                                f"{frag_owner[sym][0]} ={frag_owner[sym][1]}")
            frag_owner.setdefault(sym, (frag_name, val))
            if sym not in defc:
                only_frag.append(f"{sym}@{frag_name}")
                only_occ.add((sym, val, frag_name))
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

    # Inventario + orfaos (item 6).
    refs, orfaos_avaliados = _refs(root, frag_names, _files)
    inventario = [(name, frag_syms[name], refs[name])
                  for name in frag_names]
    if orfaos_avaliados:
        for name in frag_names:
            if refs[name]:
                if name in ORFAOS_ALLOWLIST:
                    findings.append(
                        f"{name}: allowlist de orfaos obsoleta "
                        f"(ganhou referencia em {refs[name]}; "
                        f"remover de ORFAOS_ALLOWLIST)")
            elif name not in ORFAOS_ALLOWLIST:
                findings.append(
                    f"{name}: fragmento orfao (nenhum script/"
                    f"workflow cita o nome e fora de "
                    f"ORFAOS_ALLOWLIST justificada)")
            elif frag_only[name]:
                findings.append(
                    f"{name}: allowlist de orfaos invalida "
                    f"(ganhou simbolo so-no-fragmento "
                    f"{frag_only[name]}; espelho integral era a "
                    f"justificativa)")
        for name in sorted(set(ORFAOS_ALLOWLIST) - set(frag_names)):
            findings.append(
                f"{name}: allowlist de orfaos obsoleta "
                f"(fragmento nao existe mais; remover de "
                f"ORFAOS_ALLOWLIST)")
    stats = {"defconfig_syms": len(defc), "fragments": len(frag_names),
             "fragment_syms": len(frag_owner),
             "only_fragment": only_frag, "inventario": inventario,
             "orfaos_avaliados": orfaos_avaliados}
    return findings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".",
                    help="raiz com arch/arm64/configs (default: .)")
    args = ap.parse_args(argv)
    try:
        findings, stats = audit(args.root)
    except (OSError, UnicodeDecodeError, KeyError) as e:
        print(f"ERRO IO/entrada ilegivel (nao-UTF8?): {e}",
              file=sys.stderr)
        return 2
    for f in findings:
        print(f"FAIL {f}")
    for name, nsyms, refs in stats["inventario"]:
        print(f"fragmento {name} simbolos={nsyms} "
              f"refs={','.join(refs) if refs else '-'}")
    print(f"defconfig={stats['defconfig_syms']} simbolos, "
          f"fragmentos={stats['fragments']} "
          f"({stats['fragment_syms']} simbolos), "
          f"so-no-fragmento={len(stats['only_fragment'])} "
          f"{stats['only_fragment']}, "
          f"orfaos_avaliados={stats['orfaos_avaliados']}")
    print("PASS fonte-unica (sem regen Kconfig real: ver limite no "
          "docstring)" if not findings else
          f"FAIL fonte-unica: {len(findings)} finding(s)")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
