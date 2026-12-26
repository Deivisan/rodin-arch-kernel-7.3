#!/usr/bin/env python3
"""CLI w13-73-qemu13: check/render da spec do workflow honesto minimo.

rc 0 = PASS_DESIGN_ONLY, rc 3 = REJECTED (fail-closed). Nao executa QEMU,
nao escreve fora de --out explicito .yml/.yaml sem travessia, nao autoriza
flash. HW=0, authorizes=false em todo veredito.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qemu13_render import render, render_sha256  # noqa: E402
from qemu13_spec import Reject, load_spec_file  # noqa: E402


def verdict(ok, code, extra=None):
    out = {"lane": "w13-73-qemu13", "marker": "NAO-FLASHABLE",
           "flashable": False, "authorizes": False, "hw_proof_percent": 0,
           "probe_mt6899_proven": False,
           "verdict": "PASS_DESIGN_ONLY" if ok else "REJECTED", "code": code}
    if extra:
        out.update(extra)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=("check", "render"))
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", help="so render: arquivo .yml/.yaml de destino")
    args = ap.parse_args(argv)
    try:
        spec = load_spec_file(args.spec)
        text = render(spec)
    except Reject as exc:
        print(json.dumps(verdict(False, exc.code, {"detail": exc.detail}),
                         sort_keys=True))
        return 3
    except OSError as exc:
        print(json.dumps(verdict(False, "SPEC_UNREADABLE",
                                 {"detail": exc.__class__.__name__}),
                         sort_keys=True))
        return 3
    if args.cmd == "check":
        if args.out:
            print(json.dumps(verdict(False, "OUT_ONLY_ON_RENDER"),
                             sort_keys=True))
            return 3
        print(json.dumps(verdict(True, "OK", {
            "render_sha256": render_sha256(text),
            "render_lines": len(text.splitlines()),
            "timeout_s": spec["timeout_s"]}), sort_keys=True))
        return 0
    if args.out:
        base = os.path.basename(args.out)
        if (".." in args.out.split(os.sep)
                or not base.endswith((".yml", ".yaml"))
                or base in ("boot.yml", "vbmeta.yml")):
            print(json.dumps(verdict(False, "OUT_PATH_REJECTED"),
                             sort_keys=True))
            return 3
        if os.path.islink(args.out) or os.path.exists(args.out):
            print(json.dumps(verdict(False, "OUT_EXISTS_NO_OVERWRITE"),
                             sort_keys=True))
            return 3
        with open(args.out, "x", encoding="utf-8") as fh:
            fh.write(text)
        print(json.dumps(verdict(True, "OK", {
            "render_sha256": render_sha256(text)}), sort_keys=True))
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
