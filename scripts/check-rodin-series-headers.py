#!/usr/bin/env python3
"""Gate de cabecalhos da serie patches/rodin: fail-closed, sem aplicar.

Adjacente a scripts/check-patch-series.py (numeracao/contiguidade/
SHA256/escopo/fingerprint): aqui o cabecalho de CADA patch tem que
descrever o diff real que vem depois dele. Defeitos reais em
134af0a que motivam o gate:

  - 0125: diffstat declarava 72+/24- (96 no arquivo); o diff real
    tem 62+/12- (74). Cabecalho de outro rascunho do patch.
  - 0132: tres hunks com contagem @@ menor que as linhas + reais
    (yaml +1,54 com 66 linhas, gate.h +1,70 com 72, .c +1,106 com
    108): git apply consome so a contagem declarada e descarta o
    resto em silencio -- o aplicado diverge do texto do patch.
    Diffstat (354) tambem nao batia nem com o @@ (352) nem com as
    linhas reais (368), e faltavam as linhas create mode.
  - 0131/0133: diffstat sem as linhas create mode dos arquivos
    novos; 0133 ainda declarava 209 insercoes com 210 reais.
  - SOB-EXCEPTIONS.txt listava 0119-0122 sem Signed-off-by, mas os
    quatro ja tem o trailer (136/136 na serie): excecao obsoleta.

Regras por patch da series:
  - envelope format-patch: linha "From <sha40> Mon Sep 17 ...",
    "From: Nome <email>", "Date:" parseavel, "Subject: [PATCH]"
    ou "[PATCH n/m]" com n == prefixo do arquivo, n <= m <= total
    da series (m e o tamanho da serie na geracao; denominador
    velho nao reprova, denominador impossivel reprova) e texto
    de assunto nao-vazio;
  - Signed-off-by no cabecalho (antes do "---"), sem excecao:
    136/136 ja cumprem, excecao nova e divida a registrar fora
    daqui, nao um passe silencioso;
  - NAO-FLASHABLE/HW: cabecalho nao pode alegar FLASHABLE (sem
    NAO-/NAO prefixo) nem HW>=1; a declaracao vigente e da serie
    (SERIES.md tem que declarar NAO-FLASHABLE e HW 0). So 34/136
    patches trazem o rotulo no corpo: inserir nos outros 102
    reescreveria 102 arquivos + SHA256SUMS por rotulo, churn
    desproporcional; contradicao, nao ausencia historica, reprova;
  - separador "---" e diffstat presente e EXATO contra o diff:
    resumo "N files changed, X insertions(+), Y deletions(-)",
    uma linha por arquivo com total == adds+dels daquele arquivo
    (na ordem do diff) e sinal +/- presente sse houve add/del,
    linhas create/delete mode == arquivos novos/removidos reais;
  - diff nao-vazio: >=1 "diff --git", >=1 hunk, contagem @@ exata
    (linha +/- alem do hunk cumprido reprova nomeando o patch:
    e o defeito do 0132), "--- a/path"/"+++ b/path" batendo com
    o "diff --git" (ou /dev/null no lado novo/removido).

Uso: check-rodin-series-headers.py [patches/rodin]
Saida: "headers OK: patches=N ..." ou FAIL por achado, rc=1.
"""
import re
import sys
from email.utils import parsedate_to_datetime
from pathlib import Path

FROM_RE = re.compile(r"^From [0-9a-f]{40} Mon Sep 17 00:00:00 2001$")
AUTHOR_RE = re.compile(r"^From: .+<[^<>\s]+@[^<>\s]+>$", re.M)
SUBJECT_RE = re.compile(
    r"^Subject: \[PATCH(?: (\d+)/(\d+))?\] (\S.*)$", re.M)
SOB_RE = re.compile(r"^Signed-off-by: .+<[^<>\s]+@[^<>\s]+>$", re.M)
SUMMARY_RE = re.compile(
    r"^ (\d+) files? changed"
    r"(?:, (\d+) insertions?\(\+\))?"
    r"(?:, (\d+) deletions?\(-\))?$", re.M)
STATLINE_RE = re.compile(r"^ .* \|\s+(\d+)(?:\s+([+-]+))?\s*$")
BINLINE_RE = re.compile(r"^ .* \|\s+Bin\b")
CREATE_RE = re.compile(r"^ create mode (\d+) (\S+)$", re.M)
DELETE_RE = re.compile(r"^ delete mode (\d+) (\S+)$", re.M)
DIFF_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)$")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
FLASHABLE_RE = re.compile(r"(?<!NAO-)(?<!NÃO-)(?<!non-)\bFLASHABLE\b")
HW_BAD_RE = re.compile(r"\bHW\s*=\s*[1-9]")


