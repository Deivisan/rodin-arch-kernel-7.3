#!/usr/bin/env python3
"""w12-73-gpu12 fail-closed checker: Panfrost/PanVK design (offline).

Mali-G720 is a 6.6 reference only; firmware must be null. Nothing here
claims Panfrost/PanVK supports this GPU, authorizes flash, or runs HW.
Stdlib only.
"""
import json, re, sys
from pathlib import Path

SUBSYSTEMS = [
    "panfrost-scope", "panvk-scope", "generation-fit", "kernel-uapi-fit",
    "mesa-build-config", "shader-compiler-fit", "firmware-null-policy",
    "fallback-reference",
]
GATE_SUBS = {
    "G1": ["panfrost-scope", "generation-fit"],
    "G2": ["panvk-scope", "kernel-uapi-fit"],
    "G3": ["mesa-build-config", "shader-compiler-fit"],
    "G4": ["firmware-null-policy", "fallback-reference"],
}
GATE_NAMES = {
    "G0": "inventory-panfrost-panvk-design",
    "G1": "panfrost-generation-source",
    "G2": "panvk-uapi-source",
    "G3": "mesa-shader-source",
    "G4": "firmware-null-fallback",
    "G5": "flash-authorization",
}
# Numeric kinds allowed per subsystem (only when verified-offline).
NUMERIC_KINDS = {
    "panfrost-scope": {"driver-version-major"},
    "panvk-scope": {"vulkan-version-major"},
    "generation-fit": {"gpu-generation"},
    "kernel-uapi-fit": {"uapi-version"},
    "mesa-build-config": {"build-option-count"},
    "shader-compiler-fit": {"shader-stage-count"},
    "firmware-null-policy": set(),  # firmware is null: no numbers, ever
    "fallback-reference": {"reference-kernel-major"},
}
# Verification dependencies: subsystem -> must already be verified.
DEPS = {
    "panvk-scope": ["generation-fit"],
    "kernel-uapi-fit": ["panfrost-scope"],
    "mesa-build-config": ["panvk-scope"],
    "shader-compiler-fit": ["generation-fit"],
    "fallback-reference": ["generation-fit"],
}
TOP = {"schema","lane","verdict","flashable","authorizes_flash",
       "executes_hardware","hw_percent","offline_percent","target",
       "firmware","driver_design","subsystems","gates","locks"}
LOCKS = {"no_flash","no_reboot","no_ufs_write","no_playback_dl0",
         "firmware_null","g720_reference_only_6_6"}
SHA = re.compile(r"^[0-9a-f]{64}$")
LEAK = [re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
        re.compile(r"/home/"), re.compile(r"\.pyc\b"),
        re.compile(r"(?i)(password|secret|token)\s*[:=]")]

def _is_int(v): return isinstance(v, int) and not isinstance(v, bool)

def _scan(obj, errs, path="$"):
    if isinstance(obj, str):
        for pat in LEAK:
            if pat.search(obj):
                errs.append(f"leak:{path}")
    elif isinstance(obj, dict):
        for k, v in obj.items(): _scan(v, errs, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj): _scan(v, errs, f"{path}[{i}]")

