#!/usr/bin/env python3
"""sens6 checker: fail-closed, stdlib only. NAO-FLASHABLE, HW=0."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sens6_model import build_contract  # noqa: E402

HERE = Path(__file__).resolve().parent
FORBIDDEN_TRUE = {"flashable", "authorizes", "enabled", "flip", "okay",
                  "sensorhub_load", "load_firmware", "write_register",
                  "run_self_test", "dl0", "write_rodin", "proof"}


def strict_equal(a, b):
    """Exact equality: bool != int, 'false' != False, 0 != None."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def scan(node, path=""):
    errors = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in FORBIDDEN_TRUE and value is not False:
                errors.append(f"{path}.{key} must be false")
            if key == "selected" and value is not None:
                errors.append(f"{path}.selected must be null")
            errors += scan(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            errors += scan(value, f"{path}.{i}")
    return errors


def validate(contract):
    if not isinstance(contract, dict) or not contract:
        return ["contract must be a non-empty object"]
    errors = scan(contract)
    if not strict_equal(contract, build_contract()):
        errors.append("contract differs from recomputed sens6 matrix")
    return errors


def apply_patch(contract, patch):
    out = copy.deepcopy(contract)
    for path, value in patch.items():
        parts = path.split(".")
        node = out
        for part in parts[:-1]:
            node = node[int(part)] if isinstance(node, list) else node[part]
        last = parts[-1]
        if isinstance(value, dict) and value == {"__delete__": True}:
            if isinstance(node, list):
                del node[int(last)]
            else:
                del node[last]
        elif isinstance(node, list):
            node[int(last)] = value
        else:
            node[last] = value
    return out


def check_fixtures(contract, fixtures):
    errors = []
    if len(fixtures) < 12:
        errors.append("need >=12 negative fixtures")
    seen = set()
    for fixture in fixtures:
        fid = fixture.get("id")
        if not fid or fid in seen or not isinstance(fixture.get("patch"), dict) \
                or not fixture["patch"]:
            errors.append(f"bad fixture {fid!r}")
            continue
        seen.add(fid)
        try:
            mutated = apply_patch(contract, fixture["patch"])
        except Exception as exc:  # patch must land; broken patch = failure
            errors.append(f"fixture {fid} patch failed: {exc}")
            continue
        if not validate(mutated):
            errors.append(f"fixture {fid} was NOT rejected")
    return errors


def main(argv):
    try:
        contract = json.loads((HERE / "contract.json").read_text())
        fixtures = json.loads((HERE / "fixtures" / "negative.json").read_text())
    except Exception as exc:
        print(f"REJECTED unreadable input: {exc}")
        return 1
    errors = validate(contract) + check_fixtures(contract, fixtures)
    if errors:
        print("REJECTED " + "; ".join(errors))
        return 1
    s = contract["summary"]
    print(f"PASS sens6 {s['cells']} cells ({s['applicable']} applicable + "
          f"{s['non_applicable']} non_applicable), "
          f"{len(fixtures)} negative fixtures rejected, authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
