#!/usr/bin/env python3
"""Materialize the proposed 0001-0127 renumbering of patches/rodin.

Read-only on the source. Writes a NEW directory (refuses non-empty):
renumbered patches + regenerated `series` + `SHA256SUMS`, then runs the
fail-closed checker on the result. --dry-run prints series+SHA256SUMS and
the checker verdict without writing any patch file.

Map (see MAP.tsv / README.md for rationale):
  0001-0122  unchanged name and bytes
  0123 goodix  -> 0123, TRIMMED: binding enum already in 0019 and the
                  of_match entry already in 0020; only the spi_device_id
                  hunk is new. Untrimmed it cannot apply after 0019/0020
                  (its hunks are based on the pre-0019/0020 blobs).
  0124 storm   -> 0124 unchanged (subject 124/124)
  0126 storm-fix -> 0125 unchanged bytes (must follow 0124; says so itself)
  0125 pci     -> 0126 unchanged bytes (independent)
  0123 pmdomain -> 0127, format-patch header synthesized (From/Date),
                  placed last because it is BLOCKED: it includes
                  mt6899-pm-domains.h and references mt6899_scpsys_data /
                  mt6899_hfrpsys_data / mt6899_hfrpsys_hwv_data, none of
                  which any patch in the series creates. The checker
                  therefore FAILs the full 127 until that header lands;
                  0001-0126 is the applyable prefix.
"""
import argparse
import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from check_series import validate  # noqa: E402

GOODIX_OLD = "0123-input-touchscreen-goodix-berlin-spi-add-GT9916R-comp.patch"
PMDOMAIN_OLD = "0123-pmdomain-mediatek-add-mt6899-scpsys-hfrpsys.patch"
PMDOMAIN_ALT = "0127-pmdomain-mediatek-add-mt6899-scpsys-hfrpsys.patch"  # if a lane already renamed it in place
# old name -> new name for the tail; 0001-0122 keep their names
TAIL_MAP = {
    GOODIX_OLD: GOODIX_OLD,
    "0124-input-touchscreen-goodix-berlin-add-IRQ-storm-guard.patch":
        "0124-input-touchscreen-goodix-berlin-add-IRQ-storm-guard.patch",
    "0126-input-touchscreen-goodix-berlin-storm-guard-oscillation-rearm-race.patch":
        "0125-input-touchscreen-goodix-berlin-storm-guard-oscillation-rearm-race.patch",
    "0125-pci-mediatek-gen3-mt6991-host-data.patch":
        "0126-pci-mediatek-gen3-mt6991-host-data.patch",
    PMDOMAIN_OLD: "0127-pmdomain-mediatek-add-mt6899-scpsys-hfrpsys.patch",
}


def trim_goodix(text):
    lines = text.splitlines()
    head = [l for l in lines[:3]]  # From <sha>, From:, Date:
    # extract first hunk of the goodix_berlin_spi.c diff (spi_device_id)
    start = next(i for i, l in enumerate(lines)
                 if l.startswith("diff --git")
                 and l.endswith("goodix_berlin_spi.c"))
    hunk_start = next(i for i in range(start, len(lines))
                      if lines[i].startswith("@@"))
    hunk_end = next((i for i in range(hunk_start + 1, len(lines))
                     if lines[i].startswith(("@@", "diff --git", "-- "))),
                    len(lines))
    hunk = lines[hunk_start:hunk_end]
    assert any('"+\t{ .name = "gt9916r"' in l or '{ .name = "gt9916r"' in l
               for l in hunk), "spi id hunk not found"
    out = head + [
        "Subject: [PATCH 123/127] input: touchscreen: goodix-berlin-spi: "
        "add gt9916r spi id",
        "",
        "Trimmed during the 0001-0127 renumbering: the goodix,gt9916r",
        "binding enum is already added by 0019 and the of_match entry by",
        "0020, so re-adding them here cannot apply. The only new bit in",
        "the original 0123 was the spi_device_id entry, kept below.",
        "NAO-FLASHABLE: DT node stays disabled, HW=0.",
        "",
        "Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>",
        "---",
        " drivers/input/touchscreen/goodix_berlin_spi.c | 1 +",
        " 1 file changed, 1 insertion(+)",
        "",
        "diff --git a/drivers/input/touchscreen/goodix_berlin_spi.c "
        "b/drivers/input/touchscreen/goodix_berlin_spi.c",
        "--- a/drivers/input/touchscreen/goodix_berlin_spi.c",
        "+++ b/drivers/input/touchscreen/goodix_berlin_spi.c",
    ] + hunk + ["-- ", "2.56.1", ""]
    return "\n".join(out)


