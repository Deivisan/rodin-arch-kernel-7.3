#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate dependencias Kconfig x rodin_defconfig (base 134af0a). HW=0.

O overlay nao contem a arvore upstream: so os fragmentos Kconfig
locais (drivers/**/Kconfig*, sound/**/Kconfig*; medido em 134af0a:
30 arquivos, 35 simbolos definidos) e o rodin_defconfig (2070
entradas, 599 y/m). Sem a arvore completa nao da para provar que
um CONFIG upstream existe; o kconfig, porem, descarta em silencio
pin/depends/select de simbolo desconhecido, entao o que este gate
prova, fail-closed, e a coerencia do que e local:

  1. Todo CONFIG_*=y/m do defconfig no namespace local
     (MT6899/RODIN/MT6363/MT6375/AW21024/FT3683G/GT9916R) e
     definido em algum Kconfig local. Pin local sem definicao =
     typo/simbolo renomeado descartado em silencio pelo kconfig.
     (Medido: 6 y/m locais, todos definidos.)
  2. Toda referencia depends/select/imply, bloco if/endif,
     default/def_bool/def_tristate/range (valor e condicao) e o
     "if" de prompt/tipo/visible nos Kconfigs locais resolve para
     simbolo
     definido localmente ou para UPSTREAM_REFS, conjunto exato
     medido das 28 referencias upstream atuais (lote B: +
     DRM_PANFROST/PHY_MTK_XSPHY/USB_DWC3 como exclusao !X e
     USB_MTU3/USB_XHCI_MTK positivos; Panthor nunca Panfrost,
     o !DRM_PANFROST do skeleton GPU e intencional). Referencia nova
     fora do conjunto (typo de upstream ou simbolo local
     renomeado) = FAIL; entrada obsoleta do conjunto (nao mais
     referenciada ou agora definida localmente) = FAIL para limpar
     no mesmo commit. Isto nao prova existencia upstream; prova
     que nenhuma referencia nova entra sem revisao consciente.
  3. Simbolo local definido e ausente do defconfig: conjunto exato
     ABSENT_BASELINE (3 medidos, todos default n/COMPILE_TEST).
     Novo ausente (default decide sem pin) ou baseline obsoleto
     (ganhou pin) = FAIL para atualizar no mesmo commit.
  4. Coerencia de valor: simbolo local =y/m cujo "depends on" tem
     conjuncto nu (A && B) explicitamente "is not set" no
     defconfig = pin morto, FAIL. Idem select de alvo
     explicitamente "is not set" (select forca, pin nega).
     Ausencia no defconfig nao e "n" (ARM64/OF/select-only nao
     aparecem no savedefconfig) e nao reprova; expressao com
     ||/parenteses nao e avaliada (limite declarado).
  5. CONFIG duplicado com valores conflitantes no defconfig =
     FAIL (precondicao da avaliacao acima; duplicata identica e
     do check-defconfig-fonte-unica.py, aqui so contada).

Adjacente, nao repetido: fonte-unica (duplicata/espelho de
fragmentos), caca2/censo-total (censo de pins) e os checkers por
driver (string de depends pinada) nao cruzam definicao local x
referencia x pin. Texto de help nao e parseado como diretiva;
constante tristate (depends on m) nao e simbolo. Identificador e
case-sensitive (simbolo Kconfig e): typo de caixa (Of por OF),
simbolo de 1 caractere, minuscula e iniciado por digito
(64BIT) sao referencia e reprovam se nao resolverem; literal
hex (0x...) nao e simbolo; pin local com caixa trocada idem
(item 1).

