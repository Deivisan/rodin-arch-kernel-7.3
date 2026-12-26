#!/usr/bin/env python3
"""Synthetic fixtures for check_series.validate (no kernel patches)."""
import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "scripts"))
from check_series import load_dir, validate  # noqa: E402

HDR = ("From " + "0" * 40 + " Mon Sep 17 00:00:00 2001\n"
       "From: A <a@example.invalid>\n"
       "Date: Sat, 26 Dec 2026 04:59:10 -0300\n"
       "Subject: [PATCH {n}/{total}] x\n\nbody\n\n"
       "Signed-off-by: A <a@example.invalid>\n---\n")


def patch(n, total, diff):
    return (HDR.format(n=n, total=total) + diff).encode()


DIFF_A = ("diff --git a/f.c b/f.c\n--- a/f.c\n+++ b/f.c\n@@ -1 +1,2 @@\n"
          " x\n+\t{ .compatible = \"goodix,gt9916r\", .data = &d },\n")
DIFF_B = ("diff --git a/g.c b/g.c\n--- a/g.c\n+++ b/g.c\n@@ -1 +1,2 @@\n"
          " y\n+#include \"mt6899-pm-domains.h\"\n")
DIFF_CREATE = (" create mode 100644 drivers/x/mt6899-pm-domains.h\n"
               "diff --git a/drivers/x/mt6899-pm-domains.h "
               "b/drivers/x/mt6899-pm-domains.h\n"
               "--- /dev/null\n+++ b/drivers/x/mt6899-pm-domains.h\n"
               "@@ -0,0 +1 @@\n+/* x */\n")


def run(entries, series=None, sha=None):
    names = [n for n, _ in entries]
    series = names if series is None else series
    sha = ({n: hashlib.sha256(d).hexdigest() for n, d in entries}
           if sha is None else sha)
    return validate(entries, series, sha)