def fix_pmdomain_header(text):
    lines = text.splitlines()
    assert lines[0].startswith("From: "), "unexpected pmdomain header"
    out = ["From 0000000000000000000000000000000000000000 "
           "Mon Sep 17 00:00:00 2001",
           lines[0],
           # source file mtime 2026-12-26 07:59:10 UTC
           "Date: Sat, 26 Dec 2026 04:59:10 -0300"]
    for l in lines[1:]:
        if l.startswith("Subject: [PATCH]"):
            l = l.replace("Subject: [PATCH]",
                          "Subject: [PATCH 127/127]", 1)
        if l.startswith("Signed-off-by:"):
            out += ["BLOCKED: mt6899-pm-domains.h (and the mt6899_*_data",
                    "symbols it must define) is not included in this patch",
                    "nor created by any other patch in the series; this",
                    "applies textually but cannot compile until it lands.",
                    ""]
        out.append(l)
    return "\n".join(out) + "\n"


def build(src):
    """Return list[(new_name, bytes)] in series order."""
    src = pathlib.Path(src)
    old = {p.name: p.read_bytes() for p in src.glob("*.patch")}
    if PMDOMAIN_OLD not in old and PMDOMAIN_ALT in old:
        old[PMDOMAIN_OLD] = old.pop(PMDOMAIN_ALT)
    entries = []
    for name in sorted(old):
        if name in TAIL_MAP:
            continue
        assert int(name[:4]) <= 122, f"unmapped tail patch {name}"
        entries.append((name, old[name]))
    for old_name, new_name in sorted(TAIL_MAP.items(),
                                     key=lambda kv: kv[1]):
        data = old[old_name]
        if old_name == GOODIX_OLD:
            data = trim_goodix(data.decode()).encode()
        elif old_name == PMDOMAIN_OLD:
            data = fix_pmdomain_header(data.decode()).encode()
        entries.append((new_name, data))
    entries.sort(key=lambda e: e[0])
    assert len(entries) == 127, len(entries)
    assert [int(n[:4]) for n, _ in entries] == list(range(1, 128))
    return entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="source patches/rodin directory (read-only)")
    ap.add_argument("--out", help="output directory to create")
    ap.add_argument("--dry-run", action="store_true",
                    help="print series + SHA256SUMS + checker verdict only")
    args = ap.parse_args()

    entries = build(args.src)
    series = [n for n, _ in entries]
    sha = {n: hashlib.sha256(d).hexdigest() for n, d in entries}
    errors, warnings = validate(entries, series, sha)

    if args.dry_run:
        print("== series ==")
        print("\n".join(series))
        print("== SHA256SUMS ==")
        print("\n".join(f"{sha[n]}  {n}" for n in series))
    elif args.out:
        out = pathlib.Path(args.out)
        if out.exists() and any(out.iterdir()):
            print(f"REFUSE: {out} exists and is not empty")
            return 2
        out.mkdir(parents=True, exist_ok=True)
        for n, d in entries:
            (out / n).write_bytes(d)
        (out / "series").write_text("\n".join(series) + "\n")
        (out / "SHA256SUMS").write_text(
            "\n".join(f"{sha[n]}  {n}" for n in series) + "\n")
        print(f"wrote {len(entries)} patches + series + SHA256SUMS to {out}")
    else:
        ap.error("need --out or --dry-run")

    for w in warnings:
        print(f"WARN {w}")
    for e in errors:
        print(f"FAIL {e}")
    print(f"{'FAIL' if errors else 'PASS'}: proposed 0001-0127, "
          f"errors={len(errors)}, warnings={len(warnings)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
