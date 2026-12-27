#!/usr/bin/env python3
"""Negativo: patch da serie nao toca o proprio gate/mode indevido."""
import hashlib, pathlib, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
HDR = ("From " + "a"*40 + " Mon Sep 17 00:00:00 2001\nFrom: A <a@a>\n"
       "Date: Thu, 24 Dec 2026 00:00:00 -0300\nSubject: [PATCH 1/1] x\n\n"
       "Signed-off-by: A <a@a>\n---\n 1 file changed, 1 insertion(+)\n\n")
def series(body):
    d = pathlib.Path(tempfile.mkdtemp()) / "rodin"; d.mkdir()
    p = d / "0001-x.patch"; p.write_text(HDR + body)
    (d / "series").write_text("0001-x.patch\n")
    (d / "SHA256SUMS").write_text(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  0001-x.patch\n")
    return d
def run(d):
    return [subprocess.run([sys.executable, str(ROOT / c), str(d)],
            capture_output=True, text=True).returncode
            for c in ("scripts/check-patch-series.py",
                      "scripts/check_series.py")]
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
print("FAIL", bad) if bad else print(f"PASS {len(CASES)} casos gate/mode")
sys.exit(1 if bad else 0)
