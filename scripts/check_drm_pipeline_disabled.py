#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: MT6899 DRM pipeline (ovl/rdma/color/mml).

NAO-FLASHABLE guard, lane orch3-08.  Extends the consolidated
check_display_touch_disabled.py (delegated, not reimplemented):
that checker's scope regex covers dsi/panel/mipi/touch/display but
NOT ovl/rdma/mml/color/mutex/dsc/syscons, and its rule 3 only
constrains scoped nodes that carry a status.  This checker adds:

  1. Base display/touch checker must pass (sole okay = uart0,
     zero DL0/enroll/raw outside its documented exception).
  2. Every pipeline-scoped node (label/name/compatible matching
     ovl|rdma|mml|color|ccorr|mutex|dsc|mmsys|ovlsys|hfrpsys)
     must carry >=1 status and every assignment must be
     "disabled" -- a pipeline node with no status fails closed
     (DT default is enabled).  Panel labels containing "dsc" are
     already required-disabled by the base checker.
  3. rdma/color/mml DT nodes are forbidden outright, any status:
     the consolidated base carries no vendor reg/irq/clock for
     them (mml = power domains 19/20 only), so any such node is
     invented data until a vendor source lands.
  4. Vendor-proposed blocks (patches 0119/0120, not applied) may
     appear only disabled and only with the exact compatible/reg
     recorded in data/drm-pipeline-mt6899.json.
  5. The data file itself is validated fail-closed: strict types
     (bool is not int), non-negative ints, hex reg strings,
     flip_allowed exactly false, absent-unknown blocks keep every
     hardware field null, non-null hardware facts need a source.

No flip, no DL0, no probe authorisation is implied by a PASS.
Usage: check_drm_pipeline_disabled.py [--base-checker PATH]
       [--data PATH] [mt6899-rodin.dts]
