#!/usr/bin/env python3
"""Negativo: patch da serie nao toca o proprio gate/mode indevido.

Lane 48: tambem SOB obrigatorio (excecao so versionada), escopo de
paths (ALLOWED-PATHS.txt ou trailer de justificativa), SERIES-BASE
declarado e numeracao contigua sem buraco -- no checker canonico
scripts/check-patch-series.py (check_series.py segue com os casos
antigos; nao conhece SERIES-BASE/escopo/excecoes).
"""
import hashlib, pathlib, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
HDR = ("From " + "a"*40 + " Mon Sep 17 00:00:00 2001\nFrom: A <a@a>\n"
       "Date: Thu, 24 Dec 2026 00:00:00 -0300\nSubject: [PATCH 1/1] x\n\n"
       "Signed-off-by: A <a@a>\n---\n 1 file changed, 1 insertion(+)\n\n")
def series(body, hdr=HDR, base="b"*40, allowed="drivers/\n",
           extra=None, names=("0001-x.patch",)):
    d = pathlib.Path(tempfile.mkdtemp()) / "rodin"; d.mkdir()
    for name in names:
        (d / name).write_text(hdr + body)
    (d / "series").write_text("\n".join(names) + "\n")
    (d / "SHA256SUMS").write_text("".join(
        f"{hashlib.sha256((d / n).read_bytes()).hexdigest()}  {n}\n"
        for n in names))
    if base is not None:
        (d / "SERIES-BASE").write_text(base + "\n")
    if allowed is not None:
        (d / "ALLOWED-PATHS.txt").write_text(allowed)
    (d / "SERIES.md").write_text(
        f"# Serie 0001-{len(names):04d}\n\n"
        f"> **{len(names)} patches**\n"
        f"> (0001-{len(names):04d}; arquivo `series` com "
        f"{len(names)} linhas)\n")
    for fname, text in (extra or {}).items():
        (d / fname).write_text(text)
    return d
def run(d, checkers=("scripts/check-patch-series.py",
                     "scripts/check_series.py")):
    return [subprocess.run([sys.executable, str(ROOT / c), str(d)],
            capture_output=True, text=True).returncode
            for c in checkers]
def diff(path, mode="100644", extra=""):
    return (f"diff --git a/{path} b/{path}\nnew file mode {mode}\n{extra}"
            f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n+x\n")
CASES = {  # nome -> (body, rc esperado nos dois checkers)
 "gate-workflow": (diff(".github/workflows/ci-guardas.yml"), 1),
 "gate-checker": (diff("scripts/check-rodin-ufs-failclosed.py"), 1),
 "gate-ci": (diff("scripts/ci/apply-check-series.sh"), 1),
 "mode-755": (diff("drivers/misc/x.c", "100755"), 1),
 "symlink": (diff("drivers/misc/x", "120000"), 1),
 "rename-pra-gate": ("diff --git a/drivers/x b/.github/workflows/y.yml\n"
   "similarity index 100%\nrename from drivers/x\n"
   "rename to .github/workflows/y.yml\n", 1),
 "diff-vazio": ("diff --git a/drivers/x.c b/drivers/x.c\n", 1),
 "benigno": (diff("drivers/misc/rodin.c"), 0),
}
bad = [n for n, (b, want) in CASES.items()
       if run(series(b)) != [want, want]]
# Lane 48: so o checker canonico (primeiro da lista).
ONLY = ("scripts/check-patch-series.py",)
NO_SOB = HDR.replace("Signed-off-by: A <a@a>\n", "")
CASES48 = {  # nome -> (dir, rc esperado)
 "sem-sob": (series(diff("drivers/misc/rodin.c"), hdr=NO_SOB), 1),
 "sem-sob-com-excecao": (series(
     diff("drivers/misc/rodin.c"), hdr=NO_SOB,
     extra={"SOB-EXCEPTIONS.txt": "0001-x.patch  # regenerado\n"}), 0),
 "excecao-obsoleta": (series(
     diff("drivers/misc/rodin.c"),
     extra={"SOB-EXCEPTIONS.txt": "0001-x.patch  # regenerado\n"}), 1),
 "fora-de-escopo": (series(diff("net/ipv4/tcp.c")), 1),
 "escopo-justificado": (series(
     diff("net/ipv4/tcp.c"),
     hdr=HDR.replace("---\n", "Rodin-Scope-Justification: "
                     "net/ipv4/tcp.c wiring generico do modem\n---\n")), 0),
 "sem-series-base": (series(diff("drivers/misc/rodin.c"),
                            base=None), 1),
 "series-base-malformado": (series(diff("drivers/misc/rodin.c"),
                                   base="v7.3.11"), 1),
 "sem-allowed-paths": (series(diff("drivers/misc/rodin.c"),
                              allowed=None), 1),
 "buraco-numeracao": (series(
     diff("drivers/misc/rodin.c"),
     names=("0001-x.patch", "0003-x.patch")), 1),
 "duplicado-numero": (series(
     diff("drivers/misc/rodin.c"),
     names=("0001-x.patch", "0001-y.patch")), 1),
}
bad += [n for n, (d, want) in CASES48.items()
        if run(d, ONLY) != [want]]
print("FAIL", bad) if bad else print(
    f"PASS {len(CASES)} casos gate/mode + {len(CASES48)} lane48")
sys.exit(1 if bad else 0)
