#!/usr/bin/env python3
"""Checker da serie de patches rodin: fail-closed, sem aplicar nada.

Pega o defeito real de cce2bc1: dois 0123-*.patch no disco e
0123/0124/0125 fora do arquivo `series` (que para em 0122), sem
nenhum registro de que estao fora de proposito.

Regras:
  - todo *.patch casa ^NNNN-slug.patch e prefixo numerico e unico
    (duplicado falha mesmo em quarentena);
  - `series`: nao-vazia (tudo em quarentena nao e serie aplicada),
    entradas existem, sem duplicar, contiguas de 0001 e em ordem
    lexicografica (a ordem do series e a ordem de apply);
  - patch no disco fora da series SO se listado em QUARANTINE.txt
    (formato: "NNNN-slug.patch  # motivo"), sem duplicar, com
    numero > max(series) (quarentena nao intercala na serie);
  - entrada de quarentena/series sem arquivo no disco falha;
  - patch vazio/truncado (sem "Subject:") falha; Subject
    "[PATCH n/m]": n tem que ser o prefixo do arquivo;
  - Signed-off-by obrigatorio no cabecalho (convencao real: 130/134
    na serie auditada); excecao so via SOB-EXCEPTIONS.txt versionado
    ("NNNN-slug.patch  # motivo"), sem duplicar, dentro da series e
    nao-obsoleta (patch que ganhou SOB derruba a excecao);
  - escopo de paths: todo path tocado (a/ e b/ do diff --git) casa
    ALLOWED-PATHS.txt versionado (prefixo se a entrada termina em
    / - ou _, exato caso contrario) ou tem trailer no corpo
    "Rodin-Scope-Justification: <path> <motivo 10+ chars>";
    ALLOWED-PATHS.txt ausente/vazio falha (sem lista, sem escopo);
  - base da serie declarada e versionada: SERIES-BASE com um SHA40
    (a mesma base que scripts/ci/apply-check-series.sh aplica);
    ausente ou malformado falha, nunca base inventada;
  - --require-sha: SHA256SUMS cobre a series e hashes conferem;
    linha malformada/duplicada/fora-da-series falha (nunca ignorada);
  - SERIES.md (manifesto) obrigatorio e coerente com a series: o
    cabecalho (6 primeiras linhas) declara faixa 0001-NNNN, total
    "**K patches**" e "`series` com K linhas"; qualquer divergencia
    de K/faixa contra a series real falha (defeito 79d654a: series/
    SHA256SUMS com 136 patches 0001-0136 e SERIES.md declarando
    134/0001-0134, sem 0135/0136, passando no checker);
  - diff duplicado sob numeros diferentes falha: fingerprint
    canonico do corpo do diff (paths, rename/copy/mode e linhas
    +/-/contexto; fora cabecalho, Subject, From, index e offsets
    @@) tem que ser unico na serie+quarentena. Copia renumerada
    com Subject/From reescritos e index/@@ regenerados -- que
    passa no prefixo unico, no SHA256 (conteudo difere) e no
    Subject n==prefixo -- reprova nomeando os dois patches.
    Mesmo Subject com diff distinto NAO reprova aqui (identidade
    de cabecalho e outra regra); diff distinto nunca colide.
  - series/QUARANTINE/SHA256SUMS nao-UTF8 ou ilegivel: FAIL claro,
    nunca traceback nem PASS.

Uso: check-patch-series.py patches/rodin [--require-sha] [--list]
Saida deterministica: patches=N base=<sha40> sob_exceptions=K;
--list imprime "OK <patch>" por patch, na ordem da series.
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

PATCH_RE = re.compile(r"^(\d{4})-.+\.patch$")
SUBJECT_RE = re.compile(r"^Subject: \[PATCH (\d+)/(\d+)\]", re.M)
SHA_LINE_RE = re.compile(r"^([0-9a-f]{64})  \*?(\S+)$")
SOB_RE = re.compile(r"^Signed-off-by: .+<[^>]+>", re.M)
BASE_RE = re.compile(r"^[0-9a-f]{40}$")
DIFF_PATH_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)", re.M)
JUST_RE = re.compile(r"^Rodin-Scope-Justification: (\S+) (.+)$", re.M)
# Patch da serie NUNCA toca o proprio gate (self-modify): workflow,
# checker ou script de CI dentro do patch enfraqueceria a trava que
# deveria reprova-lo. Rename/copy/delete de gate cai aqui tambem
# (diff --git traz os dois lados; rename/copy idem).
GATE_RE = re.compile(
    r"^(?:diff --git [ab]/|rename (?:from|to) |copy (?:from|to) |"
    r"(?:---|\+\+\+) [ab]/)"
    r"(\.github/|scripts/(?:check[-_]|ci/|checkpatch\.pl$|"
    r"get_maintainer\.pl$)|tools/check)", re.M)
# So 100644: 100755 indevido, symlink 120000 e gitlink 160000 fora.
MODE_RE = re.compile(
    r"^(?:new file mode|deleted file mode|old mode|new mode|"
    r" create mode) (\d+)", re.M)
# Manifesto SERIES.md: so o cabecalho declara a contagem vigente;
# secoes historicas abaixo citam contagens antigas de proposito.
MD_RANGE_RE = re.compile(r"(\d{4})[-–—](\d{4})\b")
MD_TOTAL_RE = re.compile(r"\*\*(\d+) patches\*\*")
MD_LINES_RE = re.compile(r"`series` com (\d+) linhas")


def diff_fingerprint(text):
    """SHA256 do diff canonico, ou None sem diff/hunk.

    Canonico = a partir do 1o `diff --git`, sem linhas `index`
    (hashes de blob mudam a cada regeneracao), sem os offsets do
    `@@` (renumerar/rebase desloca o hunk sem mudar a mudanca) e
    sem `---`/`+++` (paths ja vao no `diff --git`). Cabecalho do
    patch (From/Subject/Date/SOB) fica fora de proposito: e o que
    uma copia renumerada reescreve. Paths, rename/copy/mode e
    linhas +/-/contexto entram: mesma mudanca = mesmo fingerprint,
    mudanca distinta (outro path, outra linha, outro contexto)
    nao colide. Rodape format-patch (`-- ` + versao) fica fora.
    """
    start = text.find("\ndiff --git ")
    if start < 0:
        if not text.startswith("diff --git "):
            return None
        start = -1
    lines = []
    has_hunk = False
    for line in text[start + 1:].splitlines():
        if line == "-- " or line.startswith("-- \n"):
            break
        if line.startswith("index "):
            continue
        if line.startswith(("--- ", "+++ ")):
            continue
        if line.startswith("@@ "):
            has_hunk = True
            lines.append("@@")
            continue
        lines.append(line.rstrip())
    if not has_hunk:
        return None
    return hashlib.sha256(
        "\n".join(lines).encode("utf-8", "replace")).hexdigest()


def read_list(path):
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.append(line)
    return names


def parse_list_text(text):
    return [line.split("#", 1)[0].strip()
            for line in text.splitlines()
            if line.split("#", 1)[0].strip()]


def parse_exceptions_text(text):
    """SOB-EXCEPTIONS.txt: [(nome, motivo)] ou erro nomeando a linha."""
    out, errors = [], []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, sep, motivo = line.partition("#")
        name, motivo = name.strip(), motivo.strip()
        if not sep or not motivo or not PATCH_RE.match(name):
            errors.append(f"SOB-EXCEPTIONS.txt:{i} linha malformada "
                          f"(esperado 'NNNN-slug.patch  # motivo'): "
                          f"{line!r}")
            continue
        out.append((name, motivo))
    return out, errors


def path_allowed(path, allowed):
    for entry in allowed:
        if entry.endswith(("/", "-", "_")):
            if path.startswith(entry):
                return True
        elif path == entry:
            return True
    return False


def validate_series_md(text, series_len, max_num):
    """Cabecalho do SERIES.md == series real, ou erro nomeando."""
    head = "\n".join(text.splitlines()[:6])
    errors = []
    m = MD_RANGE_RE.search(head)
    if not m:
        errors.append("SERIES.md: cabecalho sem faixa NNNN-NNNN "
                      "declarada")
    elif (int(m.group(1)), int(m.group(2))) != (1, max_num):
        errors.append(f"SERIES.md: faixa declarada {m.group(1)}-"
                      f"{m.group(2)} != series 0001-{max_num:04d}")
    for label, regex in (("total '**K patches**'", MD_TOTAL_RE),
                         ("'`series` com K linhas'", MD_LINES_RE)):
        m = regex.search(head)
        if not m:
            errors.append(f"SERIES.md: cabecalho sem {label} "
                          "declarado")
        elif int(m.group(1)) != series_len:
            errors.append(f"SERIES.md: {label} declara "
                          f"{m.group(1)} != series com "
                          f"{series_len} patches")
    return errors


def validate_series(entries, series, quarantine, sums_text=None,
                    require_sha=False, base_text=None,
                    allowed_text=None, sob_text=None,
                    series_md_text=None):
    """entries: dict nome->bytes dos *.patch. Textos None = ausente."""
    errors = []
    on_disk = sorted(entries)
    if not on_disk:
        return ["nenhum .patch na serie"]
    by_num = {}
    for name in on_disk:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"nome fora do padrao NNNN-*.patch: {name}")
            continue
        by_num.setdefault(int(m.group(1)), []).append(name)
    for num, names in sorted(by_num.items()):
        if len(names) > 1:
            errors.append(f"prefixo duplicado {num:04d}: {names}")
    if not series:
        errors.append("series vazia (tudo em quarentena nao e "
                      "serie aplicada)")
    if len(series) != len(set(series)):
        errors.append("series com entrada duplicada")
    if series != sorted(series):
        errors.append("series fora de ordem lexicografica: "
                      f"{series[:3]}...{series[-3:] if series else []}")
    nums = []
    for name in series:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"series: nome invalido {name}"); continue
        nums.append(int(m.group(1)))
        if name not in on_disk:
            errors.append(f"series sem arquivo no disco: {name}")
    if nums != list(range(1, len(nums) + 1)):
        errors.append(f"series nao contigua de 0001: {nums[:3]}...{nums[-3:] if nums else []}")
    if len(quarantine) != len(set(quarantine)):
        errors.append("quarentena com entrada duplicada")
    if set(series) & set(quarantine):
        errors.append(f"patch na series E na quarentena: {sorted(set(series) & set(quarantine))}")
    max_series = max(nums) if nums else 0
    for name in quarantine:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"quarentena: nome invalido {name}"); continue
        if name not in on_disk:
            errors.append(f"quarentena sem arquivo no disco: {name}")
        if int(m.group(1)) <= max_series:
            errors.append(f"quarentena intercalada na serie (<= {max_series:04d}): {name}")
    orphans = sorted(set(on_disk) - set(series) - set(quarantine))
    for name in orphans:
        errors.append(f"patch fora da series e sem quarentena: {name}")
    # base declarada: sem SERIES-BASE nao ha apply sequencial provavel
    if base_text is None:
        errors.append("SERIES-BASE ausente (base da serie nao "
                      "declarada; apply sequencial sem base e chute)")
    elif not BASE_RE.match(base_text.strip()):
        errors.append(f"SERIES-BASE malformado (esperado um SHA40): "
                      f"{base_text.strip()!r}")
    # manifesto coerente: sem SERIES.md a contagem declarada some
    # junto com a divergencia; presente, tem que bater com a series
    if series_md_text is None:
        errors.append("SERIES.md ausente (manifesto da serie nao "
                      "declarado; contagem/faixa sem fonte)")
    else:
        errors += validate_series_md(
            series_md_text, len(series),
            max(nums) if nums else 0)
    # escopo de paths versionado
    allowed = []
    if allowed_text is None:
        errors.append("ALLOWED-PATHS.txt ausente (escopo de paths "
                      "da serie nao declarado)")
    else:
        allowed = parse_list_text(allowed_text)
        if not allowed:
            errors.append("ALLOWED-PATHS.txt vazio")
        for entry in allowed:
            if entry.startswith("/") or ".." in entry.split("/"):
                errors.append(f"ALLOWED-PATHS.txt entrada suspeita: "
                              f"{entry}")
    # excecoes de Signed-off-by versionadas e nao-obsoletas
    sob_exceptions = {}
    if sob_text is not None:
        parsed, exc_errors = parse_exceptions_text(sob_text)
        errors += exc_errors
        for name, _motivo in parsed:
            if name in sob_exceptions:
                errors.append(f"SOB-EXCEPTIONS.txt duplicado: {name}")
            if name not in series:
                errors.append(f"SOB-EXCEPTIONS.txt fora da series: "
                              f"{name}")
            sob_exceptions[name] = _motivo
    fingerprints = {}
    for name in on_disk:
        m = PATCH_RE.match(name)
        if not m:
            continue
        data = entries[name]
        if not data.strip():
            errors.append(f"{name}: patch vazio/truncado")
            continue
        head = data[:4096].decode("utf-8", "replace")
        if not re.search(r"^Subject: ", head, re.M):
            errors.append(f"{name}: sem Subject (patch truncado?)")
            continue
        text = data.decode("utf-8", "replace")
        header = text.split("\ndiff --git a/", 1)[0]
        has_sob = bool(SOB_RE.search(header))
        if not has_sob and name not in sob_exceptions:
            errors.append(f"{name}: sem Signed-off-by e sem excecao "
                          "em SOB-EXCEPTIONS.txt")
        if has_sob and name in sob_exceptions:
            errors.append(f"{name}: excecao obsoleta em "
                          "SOB-EXCEPTIONS.txt (patch ja tem "
                          "Signed-off-by; remover a linha)")
        justified = {p for p, why in JUST_RE.findall(header)
                     if len(why.strip()) >= 10}
        # sem lista declarada o erro de ausencia ja reprova; nao
        # inundar com um erro de escopo por path tocado.
        for side_a, side_b in DIFF_PATH_RE.findall(text) \
                if allowed else []:
            for path in {side_a, side_b}:
                if path == "/dev/null":
                    continue
                if not path_allowed(path, allowed) \
                        and path not in justified:
                    errors.append(
                        f"{name}: path fora do escopo rodin/mt6899 "
                        f"sem justificativa: {path} (ALLOWED-PATHS.txt "
                        "ou trailer Rodin-Scope-Justification)")
        if GATE_RE.search(text):
            errors.append(f"{name}: patch toca gate "
                          "(.github/scripts-check/ci/tools-check)")
        for mode in sorted(set(MODE_RE.findall(text))):
            if mode != "100644":
                errors.append(f"{name}: mode indevido {mode} "
                              "(so 100644)")
        if "^diff --git " not in text and \
                not re.search(r"^diff --git ", text, re.M):
            errors.append(f"{name}: sem diff (patch vazio)")
        elif not re.search(r"^@@ ", text, re.M):
            errors.append(f"{name}: diff sem hunk (patch vazio)")
        sm = SUBJECT_RE.search(head)
        if sm and int(sm.group(1)) != int(m.group(1)):
            errors.append(f"{name}: Subject [PATCH {sm.group(1)}/{sm.group(2)}] "
                          f"!= prefixo {m.group(1)}")
        fp = diff_fingerprint(text)
        if fp is not None:
            if fp in fingerprints:
                errors.append(
                    f"diff duplicado (copia renumerada?): {name} "
                    f"tem o mesmo corpo de diff que "
                    f"{fingerprints[fp]} (fingerprint {fp[:12]}; "
                    "remover a copia ou justificar mudanca real)")
            else:
                fingerprints[fp] = name
    if require_sha:
        if sums_text is None:
            errors.append("--require-sha mas SHA256SUMS ausente")
        else:
            sums = {}
            for i, line in enumerate(sums_text.splitlines(), 1):
                if not line.strip():
                    continue
                sm = SHA_LINE_RE.match(line)
                if not sm:
                    errors.append(f"SHA256SUMS:{i} linha malformada: "
                                  f"{line!r}")
                    continue
                digest, name = sm.groups()
                if name in sums:
                    errors.append(f"SHA256SUMS: entrada duplicada: "
                                  f"{name}")
                if name not in series:
                    errors.append(f"SHA256SUMS: entrada fora da "
                                  f"series: {name}")
                sums[name] = digest
            for name in series:
                if name not in sums:
                    errors.append(f"SHA256SUMS sem entrada da series: {name}")
                elif name in entries:
                    digest = hashlib.sha256(entries[name]).hexdigest()
                    if digest != sums[name]:
                        errors.append(f"SHA256 diverge: {name}")
    return errors


def check(patchdir, require_sha=False):
    patchdir = Path(patchdir)
    if not patchdir.is_dir():
        return [f"diretorio inexistente: {patchdir}"]
    entries, errors = {}, []
    for p in sorted(patchdir.glob("*.patch")):
        try:
            entries[p.name] = p.read_bytes()
        except OSError as e:
            errors.append(f"{p.name}: ilegivel: {e}")
    if not entries and not errors:
        return [f"nenhum .patch em {patchdir}"]
    series_file = patchdir / "series"
    if not series_file.is_file():
        return errors + ["arquivo series ausente"]
    try:
        series = read_list(series_file)
    except (OSError, UnicodeDecodeError) as e:
        return errors + [f"series ilegivel/nao-UTF8: {e}"]
    quarantine = []
    qfile = patchdir / "QUARANTINE.txt"
    if qfile.is_file():
        try:
            quarantine = read_list(qfile)
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"QUARANTINE.txt ilegivel/nao-UTF8: {e}")

    def read_optional(name):
        f = patchdir / name
        if not f.is_file():
            return None
        try:
            return f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"{name} ilegivel/nao-UTF8: {e}")
            return ""

    return errors + validate_series(
        entries, series, quarantine,
        sums_text=read_optional("SHA256SUMS"),
        require_sha=require_sha,
        base_text=read_optional("SERIES-BASE"),
        allowed_text=read_optional("ALLOWED-PATHS.txt"),
        sob_text=read_optional("SOB-EXCEPTIONS.txt"),
        series_md_text=read_optional("SERIES.md"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("patchdir")
    ap.add_argument("--require-sha", action="store_true")
    ap.add_argument("--list", action="store_true",
                    help="imprime OK <patch> por patch, ordem da series")
    args = ap.parse_args(argv)
    errors = check(args.patchdir, args.require_sha)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    patchdir = Path(args.patchdir)
    series = read_list(patchdir / "series")
    base = (patchdir / "SERIES-BASE").read_text(
        encoding="utf-8").strip()
    exc_file = patchdir / "SOB-EXCEPTIONS.txt"
    n_exc = len(parse_exceptions_text(
        exc_file.read_text(encoding="utf-8"))[0]) \
        if exc_file.is_file() else 0
    if args.list:
        for name in series:
            print(f"OK {name}")
    print(f"verify OK: patches={len(series)} base={base} "
          f"sob_exceptions={n_exc} serie contigua, sem "
          f"duplicado/orfao em {args.patchdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
