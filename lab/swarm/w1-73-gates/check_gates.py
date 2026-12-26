#!/usr/bin/env python3
"""Checker de gates G0-G5 fail-closed p/ kernel 7.3 rodin (NAO-FLASHABLE).

NAO-FLASHABLE: este lane nunca grava, flasheia, reboota nem toca em
UFS/GPT/particao. Ele so avalia um manifesto JSON de evidencias dos gates
G0-G5. Mesmo com G0-G5 todos PASS o veredito e PASS-NAO-FLASHABLE
(pronto para revisao humana), nunca uma autorizacao de flash: flash exige
OK explicito do Deivison fora deste lane.

Gates (sequenciais, timestamps nao-decrescentes G0 -> G5):
  G0 identidade/proveniencia   commit, arvore limpa, hash do artefato
  G1 estatico                  dtc + checkpatch + py_compile + unit tests
  G2 build                     mini-build de objeto/modulo, zero warnings
  G3 QEMU smoke                boot virt <=60s, marcos em ordem, sem panic
  G4 DT/hardware offline       DTB MT6899/rodin, matriz de subsistemas
  G5 revisao humana            aprovador, escopo review-only, rollback,
                               bateria >=50%, backup verificado

Fail-closed: gate ausente/extra, status != "PASS" exato, rc != 0, bool no
lugar de int, string "false"/"0", negativo, SHA malformado/zerado, chave
desconhecida, token proibido ou qualquer duvida = FAIL (exit 2).
Stdlib apenas. Sem rede, sem push, sem flash.

Uso:
  check_gates.py check --manifest manifest.json
  check_gates.py gates            # lista G0-G5 e campos exigidos (JSON)
Exit: 0 = PASS-NAO-FLASHABLE, 2 = FAIL.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

MARKER = "NAO-FLASHABLE"
VERDICT = "PASS-NAO-FLASHABLE"
LANE = "w1-73-gates"
GATE_IDS = ("G0", "G1", "G2", "G3", "G4", "G5")
MAX_QEMU_S = 60
MIN_UNIT_TESTS = 12
MIN_BATTERY = 50
APPROVER = "Deivison"
SCOPE = "review-only"
SOURCE_TREE = "rodin-arch-kernel-7.3"
REQUIRED_COMPATIBLE = ("mediatek,mt6899", "xiaomi,rodin")
REQUIRED_MILESTONES = (
    "Linux version 7.3",
    "Kernel command line:",
    "Run /init as init process",
    "W1-73-QEMU-OK",
)
# Tokens que jamais podem aparecer em qualquer string do manifesto.
# ("flash" solto nao entra: o proprio marker NAO-FLASHABLE o contem.)
FORBIDDEN_TOKENS = (
    "fastboot", "vbmeta", "vendor_boot", "boot.img", "super.img",
    "dtbo.img", "init_boot.img", "recovery.img", "preloader",
    "lk.bin", "sp_flash", "mtkclient", "brom", "/dev/block",
    "/dev/sd", "/dev/mmcblk", "/dev/nvme", "/dev/ufs",
    "dd if=", "mkfs", "sgdisk", "parted",
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
KERNEL_RE = re.compile(r"^7\.3(?:\.\d+)?(?:[-+][0-9A-Za-z.-]+)?$")

# Campos exigidos por gate (alem de status/checked_at/evidence_sha256).
GATE_FIELDS: dict[str, tuple[str, ...]] = {
    "G0": ("commit_sha", "tree_clean", "source_tree", "artifact_sha256"),
    "G1": ("dtc_rc", "checkpatch_rc", "py_compile_rc",
           "unit_tests_passed", "unit_tests_failed"),
    "G2": ("build_rc", "compiler", "config_sha256",
           "objects_built", "warnings"),
    "G3": ("qemu_rc", "elapsed_s", "milestones", "panic_count"),
    "G4": ("dtb_sha256", "compatible", "subsystems_total",
           "subsystems_passed", "reserved_memory_checked"),
    "G5": ("approver", "approval_ref", "scope", "rollback_plan_sha256",
           "battery_percent", "backup_verified"),
}
COMMON_FIELDS = ("status", "checked_at", "evidence_sha256")
TOP_FIELDS = {"marker", "flashable", "lane", "kernel_version",
              "commit_sha", "gates"}


class CheckFail(Exception):
    """Reprovacao fail-closed com motivo legivel."""


def _fail(msg: str) -> None:
    raise CheckFail(msg)


def _scan_forbidden(label: str, value: object) -> None:
    if isinstance(value, str):
        low = value.lower()
        for tok in FORBIDDEN_TOKENS:
            if tok in low:
                _fail(f"{label} contem token proibido {tok!r} ({MARKER})")
    elif isinstance(value, dict):
        for k, v in value.items():
            _scan_forbidden(f"{label}.{k}", v)
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _scan_forbidden(f"{label}[{i}]", v)


def _exact_keys(label: str, data: dict, expected: set[str]) -> None:
    keys = set(data)
    if keys != expected:
        _fail(f"{label}: campos divergem; faltando={sorted(expected - keys)} "
              f"desconhecidos={sorted(keys - expected)} (fail-closed)")


def _sha256(label: str, value: object) -> str:
    if not isinstance(value, str) or not SHA256_RE.match(value):
        _fail(f"{label}: sha256 malformado (64 hex minusculo): {value!r}")
    if len(set(value)) == 1:
        _fail(f"{label}: sha256 placeholder repetido nao e evidencia: {value!r}")
    return value


def _commit(label: str, value: object) -> str:
    if not isinstance(value, str) or not COMMIT_RE.match(value):
        _fail(f"{label}: commit_sha malformado (40 hex minusculo): {value!r}")
    if len(set(value)) == 1:
        _fail(f"{label}: commit_sha placeholder repetido nao e evidencia")
    return value


def _int(label: str, value: object, *, lo: int, hi: int | None = None) -> int:
    # bool e subclasse de int: True/False nunca valem como numero aqui.
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(f"{label}: esperado int, veio {value!r}")
    if value < lo or (hi is not None and value > hi):
        _fail(f"{label}={value} fora de [{lo},{hi if hi is not None else 'inf'}]")
    return value


def _rc0(label: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value != 0:
        _fail(f"{label}: rc deve ser int 0 exato, veio {value!r} (fail-closed)")
    return 0


def _true(label: str, value: object) -> bool:
    if value is not True:
        _fail(f"{label}: deve ser true booleano exato, veio {value!r}")
    return True


def _text(label: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip() or "\n" in value:
        _fail(f"{label}: texto vazio/invalido: {value!r}")
    return value


def _checked_at(label: str, value: object) -> datetime:
    if not isinstance(value, str) or not value.strip():
        _fail(f"{label}: checked_at ausente: {value!r}")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _fail(f"{label}: checked_at nao-ISO8601: {value!r}")
    if dt.tzinfo is None:
        _fail(f"{label}: checked_at sem timezone (fail-closed): {value!r}")
    return dt


def _gate_common(gid: str, gate: object) -> tuple[dict, datetime]:
    if not isinstance(gate, dict):
        _fail(f"{gid}: gate nao e objeto JSON: {gate!r}")
    _exact_keys(gid, gate, set(COMMON_FIELDS) | set(GATE_FIELDS[gid]))
    if gate["status"] != "PASS":
        _fail(f"{gid}: status deve ser 'PASS' exato, veio {gate['status']!r}")
    _sha256(f"{gid}.evidence_sha256", gate["evidence_sha256"])
    return gate, _checked_at(f"{gid}.checked_at", gate["checked_at"])


def _check_g0(g: dict, commit: str) -> None:
    if _commit("G0.commit_sha", g["commit_sha"]) != commit:
        _fail("G0.commit_sha diverge do commit_sha do manifesto")
    _true("G0.tree_clean", g["tree_clean"])
    if g["source_tree"] != SOURCE_TREE:
        _fail(f"G0.source_tree deve ser {SOURCE_TREE!r}, veio {g['source_tree']!r}")
    _sha256("G0.artifact_sha256", g["artifact_sha256"])


def _check_g1(g: dict) -> None:
    for f in ("dtc_rc", "checkpatch_rc", "py_compile_rc"):
        _rc0(f"G1.{f}", g[f])
    _int("G1.unit_tests_passed", g["unit_tests_passed"], lo=MIN_UNIT_TESTS)
    _int("G1.unit_tests_failed", g["unit_tests_failed"], lo=0, hi=0)


def _check_g2(g: dict) -> None:
    _rc0("G2.build_rc", g["build_rc"])
    _text("G2.compiler", g["compiler"])
    _sha256("G2.config_sha256", g["config_sha256"])
    _int("G2.objects_built", g["objects_built"], lo=1)
    _int("G2.warnings", g["warnings"], lo=0, hi=0)


def _check_g3(g: dict) -> None:
    _rc0("G3.qemu_rc", g["qemu_rc"])
    elapsed = g["elapsed_s"]
    if isinstance(elapsed, bool) or not isinstance(elapsed, (int, float)):
        _fail(f"G3.elapsed_s nao numerico: {elapsed!r}")
    if not math.isfinite(elapsed) or not (0 < elapsed <= MAX_QEMU_S):
        _fail(f"G3.elapsed_s={elapsed} fora de (0,{MAX_QEMU_S}]s (teto QEMU)")
    if g["milestones"] != list(REQUIRED_MILESTONES):
        _fail(f"G3.milestones devem ser exatamente {list(REQUIRED_MILESTONES)} "
              f"nesta ordem, veio {g['milestones']!r}")
    _int("G3.panic_count", g["panic_count"], lo=0, hi=0)


def _check_g4(g: dict) -> None:
    _sha256("G4.dtb_sha256", g["dtb_sha256"])
    compat = g["compatible"]
    if (not isinstance(compat, list) or not compat
            or not all(isinstance(c, str) and c.strip() for c in compat)):
        _fail(f"G4.compatible invalido: {compat!r}")
    for req in REQUIRED_COMPATIBLE:
        if req not in compat:
            _fail(f"G4.compatible sem {req!r}: {compat!r} (fail-closed)")
    total = _int("G4.subsystems_total", g["subsystems_total"], lo=1)
    passed = _int("G4.subsystems_passed", g["subsystems_passed"], lo=0)
    if passed != total:
        _fail(f"G4: subsistemas {passed}/{total} - matriz incompleta reprova")
    _true("G4.reserved_memory_checked", g["reserved_memory_checked"])


def _check_g5(g: dict) -> None:
    if g["approver"] != APPROVER:
        _fail(f"G5.approver deve ser {APPROVER!r}, veio {g['approver']!r}")
    _text("G5.approval_ref", g["approval_ref"])
    if g["scope"] != SCOPE:
        _fail(f"G5.scope deve ser {SCOPE!r} ({MARKER}: aprovacao aqui e so "
              f"para revisao, nunca para flash), veio {g['scope']!r}")
    _sha256("G5.rollback_plan_sha256", g["rollback_plan_sha256"])
    _int("G5.battery_percent", g["battery_percent"], lo=MIN_BATTERY, hi=100)
    _true("G5.backup_verified", g["backup_verified"])


_GATE_CHECKS = {"G1": _check_g1, "G2": _check_g2, "G3": _check_g3,
                "G4": _check_g4, "G5": _check_g5}


def validate_manifest(data: object) -> dict:
    """Valida manifesto e devolve veredito. Qualquer duvida = CheckFail."""
    if not isinstance(data, dict):
        _fail(f"manifesto nao e objeto JSON: {type(data).__name__}")
    _exact_keys("manifesto", data, TOP_FIELDS)
    _scan_forbidden("manifesto", data)
    if data["marker"] != MARKER:
        _fail(f"marker deve ser {MARKER!r}, veio {data['marker']!r}")
    if data["flashable"] is not False:
        _fail(f"flashable deve ser false booleano exato, veio "
              f"{data['flashable']!r} ({MARKER})")
    if data["lane"] != LANE:
        _fail(f"lane deve ser {LANE!r}, veio {data['lane']!r}")
    version = data["kernel_version"]
    if not isinstance(version, str) or not KERNEL_RE.match(version):
        _fail(f"kernel_version deve ser 7.3.x, veio {version!r}")
    commit = _commit("commit_sha", data["commit_sha"])
    gates = data["gates"]
    if not isinstance(gates, dict):
        _fail(f"gates nao e objeto JSON: {gates!r}")
    _exact_keys("gates", gates, set(GATE_IDS))

    parsed: dict[str, dict] = {}
    stamps: dict[str, datetime] = {}
    for gid in GATE_IDS:
        parsed[gid], stamps[gid] = _gate_common(gid, gates[gid])
    for prev, cur in zip(GATE_IDS, GATE_IDS[1:]):
        if stamps[cur] < stamps[prev]:
            _fail(f"ordem temporal violada: {cur}.checked_at < "
                  f"{prev}.checked_at (gates sao sequenciais)")
    _check_g0(parsed["G0"], commit)
    for gid, fn in _GATE_CHECKS.items():
        fn(parsed[gid])
    return {
        "verdict": VERDICT,
        "marker": MARKER,
        "flashable": False,
        "lane": LANE,
        "kernel_version": version,
        "commit_sha": commit,
        "gates": {gid: "PASS" for gid in GATE_IDS},
        "note": "G0-G5 PASS nao autoriza flash; exige OK explicito do "
                "Deivison fora deste lane.",
    }


def load_manifest(path: Path) -> dict:
    if not path.is_file() or path.is_symlink():
        _fail(f"manifesto ausente/nao-regular: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        _fail(f"manifesto ilegivel/JSON invalido: {e}")
    return validate_manifest(data)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=f"Gates G0-G5 {MARKER} fail-closed")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--manifest", required=True, type=Path)
    sub.add_parser("gates")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "gates":
            print(json.dumps({
                "marker": MARKER, "lane": LANE, "verdict_on_pass": VERDICT,
                "gates": {gid: list(COMMON_FIELDS) + list(GATE_FIELDS[gid])
                          for gid in GATE_IDS},
            }, indent=2))
            return 0
        result = load_manifest(args.manifest)
        print(json.dumps(result, indent=2))
        return 0
    except CheckFail as e:
        print(f"FAIL {MARKER}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