def parse_diff(name, lines):
    """(arquivos, erros): arquivo = dict path/adds/dels/create/delete.

    Conta adds/dels so dentro dos hunks, consumindo exatamente a
    contagem do @@; +/- sobrando depois do hunk cumprido (fora o
    rodape "-- ") e erro, nao linha ignorada.
    """
    files, errors = [], []
    cur = None
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = DIFF_RE.match(ln)
        if m:
            cur = {"a": m.group(1), "b": m.group(2), "adds": 0,
                   "dels": 0, "create": None, "delete": None,
                   "hunks": 0, "binary": False}
            files.append(cur)
            i += 1
            continue
        if cur is not None and ln.startswith("new file mode "):
            cur["create"] = (ln.split()[-1], cur["b"])
        elif cur is not None and ln.startswith("deleted file mode "):
            cur["delete"] = (ln.split()[-1], cur["a"])
        elif cur is not None and ln.startswith("Binary files "):
            cur["binary"] = True
        elif cur is not None and ln.startswith(("--- ", "+++ ")):
            side, path = ln[:3], ln[4:].strip()
            want = ("a/" + cur["a"]) if side == "---" else ("b/" + cur["b"])
            if path not in ("/dev/null", want):
                errors.append(f"{name}: {side} {path} != {want} "
                              f"(diff --git de {cur['b']})")
            if path == "/dev/null" and side == "---" and not cur["create"]:
                errors.append(f"{name}: {cur['b']} nasce de /dev/null "
                              "sem 'new file mode'")
            if path == "/dev/null" and side == "+++" and not cur["delete"]:
                errors.append(f"{name}: {cur['a']} morre em /dev/null "
                              "sem 'deleted file mode'")
        m = HUNK_RE.match(ln)
        if m and cur is not None:
            cur["hunks"] += 1
            old = int(m.group(2) or 1)
            new = int(m.group(4) or 1)
            o = n = 0
            i += 1
            while i < len(lines) and (o < old or n < new):
                l = lines[i]
                if l.startswith("\\"):
                    i += 1
                    continue
                if l.startswith("+"):
                    n += 1
                    cur["adds"] += 1
                elif l.startswith("-"):
                    o += 1
                    cur["dels"] += 1
                elif l.startswith(" ") or l == "":
                    o += 1
                    n += 1
                else:
                    errors.append(f"{name}: linha estranha no hunk "
                                  f"de {cur['b']}: {l[:60]!r}")
                    break
                i += 1
            if o != old or n != new:
                errors.append(f"{name}: hunk de {cur['b']} truncado: "
                              f"old {o}/{old} new {n}/{new}")
            extra = 0
            while (i < len(lines) and lines[i][:1] in "+-"
                   and lines[i] != "-- "
                   and not lines[i].startswith(("--- ", "+++ "))):
                extra += 1
                i += 1
            if extra:
                errors.append(
                    f"{name}: {extra} linha(s) +/- alem da contagem "
                    f"do @@ de {cur['b']} (git apply descarta em "
                    "silencio; corrigir @@ e diffstat)")
            continue
        i += 1
    return files, errors