def main():
    cases = []

    good = [("0001-a.patch", patch(1, 2, DIFF_A)),
            ("0002-b.patch", patch(2, 2, DIFF_CREATE + DIFF_B))]
    e, _ = run(good)
    cases.append(("good series PASS", e == [], e))

    dup = [("0001-a.patch", patch(1, 2, DIFF_A)),
           ("0001-b.patch", patch(1, 2, DIFF_B))]
    e, _ = run(dup)
    cases.append(("dup prefix FAIL", any("DUP-PREFIX" in x for x in e), e))

    e, _ = run(good, series=["0001-a.patch"])
    cases.append(("orphan FAIL", any("ORPHAN" in x for x in e), e))

    nohdr = [("0001-a.patch", b"From: A <a@example.invalid>\n"
              b"Subject: [PATCH] x\n\nSigned-off-by: A <a@example.invalid>\n"
              b"---\n" + DIFF_A.encode())]
    e, _ = run(nohdr)
    cases.append(("missing header FAIL",
                  sum("HEADER" in x for x in e) >= 2, e))

    dupc = [("0001-a.patch", patch(1, 2, DIFF_A)),
            ("0002-b.patch", patch(2, 2, DIFF_A))]
    e, _ = run(dupc)
    cases.append(("dup compatible FAIL",
                  any("DUP-COMPATIBLE" in x for x in e), e))

    miss = [("0001-a.patch", patch(1, 1, DIFF_B))]
    e, _ = run(miss)
    cases.append(("missing SoC header FAIL",
                  any("MISSING-HEADER" in x for x in e), e))

    e, _ = run(good, sha={"0001-a.patch": "0" * 64,
                           "0002-b.patch": "0" * 64})
    cases.append(("sha mismatch FAIL",
                  any("SHA-MISMATCH" in x for x in e), e))

    # quarantine integrity (0127-style): valid quarantine passes,
    # stale/colliding/in-series entries fail closed
    q = ("0003-q.patch", patch(3, 3, DIFF_B))
    e, _ = validate(good + [q], [n for n, _ in good],
                    {n: hashlib.sha256(d).hexdigest() for n, d in good},
                    quarantine=[q[0]])
    cases.append(("quarantine ok PASS", e == [], e))
    e, _ = validate(good, [n for n, _ in good],
                    {n: hashlib.sha256(d).hexdigest() for n, d in good},
                    quarantine=["0009-ghost.patch"])
    cases.append(("quarantine missing FAIL",
                  any("QUARANTINE-MISSING" in x for x in e), e))
    e, _ = validate(good + [("0002-q.patch", patch(2, 3, DIFF_B))],
                    [n for n, _ in good],
                    {n: hashlib.sha256(d).hexdigest() for n, d in good},
                    quarantine=["0002-q.patch"])
    cases.append(("quarantine prefix collision FAIL",
                  any("QUARANTINE-PREFIX-COLLISION" in x for x in e), e))
    e, _ = validate(good + [q], [n for n, _ in good] + [q[0]],
                    {n: hashlib.sha256(d).hexdigest() for n, d in good + [q]},
                    quarantine=[q[0], q[0]])
    cases.append(("quarantine dup/in-series/in-sha FAIL",
                  all(any(k in x for x in e) for k in
                      ("QUARANTINE-DUP", "QUARANTINE-IN-SERIES",
                       "QUARANTINE-IN-SHA")), e))

    # .compatible without leading brace (0127 pmdomain style) counts
    diff_c = ("diff --git a/f.c b/f.c\n--- a/f.c\n+++ b/f.c\n"
              "@@ -1 +1,2 @@\n x\n"
              "+\t\t.compatible = \"mediatek,mt6899-power-controller\",\n")
    e, _ = run([("0001-a.patch", patch(1, 2, diff_c)),
                ("0002-b.patch", patch(2, 2, diff_c))])
    cases.append(("dup compatible no-brace FAIL",
                  any("DUP-COMPATIBLE" in x for x in e), e))

    e, _ = run([])
    cases.append(("empty series FAIL",
                  any("EMPTY-SERIES" in x for x in e), e))

    diff_bad = ("diff --git a/../evil b/../evil\n--- a/../evil\n"
                "+++ b/../evil\n@@ -1 +1 @@\n-x\n+y\n")
    e, _ = run([("0001-a.patch", patch(1, 1, diff_bad))])
    cases.append(("bad diff path FAIL",
                  any("BAD-PATH" in x for x in e), e))

    # long commit body: '---' after line 60 but before diff is fine
    long_body = patch(1, 1, DIFF_A).replace(
        b"body\n", b"body\n" + b"detail\n" * 80)
    e, w = run([("0001-a.patch", long_body)])
    cases.append(("long body PASS + placeholder-from WARN",
                  e == [] and any("PLACEHOLDER-FROM" in x for x in w),
                  e + w))

    # malformed / duplicate SHA256SUMS lines raise (main -> FAIL rc1)
    import tempfile
    for label, content in (("malformed", "xyz 0001-a.patch\n"),
                           ("duplicate", "0" * 64 + "  0001-a.patch\n"
                            + "0" * 64 + "  0001-a.patch\n")):
        with tempfile.TemporaryDirectory() as td:
            pathlib.Path(td, "SHA256SUMS").write_text(content)
            try:
                load_dir(td)
                ok = False
            except ValueError:
                ok = True
        cases.append((f"sha {label} FAIL", ok, []))

    stale = patch(1, 1, DIFF_A).replace(
        b"---\n", b"---\n f.c | 9 +\n 1 file changed, 9 insertions(+)\n\n")
    e, w = run([("0001-a.patch", stale)])
    cases.append(("diffstat mismatch WARN",
                  e == [] and any("DIFFSTAT-MISMATCH" in x for x in w),
                  e + w))

    failed = 0
    for name, ok, errs in cases:
        print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f" {errs}"))
        failed += 0 if ok else 1
    print(f"{'PASS' if not failed else 'FAIL'}: {len(cases)-failed}/{len(cases)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