def validate(m):
    errs = []
    if not isinstance(m, dict):
        return ["manifest:not-object"]
    if set(m) != TOP:
        errs.append(f"top-keys:{sorted(set(m) ^ TOP)}")
    if m.get("schema") != "gpu12-manifest-v1": errs.append("schema")
    if m.get("lane") != "w12-73-gpu12": errs.append("lane")
    if m.get("verdict") != "NAO-FLASHABLE": errs.append("verdict")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        if m.get(k) is not False: errs.append(f"{k}:must-be-false")
    if not _is_int(m.get("hw_percent")) or m.get("hw_percent") != 0:
        errs.append("hw_percent:must-be-0")
    if "firmware" in m and m["firmware"] is not None:
        errs.append("firmware:must-be-null")

    t = m.get("target")
    if not isinstance(t, dict) or set(t) != {
            "device","soc","design_kernel","gpu_reference","reference_kernel"}:
        errs.append("target:keys")
    else:
        if t["device"] != "rodin": errs.append("target.device")
        if t["soc"] != "MT6899": errs.append("target.soc")
        if t["design_kernel"] != "7.3": errs.append("target.design_kernel")
        if t["gpu_reference"] != "Mali-G720": errs.append("target.gpu_reference")
        if t["reference_kernel"] != "6.6":
            errs.append("target.reference_kernel:must-be-6.6")

    locks = m.get("locks")
    if not isinstance(locks, dict) or set(locks) != LOCKS:
        errs.append("locks:keys")
    elif any(v is not True for v in locks.values()):
        errs.append("locks:must-all-be-true")

    subs = m.get("subsystems")
    status = {}
    if not isinstance(subs, list) or len(subs) != len(SUBSYSTEMS):
        errs.append("subsystems:count")
        subs = subs if isinstance(subs, list) else []
    for i, s in enumerate(subs):
        if not isinstance(s, dict) or set(s) != {
                "id","status","evidence","numeric_claims"}:
            errs.append(f"subsystem[{i}]:keys"); continue
        sid = s["id"]
        if i < len(SUBSYSTEMS) and sid != SUBSYSTEMS[i]:
            errs.append(f"subsystem[{i}]:order:{sid}")
        if sid in status: errs.append(f"subsystem:duplicate:{sid}")
        status[sid] = s["status"]
        if s["status"] not in ("unknown", "verified-offline"):
            errs.append(f"{sid}:status")
        claims = s["numeric_claims"]
        if not isinstance(claims, list):
            errs.append(f"{sid}:numeric_claims:not-list"); claims = []
        if claims and s["status"] != "verified-offline":
            errs.append(f"{sid}:numeric-without-verified")
        for c in claims:
            if not isinstance(c, dict) or set(c) != {"kind","value","unit"}:
                errs.append(f"{sid}:claim-keys"); continue
            if c["kind"] not in NUMERIC_KINDS.get(sid, set()):
                errs.append(f"{sid}:claim-kind:{c['kind']}")
            if not _is_int(c["value"]) or c["value"] < 0:
                errs.append(f"{sid}:claim-value")
            if not isinstance(c["unit"], str) or not c["unit"]:
                errs.append(f"{sid}:claim-unit")
        ev = s["evidence"]
        if s["status"] == "verified-offline":
            if not isinstance(ev, dict) or set(ev) != {"source","sha256","rc"}:
                errs.append(f"{sid}:evidence-keys")
            else:
                src = ev["source"]
                if (not isinstance(src, str) or not src or src.startswith("/")
                        or ".." in src.split("/")):
                    errs.append(f"{sid}:evidence-source")
                if not isinstance(ev["sha256"], str) or not SHA.match(ev["sha256"]):
                    errs.append(f"{sid}:evidence-sha256")
                if not _is_int(ev["rc"]) or ev["rc"] != 0:
                    errs.append(f"{sid}:evidence-rc")
        elif ev is not None:
            errs.append(f"{sid}:evidence-without-verified")
    for sid, deps in DEPS.items():
        if status.get(sid) == "verified-offline":
            for d in deps:
                if status.get(d) != "verified-offline":
                    errs.append(f"dep:{sid}-requires-{d}")

    gates = m.get("gates")
    gstatus = {}
    if not isinstance(gates, list) or len(gates) != 6:
        errs.append("gates:count"); gates = gates if isinstance(gates, list) else []
    for i, g in enumerate(gates):
        gid = f"G{i}"
        if not isinstance(g, dict) or set(g) != {"id","name","status"}:
            errs.append(f"gate[{i}]:keys"); continue
        if g["id"] != gid: errs.append(f"gate[{i}]:order")
        if g["name"] != GATE_NAMES.get(g["id"]): errs.append(f"{gid}:name")
        if g["status"] not in ("pass-offline","pending","blocked"):
            errs.append(f"{gid}:status")
        gstatus[g["id"]] = g["status"]
    if gstatus.get("G0") != "pass-offline": errs.append("G0:must-pass-offline")
    if gstatus.get("G5") != "blocked": errs.append("G5:must-be-blocked")
    for i in range(1, 5):
        if gstatus.get(f"G{i}") == "pass-offline" and \
                gstatus.get(f"G{i-1}") != "pass-offline":
            errs.append(f"G{i}:skips-G{i-1}")
    for gid, members in GATE_SUBS.items():
        allv = all(status.get(s) == "verified-offline" for s in members)
        if gstatus.get(gid) == "pass-offline" and not allv:
            errs.append(f"{gid}:pass-without-subsystems")
        if allv and gstatus.get(gid) != "pass-offline":
            errs.append(f"{gid}:subsystems-verified-gate-not-pass")

    d = m.get("driver_design")
    if not isinstance(d, dict) or set(d) != {
            "panfrost_status","panvk_status","applicability","fallback"}:
        errs.append("driver_design:keys")
    else:
        allv = len(status) == 8 and all(
            v == "verified-offline" for v in status.values())
        g4 = gstatus.get("G4") == "pass-offline"
        for k in ("panfrost_status", "panvk_status"):
            if d[k] not in ("unknown","unverified","verified-supported"):
                errs.append(f"driver_design.{k}")
            if d[k] == "verified-supported" and not (g4 and allv):
                errs.append(f"driver_design.{k}:without-G4")
        if d["applicability"] not in ("undecided","unknown","applicable-verified",
                                      "not-applicable-verified"):
            errs.append("driver_design.applicability")
        if d["applicability"].endswith("-verified") and not (g4 and allv):
            errs.append("driver_design.applicability:without-G4")
        if d["fallback"] != "panthor-reference-6.6-only":
            errs.append("driver_design.fallback")

    verified = sum(1 for v in status.values() if v == "verified-offline")
    gpass = sum(1 for i in range(5) if gstatus.get(f"G{i}") == "pass-offline")
    expect = round(verified / 8 * 60 + gpass / 5 * 40)
    if not _is_int(m.get("offline_percent")) or m.get("offline_percent") != expect:
        errs.append(f"offline_percent:expect-{expect}")
    _scan(m, errs)
    return errs

def _no_dup(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj: raise ValueError(f"duplicate-key:{k}")
        obj[k] = v
    return obj

def main(argv):
    if len(argv) != 2:
        print("usage: gpu12_check.py <manifest.json>"); return 2
    try:
        m = json.loads(Path(argv[1]).read_text(), object_pairs_hook=_no_dup)
    except Exception as e:
        print(f"FAIL parse:{e}"); return 1
    errs = validate(m)
    if errs:
        print("FAIL " + "; ".join(errs)); return 1
    print(f"PASS offline={m['offline_percent']}% hw=0% NAO-FLASHABLE")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
