#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exact-field gate for cpufreq_mtk_mt6899_variant, rodin 7.3.

NAO-FLASHABLE, HW=0. Source consistency only; no hardware claim.

Gap closed: existing checks only assert presence
(".perf_state_is_freq = true" in block, regex search for
.no_cooling_dev, offsets dict). Two mutants passed them:
  * adding ".init = mtk_cpufreq_hw_mt8196_init" to the MT6899
    variant: probe would iomap reg[0] (performance domain 0 bank
    0x0c0dd360) as FDVFS and target/fast_switch would take the
    fdvfs path into that bank, while is_hybrid_dvfs stays false
    so the domain index is not shifted;
  * appending a duplicate designated initializer after the true
    one (".perf_state_is_freq = false," / ".no_cooling_dev =
    false," / ".nr_domains = 4,"): in C the later initializer
    wins, presence checks still see the first true/3.
PERF_STATE would then receive a LUT index instead of kHz, or a
cooling device / 4th domain would be armed, with zero HW proof.

A third class also passed: a trailing field without the final
comma (".init = mtk_cpufreq_hw_mt8196_init" / ".nr_domains = 4"
as the last initializer) was invisible to a regex that required
the comma, and a positional initializer before the designated
ones ("{ mtk_cpufreq_hw_mt8196_init, .reg_offsets = ... }")
sets .init without naming it.  Both are valid C and the later /
positional value is what the driver would use.

More classes passed (lote 0388): an offset expression whose
literal prefix matches the pin ("[REG_FREQ_LATENCY] = 0x114 +
0x100" is 0x214, the unanchored regex only read 0x114); a
comma declarator hiding a new struct field ("const bool
evil_flag, no_dt_opp;" inventories only the last name); and a
good variant copy inside "#if 0" before the real, mutated one
(block_after reads the first match, the compiler the second).
Offsets must be bare literals, struct declarators single, and
the struct/variant definitions unique.

Another class passed (lote 0416): a macro redefining a pinned
token after the struct ("#define no_cooling_dev
is_hybrid_dvfs" before the variant, or "#define true 0"): the
text still shows the pinned field/value, the preprocessor
rewrites it before the compiler sees it, so no_cooling_dev
defaults false while is_hybrid_dvfs arms.  No #define/#undef
may name a pinned field, offset, true/false or the
struct/variant identifiers.  Same class, two spellings the
scan missed (lote 0438): the digraph directive "%:define
no_cooling_dev is_hybrid_dvfs" (%: is # in C) and a comment
fusing the directive ("#define/*x*/no_cooling_dev ...", the
comment is one space to the preprocessor, but removing it as
"" glued "#definetrue"-style tokens the regex never matched).
Comments now strip to a space and %: counts as #.

Contract: the MT6899 variant initializer is an exact set, each
field exactly once: reg_offsets (exact 6 offsets), and
perf_state_is_freq/no_cpu_supply/no_cooling_dev = true,
suspend_unproven = true (suspend/resume -EOPNOTSUPP, fail-closed
revisado fix-a78), nr_domains = 3, no_dt_opp = true (probe recusa
operating-points/required-opps em DT: vendor nao tem tabela OPP
de CPU, Hz/uV inventados nao armam DVFS). No .init, no .is_hybrid_dvfs
(absent = false;
explicit false is drift until reviewed here). The struct field
inventory is also pinned: a new variant field defaults to 0 for
MT6899, so it must be reviewed in this checker in the same
change, not silently inherited.

Usage: check-rodin-cpufreq-variant.py [path|-]
  default path: drivers/cpufreq/mediatek-cpufreq-hw.c
Exit: 0 PASS, 1 FAIL, 2 usage/IO.
"""
import pathlib
import re
import sys

STRUCT_FIELDS = {"init", "reg_offsets", "is_hybrid_dvfs",
                 "perf_state_is_freq", "no_cpu_supply",
                 "no_cooling_dev", "suspend_unproven",
                 "nr_domains", "no_dt_opp"}
WANT_SCALARS = {"perf_state_is_freq": "true",
                "no_cpu_supply": "true",
                "no_cooling_dev": "true",
                "suspend_unproven": "true",
                "nr_domains": "3", "no_dt_opp": "true"}
WANT_OFFSETS = {"REG_FREQ_LUT_TABLE": 0x0,
                "REG_FREQ_ENABLE": 0x84,
                "REG_FREQ_PERF_STATE": 0x88,
                "REG_FREQ_HW_STATE": 0x8C,
                "REG_EM_POWER_TBL": 0x90,
                "REG_FREQ_LATENCY": 0x114}


def strip_comments(text):
    # Comentario vira espaco, nao "": em C ele separa tokens
    # ("#define/*x*/true" e "#define true"), e remover como ""
    # fundia os tokens e escondia a diretiva da varredura.
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def block_after(text, pattern):
    """Brace-balanced {...} body after pattern, or None."""
    m = re.search(pattern, text)
    if not m:
        return None
    start = text.index("{", m.start())
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return None


def check(text):
    errs = []
    code = strip_comments(text)

    # Macro sobre token pinado reescreve o que o compilador ve sem
    # mudar o texto lido aqui ("#define no_cooling_dev
    # is_hybrid_dvfs" / "#define true 0" antes da variante).
    # Splice de linha some antes da tokenizacao; UCN no nome da
    # macro e o mesmo identificador.  Defines legitimos do arquivo
    # (LUT_*, BITs) nao nomeiam token pinado.
    pinned = STRUCT_FIELDS | set(WANT_OFFSETS) | {
        "true", "false", "mtk_cpufreq_variant",
        "cpufreq_mtk_mt6899_variant"}
    nosplice = re.sub(r"\\\r?\n", "", code)
    for name in re.findall(
            r"^[ \t]*(?:#|%:)[ \t]*(?:define|undef)[ \t]+"
            r"([A-Za-z_](?:\w|\\u[0-9a-fA-F]{4}"
            r"|\\U[0-9a-fA-F]{8})*)",
            nosplice, flags=re.M):
        plain = re.sub(
            r"\\u([0-9a-fA-F]{4})|\\U([0-9a-fA-F]{8})",
            lambda m: chr(int(m.group(1) or m.group(2), 16)),
            name)
        if plain in pinned:
            errs.append(f"macro sobre token pinado: {plain} "
                        "(pre-processador reescreve o pin)")

    # Definicao unica: copia boa em "#if 0"/string antes da real
    # seria a lida aqui, e a real (mutada) a compilada.
    for label, pat in (("struct mtk_cpufreq_variant",
                        r"struct\s+mtk_cpufreq_variant\s*\{"),
                       ("cpufreq_mtk_mt6899_variant",
                        r"cpufreq_mtk_mt6899_variant\s*=\s*\{")):
        n = len(re.findall(pat, code))
        if n != 1:
            errs.append(f"{label}: {n} definicoes != 1 "
                        "(decoy #if 0/string?)")

    struct = block_after(code, r"struct\s+mtk_cpufreq_variant\s*\{")
    if struct is None:
        errs.append("struct mtk_cpufreq_variant ausente")
    else:
        fields = set()
        for decl in struct.split(";"):
            decl = re.sub(r"\[[^\]]*\]", "", decl).strip()
            if not decl:
                continue
            if "," in decl:
                # "const bool evil, no_dt_opp;" so inventaria o
                # ultimo nome; campo escondido herda 0 sem revisao.
                errs.append(f"declarador com virgula na struct: "
                            f"{decl!r} (campo escondido?)")
            m = re.search(r"\(\s*\*\s*(\w+)\s*\)", decl)
            if not m:
                m = re.search(r"(\w+)\s*$", decl)
            if m:
                fields.add(m.group(1))
        if fields != STRUCT_FIELDS:
            errs.append(f"campos da struct {sorted(fields)} != pin "
                        f"{sorted(STRUCT_FIELDS)} (campo novo herda "
                        "0 p/ MT6899 sem revisao?)")

    blk = block_after(code, r"cpufreq_mtk_mt6899_variant\s*=\s*\{")
    if blk is None:
        errs.append("cpufreq_mtk_mt6899_variant ausente")
        return errs

    offs_blk = block_after(blk, r"\.reg_offsets\s*=\s*\{")
    if offs_blk is None:
        errs.append("variante sem .reg_offsets")
        rest = blk
    else:
        pairs = re.findall(r"\[(REG_\w+)\]\s*=\s*(0x[0-9a-fA-F]+|\d+)",
                           offs_blk)
        names = [k for k, _ in pairs]
        if len(names) != len(set(names)):
            errs.append(f"offset duplicado em reg_offsets: {names}")
        got = {k: int(v, 0) for k, v in pairs}
        if got != WANT_OFFSETS:
            errs.append(f"reg_offsets {got} != pin {WANT_OFFSETS}")
        rest = blk.replace(offs_blk, "", 1)

    # Sem inicializador posicional: cada item top-level da variante
    # (e de reg_offsets) tem de ser designado; posicional define o
    # campo seguinte sem nomea-lo (ex.: .init) e escapava do pin.
    def top_chunks(body):
        chunks, depth, cur = [], 0, ""
        for ch in body:
            if ch in "{([":
                depth += 1
            elif ch in "})]":
                depth -= 1
            if ch == "," and depth == 0:
                chunks.append(cur)
                cur = ""
            else:
                cur += ch
        if cur.strip():
            chunks.append(cur)
        return [c.strip() for c in chunks if c.strip()]

    for chunk in top_chunks(rest):
        if not re.match(r"\.\w+\s*=", chunk):
            errs.append(f"inicializador posicional na variante: "
                        f"{chunk!r} (define campo sem nomea-lo)")
    if offs_blk is not None:
        for chunk in top_chunks(offs_blk):
            # Literal puro, ancorado: "0x114 + 0x100" tem prefixo
            # pinado mas vale 0x214; expressao nao e offset pinado.
            if not re.fullmatch(
                    r"\[REG_\w+\]\s*=\s*(?:0x[0-9a-fA-F]+|\d+)[uUlL]*",
                    chunk):
                errs.append(f"offset nao-literal/posicional em "
                            f"reg_offsets: {chunk!r}")

    # Virgula final e opcional em C: o ultimo campo sem virgula
    # (".init = ..." / ".nr_domains = 4") tambem tem de ser visto.
    scalars = re.findall(r"\.(\w+)\s*=\s*([^,{}]+?)\s*(?:,|$)",
                         rest, flags=re.M)
    names = [k for k, _ in scalars]
    for name in sorted(set(names)):
        if names.count(name) != 1:
            errs.append(f"campo .{name} duplicado x{names.count(name)}"
                        " (o ultimo designated initializer vence)")
    got = {k: v.strip() for k, v in scalars}
    want = dict(WANT_SCALARS)
    if got != want:
        errs.append(f"campos da variante {got} != pin exato {want} "
                    "(sem .init/.is_hybrid_dvfs: FDVFS e no "
                    "separado mediatek,fdvfs, reg[0] e dominio 0)")
    return errs


def main(argv):
    if len(argv) > 2:
        print(__doc__)
        return 2
    path = argv[1] if len(argv) == 2 else \
        "drivers/cpufreq/mediatek-cpufreq-hw.c"
    try:
        text = sys.stdin.read() if path == "-" else \
            pathlib.Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"FAIL: nao leu {path}: {e}")
        return 2
    errs = check(text)
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print("PASS: cpufreq_mtk_mt6899_variant conjunto exato "
          "(sem .init/is_hybrid, sem duplicata, offsets pinados)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