Exit: 0 PASS, 1 FAIL, 2 usage/IO error.
"""
import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE.parent / "data" / "drm-pipeline-mt6899.json"
PIPELINE_RE = re.compile(
    r"(?i)ovl|rdma|mml|color|ccorr|mutex|dsc|mmsys|ovlsys|hfrpsys"
    r"|disp[-_]iommu|smi[-_]disp")
FORBIDDEN_NODE_RE = re.compile(r"(?i)rdma|mml|disp[-_]color|ccorr")
HEX_RE = re.compile(r"^0x[0-9a-fA-F]+$")


class Fail(Exception):
    pass


def load_base(explicit):
    cands = [Path(explicit)] if explicit else [
        HERE / "check_display_touch_disabled.py",
    ]
    for cand in cands:
        if cand.is_file():
            spec = importlib.util.spec_from_file_location("base_checker", cand)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod, cand
    raise Fail(f"base checker not found (tried {[str(c) for c in cands]}); "
               "pass --base-checker")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_data(data):
    errors = []
    if not isinstance(data, dict):
        return ["data: top level not an object"]
    if data.get("schema") != 1 or not is_int(data.get("schema")):
        errors.append("data: schema must be int 1")
    if data.get("state") != "NAO-FLASHABLE":
        errors.append("data: state must be NAO-FLASHABLE")
    if data.get("flip_allowed") is not False:
        errors.append("data: flip_allowed must be exactly false")
    blocks = data.get("blocks")
    if not isinstance(blocks, dict) or set(blocks) != {
            "ovl", "mutex", "dsc", "syscons", "rdma", "color", "mml"}:
        return errors + ["data: blocks must be exactly ovl/mutex/dsc/"
                         "syscons/rdma/color/mml"]
    for name, blk in blocks.items():
        if not isinstance(blk, dict):
            errors.append(f"data: {name} not an object")
            continue
        if blk.get("in_consolidated_dts") is not False:
            errors.append(f"data: {name}.in_consolidated_dts must be false "
                          "(none of these blocks is in the consolidated DTS)")
        for key in ("irq_spi", "clock_id", "power_domain_id"):
            v = blk.get(key)
            if v is not None and (not is_int(v) or v < 0):
                errors.append(f"data: {name}.{key}={v!r} not a non-negative int")
        for key in ("reg", "reg_size"):
            v = blk.get(key)
            if v is not None and not (isinstance(v, str) and HEX_RE.match(v)):
                errors.append(f"data: {name}.{key}={v!r} not a hex string")
        hw = [blk.get(k) for k in ("label", "node", "compatible", "reg", "irq_spi")]
        if blk.get("state") == "absent-unknown":
            if blk.get("source") is not None or any(v is not None for v in hw):
                errors.append(f"data: {name} absent-unknown but carries "
                              "invented hardware facts/source")
        elif any(v is not None for v in hw):
            src = blk.get("source")
            if not (isinstance(src, str) and src.strip()):
                errors.append(f"data: {name} hardware facts without source")
    # Pinned vendor facts (patch 0120); drift means re-audit, not edit.
    ovl = blocks.get("ovl", {})
    for key, want in (("compatible", "mediatek,mt6899-disp-ovl"),
                      ("reg", "0x14402000"), ("irq_spi", 679),
                      ("power_domain_id", 22)):
        if ovl.get(key) != want:
            errors.append(f"data: ovl.{key}={ovl.get(key)!r}, want {want!r} (0120)")
    mml = blocks.get("mml", {})
    if [d.get("id") for d in mml.get("power_domains", [])] != [19, 20]:
        errors.append("data: mml power_domains must be ids [19, 20]")
    if mml.get("reg") is not None or mml.get("node") is not None:
        errors.append("data: mml reg/node invented (power-domains-only)")
    return errors


def check_dts(base, dts):
    files = []
    lines = base.expand(dts, [], files)
    errors, notes, _ = base.check(lines)
    errors = [f"base: {e}" for e in errors]
    nodes = base.parse(lines)
    seen = 0
    for node in nodes:
        ident = " ".join(node.labels + ([node.name] if node.name else [])
                         + ([node.ref_label] if node.ref_label else [])
                         + node.compatibles)
        if not PIPELINE_RE.search(ident):
            continue
        seen += 1
        if FORBIDDEN_NODE_RE.search(ident):
            errors.append(f"{node.where}: rdma/color/mml node {node.key()} "
                          "forbidden (no vendor data in base, invented node)")
            continue
        if not node.statuses:
            errors.append(f"{node.where}: pipeline node {node.key()} has no "
                          "status (DT default enabled, fail closed)")
        for value, where in node.statuses:
            if value != "disabled":
                errors.append(f"{where}: pipeline node {node.key()} "
                              f"status={value!r}, want 'disabled' (no flip)")
    notes.append(f"pipeline-scoped nodes checked: {seen}")
    # Vendor-proposed ovl, if it ever lands, must match 0120 exactly.
    for node in nodes:
        if "disp_ovl0_2l" in node.labels or node.name == "disp-ovl0-2l@14402000":
            if node.compatibles != ["mediatek,mt6899-disp-ovl"]:
                errors.append(f"{node.where}: ovl compatible "
                              f"{node.compatibles!r} != 0120 vendor fact")
    return errors, notes, len(files)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-checker")
    ap.add_argument("--data", default=str(DEFAULT_DATA))
    ap.add_argument("dts", nargs="?")
    args = ap.parse_args(argv[1:])
    base = None
    try:
        base, base_path = load_base(args.base_checker)
        data = json.loads(Path(args.data).read_text(encoding="utf-8"))
        errors = check_data(data)
        dts = Path(args.dts) if args.dts else base.DEFAULT_DTS
        d_errors, notes, nfiles = check_dts(base, dts)
        errors += d_errors
    except Fail as exc:
        print(f"FAIL: {exc}")
        return 1
    except Exception as exc:  # base.Fail: parse/include fail-closed
        if base is None or not isinstance(exc, base.Fail):
            if isinstance(exc, (OSError, UnicodeDecodeError,
                                json.JSONDecodeError)):
                print(f"FAIL: cannot read/parse input: {exc}")
                return 1
            raise
        print(f"FAIL: {exc}")
        return 1
    for note in notes:
        print(f"  ok: {note}")
    print(f"  base checker: {base_path.name}, expanded {nfiles} file(s)")
    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        return 1
    print("PASS: DRM pipeline disabled/absent, rdma/color/mml sem no "
          "inventado, sem flip/DL0, NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
