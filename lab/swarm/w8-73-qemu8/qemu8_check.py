#!/usr/bin/env python3
"""qemu8 CLI: audita workflow de smoke QEMU. rc 0=honesto, 3=rejeitado.

Uso:
  python3 qemu8_check.py <workflow.yml> [--json]
  python3 qemu8_check.py --fixtures fixtures/
Nao executa QEMU. NAO-FLASHABLE, HW=0, authorizes=false.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qemu8_audit import audit_text  # noqa: E402


def _fixtures(directory):
    manifest = json.loads(
        (Path(directory) / "manifest.json").read_text(encoding="utf-8"))
    entries = manifest.get("fixtures")
    if not isinstance(entries, list) or not entries:
        print(json.dumps({"ok": False, "reasons": ["MANIFEST_INVALID"],
                          "authorizes": False}))
        return 3
    results, all_ok = [], True
    for entry in entries:
        path = Path(directory) / entry["file"]
        verdict = audit_text(path.read_text(encoding="utf-8"))
        match = verdict["ok"] is entry["ok"] and (
            entry.get("code") is None or entry["code"] in verdict["reasons"])
        all_ok = all_ok and match
        results.append({"file": entry["file"], "expected_ok": entry["ok"],
                        "expected_code": entry.get("code"), "match": match,
                        **verdict})
    print(json.dumps({"ok": all_ok, "count": len(results),
                      "authorizes": False, "hw_proof_percent": 0,
                      "results": results}, indent=2))
    return 0 if all_ok else 3


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", nargs="?")
    parser.add_argument("--fixtures")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.fixtures:
        return _fixtures(args.fixtures)
    if not args.workflow:
        parser.error("workflow ou --fixtures obrigatorio")
    path = Path(args.workflow)
    if not path.is_file() or path.is_symlink():
        print(json.dumps({"ok": False, "verdict": "REJECTED_FALSE_SMOKE",
                          "reasons": ["WORKFLOW_NOT_REGULAR_FILE"],
                          "authorizes": False, "hw_proof_percent": 0}))
        return 3
    verdict = audit_text(path.read_text(encoding="utf-8", errors="replace"))
    if args.json:
        print(json.dumps(verdict, indent=2))
    else:
        print(f"{verdict['verdict']} reasons={','.join(verdict['reasons'])} "
              f"authorizes=false hw=0")
    return 0 if verdict["ok"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