Uso: check-rodin-defconfig-deps.py [--root DIR] [--self-test]
Exit: 0 PASS, 1 FAIL, 2 uso/IO. Sem flip de CONFIG: so leitura.
"""
import argparse
import pathlib
import re
import sys

LOCAL_NS = re.compile(r"MT6899|RODIN|MT6363|MT6375|AW21024|"
                      r"FT3683G|GT9916R", re.IGNORECASE)
# Referencias upstream exatas medidas em 134af0a (item 2).
UPSTREAM_REFS = frozenset({
    "ARCH_MEDIATEK", "ARM64", "COMMON_CLK_MEDIATEK",
    "COMMON_CLK_MEDIATEK_FHCTL", "COMPILE_TEST", "DRM_MEDIATEK",
    "DRM_PANFROST", "GENERIC_PHY", "GENERIC_PHY_MIPI_DPHY",
    "I2C", "IIO", "LEDS_CLASS", "MEDIA_PLATFORM_SUPPORT", "NFC",
    "OF", "PHY_MTK_XSPHY", "POWER_SUPPLY", "REGMAP_I2C",
    "REGMAP_MMIO", "REMOTEPROC", "SND_SOC", "SPI", "SPMI",
    "THERMAL_OF", "USB_DWC3", "USB_MTU3", "USB_XHCI_MTK",
    "VIDEO_DEV",
})
# Definidos localmente sem pin no defconfig em 134af0a (item 3).
ABSENT_BASELINE = frozenset({
    "MTK_CCCI_MT6899", "RODIN_CAMERA",
    # lote B: default n + depends IIO (IIO off no defconfig);
    # sem pin consciente, sensorhub-gate reprova qualquer =y/m.
    "RODIN_MT6899_SENSORHUB",
})
# Pisos anti-truncamento (real: 30/35/2070/602), nao pin de contagem.
MIN_KCONFIG_FILES = 20
MIN_DEFINED = 30
MIN_DEFCONFIG_ENTRIES = 1500
MIN_YM = 500

DEF_RE = re.compile(r"^(?:menu)?config\s+([A-Za-z0-9_]+)\s*$")
REF_RE = re.compile(r"^(depends on|select|imply)\s+(.+)$")
VALUE_RE = re.compile(
    r"^(default|def_bool|def_tristate|range)\s+(.+)$")
IFBLOCK_RE = re.compile(r"^if\s+(.+)$")
IF_RE = re.compile(
    r"^(?:visible|prompt|bool|tristate|int|hex|string)\b"
    r".*?\bif\s+(.+)$")
SYM_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"(?:[A-Za-z_][A-Za-z0-9_]*|[0-9]+[A-Za-z_][A-Za-z0-9_]*)")
SET_RE = re.compile(r"^CONFIG_([A-Za-z0-9_]+)=(.+)$")
UNSET_RE = re.compile(r"^# CONFIG_([A-Za-z0-9_]+) is not set$")


def _expr_syms(expr):
    expr = re.sub(r'"[^"]*"', "", expr)
    expr = re.sub(r"\$\([^)]*\)", "", expr)
    return [s for s in SYM_RE.findall(expr)
            if s not in ("y", "m", "n", "if")
            and not re.fullmatch(r"0[xX][0-9a-fA-F]+", s)]


def parse_kconfig(text, label):
    """Retorna (definidos, refs). refs: (label, linha, tipo, sym,
    dono, expr). Bloco help nao vira diretiva."""
    defined, refs = [], []
    owner, help_indent = None, None
    lines = text.replace("\\\n", " ").splitlines()
    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip())
        if help_indent is not None:
            if not stripped or indent > help_indent:
                continue
            help_indent = None
        if not stripped or stripped.startswith("#"):
            continue
        if stripped in ("help", "---help---"):
            help_indent = indent
            continue
        m = DEF_RE.match(stripped)
        if m:
            owner = m.group(1)
            defined.append(owner)
            continue
        if re.match(r"(menu|endmenu|choice|endchoice|comment|"
                    r"endif)\b", stripped):
            owner = None
            continue
        m = REF_RE.match(stripped) or VALUE_RE.match(stripped)
        if m:
            kind, expr = m.groups()
            for sym in _expr_syms(expr):
                refs.append((label, lineno, kind, sym, owner, expr))
            continue
        m = IFBLOCK_RE.match(stripped)
        if m:
            for sym in _expr_syms(m.group(1)):
                refs.append((label, lineno, "if", sym, None,
                             m.group(1)))
            owner = None
            continue
        m = IF_RE.match(stripped)
        if m:
            for sym in _expr_syms(m.group(1)):
                refs.append((label, lineno, "if", sym, owner,
                             m.group(1)))
    return defined, refs


def parse_defconfig(text):
    """Retorna (valores, entradas, conflitos, duplicatas_iguais)."""
    values, entries, conflicts, same_dup = {}, 0, [], 0
    for lineno, line in enumerate(text.splitlines(), 1):
        m, u = SET_RE.match(line), UNSET_RE.match(line)
        if m:
            sym, val = m.groups()
        elif u:
            sym, val = u.group(1), "n"
        else:
            continue
        entries += 1
        if sym in values:
            if values[sym] != val:
                conflicts.append(
                    f"rodin_defconfig:{lineno}: CONFIG_{sym} "
                    f"duplicado conflitante {values[sym]} vs {val}")
            else:
                same_dup += 1
        else:
            values[sym] = val
    return values, entries, conflicts, same_dup


def check(defconfig_text, kconfigs, upstream=UPSTREAM_REFS,
          absent_baseline=ABSENT_BASELINE, floors=True):
    """kconfigs: {path: texto}. Retorna (findings, stats)."""
    findings = []
    defined, all_refs = {}, []
    for path in sorted(kconfigs):
        defs, refs = parse_kconfig(kconfigs[path], path)
        for sym in defs:
            defined.setdefault(sym, []).append(path)
        all_refs.extend(refs)
    values, entries, conflicts, same_dup = parse_defconfig(
        defconfig_text)
    findings.extend(conflicts)
    ym = {s: v for s, v in values.items() if v in ("y", "m")}

    if floors:
        if len(kconfigs) < MIN_KCONFIG_FILES:
            findings.append(
                f"scan Kconfig truncado: {len(kconfigs)} arquivos "
                f"< {MIN_KCONFIG_FILES}")
        if len(defined) < MIN_DEFINED:
            findings.append(
                f"simbolos definidos {len(defined)} < {MIN_DEFINED}")
        if entries < MIN_DEFCONFIG_ENTRIES or len(ym) < MIN_YM:
            findings.append(
                f"defconfig truncado: {entries} entradas/"
                f"{len(ym)} y-m (min {MIN_DEFCONFIG_ENTRIES}/"
                f"{MIN_YM})")
        if values.get("ARCH_MEDIATEK") != "y":
            findings.append("ancora CONFIG_ARCH_MEDIATEK=y ausente")

    # 1. pin y/m local sem definicao local.
    local_ym = sorted(s for s in ym if LOCAL_NS.search(s))
    for sym in local_ym:
        if sym not in defined:
            findings.append(
                f"CONFIG_{sym}={ym[sym]} sem definicao em Kconfig "
                f"local (kconfig descarta o pin em silencio)")

    # 2. referencias depends/select/imply/if.
    referenced = set()
    for label, lineno, kind, sym, owner, expr in all_refs:
        referenced.add(sym)
        if sym not in defined and sym not in upstream:
            findings.append(
                f"{label}:{lineno}: {kind} {sym} (dono {owner}) "
                f"nao definido localmente nem em UPSTREAM_REFS")
    for sym in sorted(upstream):
        if sym in defined:
            findings.append(
                f"UPSTREAM_REFS obsoleto: {sym} agora definido "
                f"localmente em {defined[sym]}")
        elif sym not in referenced:
            findings.append(
                f"UPSTREAM_REFS obsoleto: {sym} nao mais "
                f"referenciado")

    # 3. definido local ausente do defconfig: conjunto exato.
    absent = {s for s in defined if s not in values}
    for sym in sorted(absent - absent_baseline):
        findings.append(
            f"{sym} definido em {defined[sym]} sem pin no "
            f"defconfig e fora de ABSENT_BASELINE")
    for sym in sorted(absent_baseline - absent):
        findings.append(
            f"ABSENT_BASELINE obsoleto: {sym} ganhou pin ou "
            f"sumiu do Kconfig local")

    # 4. coerencia de valor p/ simbolo local ligado.
    for label, lineno, kind, sym, owner, expr in all_refs:
        if owner not in ym:
            continue
        if kind == "depends on" and "(" not in expr:
            conjuncts = [c.strip() for c in expr.split("&&")]
            if sym in conjuncts and values.get(sym) == "n":
                findings.append(
                    f"{label}:{lineno}: CONFIG_{owner}={ym[owner]} "
                    f"mas depends on {sym} esta 'is not set' "
                    f"(pin morto)")
        if kind == "select":
            target = _expr_syms(expr)
            if target and sym == target[0] \
                    and values.get(sym) == "n":
                findings.append(
                    f"{label}:{lineno}: CONFIG_{owner}={ym[owner]} "
                    f"select {sym} mas ele esta 'is not set'")

    stats = {
        "kconfig_files": len(kconfigs), "defined": len(defined),
        "refs": len(all_refs), "upstream_refs": len(referenced
                                                     & upstream),
        "defconfig_entries": entries, "ym": len(ym),
        "local_ym": len(local_ym), "same_dup": same_dup,
        "absent_baseline": len(absent),
    }
    return findings, stats


def load_root(root):
    kconfigs = {}
    for sub in ("drivers", "sound"):
        base = root / sub
        if not base.is_dir():
            raise OSError(f"{base} inexistente")
        for path in sorted(base.rglob("Kconfig*")):
            if path.is_file():
                kconfigs[str(path.relative_to(root))] = \
                    path.read_text(encoding="utf-8")
    defconfig = root / "arch/arm64/configs/rodin_defconfig"
    return defconfig.read_text(encoding="utf-8"), kconfigs


def self_test():
    dc = ("CONFIG_ARCH_MEDIATEK=y\nCONFIG_FOO_MT6899=y\n"
          "CONFIG_QUX_MT6899=m\nCONFIG_BAR=y\n")
    kc = {"drivers/x/Kconfig.foo":
          "config FOO_MT6899\n\ttristate \"foo\"\n"
          "\tdepends on BAR && OF\n\tselect BAZ\n"
          "\tdefault y if BAR\n\thelp\n"
          "\t  select FAKE_TYPO dentro do help nao e diretiva\n"
          "if BAR\nendif\n"
          "config QUX_MT6899\n\ttristate \"qux\"\n"
          "\tdepends on m && SPI\n"}
    up = frozenset({"BAR", "BAZ", "OF", "SPI"})
    cases = [
        ("base+help+depends-m", dc, kc, up, frozenset(), True),
        ("ref-typo", dc, {k: v.replace("OF", "OFX")
                           for k, v in kc.items()}, up,
         frozenset(), False),
        ("pin-local-sem-def", dc + "CONFIG_NEW_MT6899=y\n", kc,
         up, frozenset(), False),
        ("dup-conflitante", dc + "# CONFIG_BAR is not set\n", kc,
         up, frozenset(), False),
        ("depends-conjuncto-n",
         dc.replace("CONFIG_BAR=y", "# CONFIG_BAR is not set"),
         kc, up, frozenset(), False),
        ("select-alvo-n", dc + "# CONFIG_BAZ is not set\n", kc,
         up, frozenset(), False),
        ("upstream-obsoleto", dc, kc, up | {"UNUSED_UP"},
         frozenset(), False),
        ("ausente-fora-baseline", dc,
         {k: v + "config ORPHAN_MT6899\n\tbool \"o\"\n"
          for k, v in kc.items()}, up, frozenset(), False),
        ("baseline-obsoleto", dc, kc, up,
         frozenset({"FOO_MT6899"}), False),
        ("ref-caixa-typo", dc, {k: v.replace("OF", "Of")
                                 for k, v in kc.items()},
         up - {"OF"}, frozenset(), False),
        ("ref-1char", dc, {k: v.replace("SPI", "X")
                            for k, v in kc.items()},
         up - {"SPI"}, frozenset(), False),
        ("if-block-typo", dc,
         {k: v + "if TYPO_XYZ\nendif\n" for k, v in kc.items()},
         up, frozenset(), False),
        ("default-simbolo-typo", dc,
         {k: v + "\tdefault TYPO_XYZ\n" for k, v in kc.items()},
         up, frozenset(), False),
        ("def-bool-typo", dc,
         {k: v + "\tdef_bool TYPO_XYZ\n" for k, v in kc.items()},
         up, frozenset(), False),
        ("range-if-typo", dc,
         {k: v + "\trange 1 10 if TYPO_XYZ\n"
          for k, v in kc.items()}, up, frozenset(), False),
        ("pin-local-caixa-typo", dc + "CONFIG_rodin_tmp=y\n", kc,
         up, frozenset(), False),
        ("ref-digito-ok", dc,
         {k: v.replace("SPI", "64BIT") for k, v in kc.items()},
         (up - {"SPI"}) | {"64BIT"}, frozenset(), True),
        ("ref-digito-typo", dc,
         {k: v.replace("SPI", "64BTI") for k, v in kc.items()},
         up - {"SPI"}, frozenset(), False),
        ("default-hex-nao-simbolo", dc,
         {k: v + "\tdefault 0x28\n" for k, v in kc.items()},
         up, frozenset(), True),
    ]
    bad = []
    for name, d, k, u, a, want_pass in cases:
        findings, _ = check(d, k, upstream=u, absent_baseline=a,
                            floors=False)
        if bool(findings) == want_pass:
            bad.append(f"{name}: findings={findings}")
    if bad:
        print("SELF-TEST FAIL: " + "; ".join(bad))
        return 1
    print(f"SELF-TEST PASS ({len(cases)} casos, "
          f"{sum(not c[5] for c in cases)} mutantes FAIL)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=pathlib.Path, default=None)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    root = args.root or pathlib.Path(__file__).resolve(
    ).parent.parent
    try:
        defconfig_text, kconfigs = load_root(root)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"ERRO IO: {exc}")
        return 2
    findings, stats = check(defconfig_text, kconfigs)
    if findings:
        for finding in findings:
            print(f"FAIL: {finding}")
        print(f"FAIL check-rodin-defconfig-deps "
              f"({len(findings)} findings) stats={stats}")
        return 1
    print(f"PASS check-rodin-defconfig-deps stats={stats}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