def validate_patch(name, text, series_len):
    errors = []
    if not text.strip():
        return [f"{name}: patch vazio"]
    lines = text.splitlines()
    if not FROM_RE.match(lines[0]):
        errors.append(f"{name}: sem envelope 'From <sha40> Mon Sep "
                      "17 00:00:00 2001' na 1a linha")
    diff_at = next((i for i, l in enumerate(lines)
                    if l.startswith("diff --git ")), None)
    if diff_at is None:
        return errors + [f"{name}: sem diff (patch vazio)"]
    head = "\n".join(lines[:diff_at])
    if not AUTHOR_RE.search(head):
        errors.append(f"{name}: sem 'From: Nome <email>'")
    dm = re.search(r"^Date: (.+)$", head, re.M)
    if not dm:
        errors.append(f"{name}: sem Date")
    else:
        try:
            parsedate_to_datetime(dm.group(1).strip())
        except (TypeError, ValueError):
            errors.append(f"{name}: Date nao parseavel: "
                          f"{dm.group(1)!r}")
    sm = SUBJECT_RE.search(head)
    if not sm:
        errors.append(f"{name}: Subject fora de '[PATCH] texto' / "
                      "'[PATCH n/m] texto'")
    elif sm.group(1) is not None:
        n, m = int(sm.group(1)), int(sm.group(2))
        prefix = int(name[:4]) if name[:4].isdigit() else None
        if prefix is not None and n != prefix:
            errors.append(f"{name}: Subject [PATCH {n}/{m}] != "
                          f"prefixo {prefix:04d}")
        if not n <= m <= series_len:
            errors.append(f"{name}: Subject [PATCH {n}/{m}] com "
                          f"denominador impossivel (series tem "
                          f"{series_len})")
    if "\n---\n" not in head + "\n":
        errors.append(f"{name}: sem separador '---' antes do diff")
        body = head
    else:
        body = head.split("\n---\n", 1)[0]
    if not SOB_RE.search(body):
        errors.append(f"{name}: sem Signed-off-by no cabecalho")
    if FLASHABLE_RE.search(body):
        errors.append(f"{name}: cabecalho alega FLASHABLE "
                      "(serie e NAO-FLASHABLE, HW=0)")
    if HW_BAD_RE.search(body):
        errors.append(f"{name}: cabecalho alega HW>=1 "
                      "(serie e NAO-FLASHABLE, HW=0)")
    files, diff_errors = parse_diff(name, lines[diff_at:])
    errors += diff_errors
    if not files:
        errors.append(f"{name}: sem 'diff --git' (patch vazio)")
        return errors
    if sum(f["hunks"] for f in files) == 0 and not any(
            f["binary"] for f in files):
        errors.append(f"{name}: diff sem hunk (patch vazio)")
    # diffstat: bloco entre '---' e o diff
    stat = head.split("\n---\n", 1)[1] if "\n---\n" in head else ""
    summ = SUMMARY_RE.search(stat)
    if not summ:
        errors.append(f"{name}: diffstat sem resumo 'N files "
                      "changed, X insertions(+), Y deletions(-)'")
    else:
        decl = (int(summ.group(1)), int(summ.group(2) or 0),
                int(summ.group(3) or 0))
        real = (len(files), sum(f["adds"] for f in files),
                sum(f["dels"] for f in files))
        if decl != real:
            errors.append(f"{name}: diffstat declara {decl[0]} "
                          f"arquivo(s) {decl[1]}+/{decl[2]}- mas o "
                          f"diff real tem {real[0]} arquivo(s) "
                          f"{real[1]}+/{real[2]}-")
    statlines = [l for l in stat.splitlines()
                 if STATLINE_RE.match(l) or BINLINE_RE.match(l)]
    if len(statlines) != len(files):
        errors.append(f"{name}: diffstat com {len(statlines)} "
                      f"linha(s) de arquivo para {len(files)} "
                      "arquivo(s) no diff")
    else:
        for line, f in zip(statlines, files):
            if f["binary"]:
                if not BINLINE_RE.match(line):
                    errors.append(f"{name}: {f['b']} binario sem "
                                  "linha 'Bin' no diffstat")
                continue
            mm = STATLINE_RE.match(line)
            if not mm:
                errors.append(f"{name}: linha de diffstat nao "
                              f"parseavel p/ {f['b']}: {line!r}")
                continue
            total = int(mm.group(1))
            graph = mm.group(2) or ""
            if total != f["adds"] + f["dels"]:
                errors.append(f"{name}: diffstat de {f['b']} "
                              f"declara {total} mas o diff tem "
                              f"{f['adds']}+/{f['dels']}-")
            if (f["adds"] > 0) != ("+" in graph) or \
                    (f["dels"] > 0) != ("-" in graph):
                errors.append(f"{name}: grafo do diffstat de "
                              f"{f['b']} ({graph!r}) contradiz "
                              f"{f['adds']}+/{f['dels']}-")
    for label, regex, key in (("create", CREATE_RE, "create"),
                              ("delete", DELETE_RE, "delete")):
        decl = sorted(regex.findall(stat))
        real = sorted(f[key] for f in files if f[key])
        if decl != real:
            errors.append(f"{name}: linhas '{label} mode' do "
                          f"diffstat {decl} != diff real {real}")
    return errors


def validate_series_md(text):
    if text is None:
        return ["SERIES.md ausente (declaracao NAO-FLASHABLE/HW "
                "da serie sem fonte)"]
    errors = []
    if "NAO-FLASHABLE" not in text:
        errors.append("SERIES.md sem NAO-FLASHABLE")
    if not re.search(r"HW[^0-9]{0,30}\b0\b", text):
        errors.append("SERIES.md sem declaracao HW 0")
    return errors


def check(patchdir):
    patchdir = Path(patchdir)
    series_file = patchdir / "series"
    if not series_file.is_file():
        return [f"arquivo series ausente em {patchdir}"]
    try:
        series = [l.strip() for l in
                  series_file.read_text(encoding="utf-8").splitlines()
                  if l.strip() and not l.lstrip().startswith("#")]
    except (OSError, UnicodeDecodeError) as e:
        return [f"series ilegivel/nao-UTF8: {e}"]
    if not series:
        return ["series vazia"]
    errors = []
    md = patchdir / "SERIES.md"
    errors += validate_series_md(
        md.read_text(encoding="utf-8") if md.is_file() else None)
    for name in series:
        p = patchdir / name
        if not p.is_file():
            errors.append(f"{name}: na series mas ausente no disco")
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"{name}: ilegivel/nao-UTF8: {e}")
            continue
        errors += validate_patch(name, text, len(series))
    return errors


def main(argv=None):
    patchdir = argv[1] if argv and len(argv) > 1 else "patches/rodin"
    errors = check(patchdir)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    n = len([l for l in (Path(patchdir) / "series")
             .read_text(encoding="utf-8").splitlines() if l.strip()])
    print(f"headers OK: patches={n} cabecalho/diffstat/@@ batem "
          f"com o diff real em {patchdir} (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
