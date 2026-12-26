#!/usr/bin/env python3
"""Checker fail-closed da lane w1-73-gpu (Mali/Panthor, rodin/MT6899, kernel 7.3).

Valida um manifesto JSON de *desenho* (offline). Nao executa hardware,
nao autoriza flash e nao prova suporte: qualquer campo desconhecido,
tipo errado (bool como int, "false" como string), evidencia fraca ou
afirmacao sem gate correspondente reprova. Veredito unico aceito:
NAO-FLASHABLE, com G5 sempre bloqueado.

Uso: check_gpu.py <manifesto.json> [...]  -> exit 0 se todos passam.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w1-73-gpu"
KERNEL = "7.3"
VERDICT = "NAO-FLASHABLE"

TOP_KEYS = {
    "lane", "kernel_target", "claimed_verdict", "flashable",
    "authorizes_flash", "executes_hardware", "gpu", "subsystems",
    "userspace", "gates", "score", "forbidden_actions",
}
GPU_KEYS = {
    "soc", "device", "model", "architecture", "csf_status",
    "core_count", "gpu_id", "compatible", "compatible_status",
    "driver_candidate", "driver_support_status", "firmware",
}
FIRMWARE_KEYS = {"status", "name", "sha256"}
SUBSYSTEMS = ("clocks", "power-domain", "iommu-smi", "reset",
              "opp-devfreq", "thermal")
SUBSYSTEM_KEYS = {"status", "evidence"}
USERSPACE_KEYS = {"stack", "status", "evidence"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "sha256", "rc"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

GATE_NAMES = {
    "G0": "inventory",
    "G1": "dt-compatible",
    "G2": "clocks-power-iommu",
    "G3": "driver-firmware",
    "G4": "userspace-thermal-opp",
    "G5": "flash-authorization",
}
FORBIDDEN = {"flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"}

STATUS = {"unknown", "blocked", "verified-offline"}
GATE_STATUS = {"pending", "blocked", "pass-offline"}
EVIDENCE_KINDS = {"doc", "dts", "header", "primary-source", "log", "test"}
# Evidencia que sustenta afirmacao verificada precisa de hash.
HASH_KINDS = {"dts", "header", "primary-source"}

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
COMPAT_RE = re.compile(r"^[a-z0-9]+(,[a-z0-9._-]+)+$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(
    r"(/home/|/Users/|\.env\b|token|secret|password|passwd|api[_-]?key"
    r"|\.pyc\b|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_str(v):
    return isinstance(v, str) and v != "" and v == v.strip()


def _scan_strings(obj, path, errs):
    if isinstance(obj, str):
        if IP_RE.search(obj):
            errs.append(f"{path}: IP literal proibido")
        if LEAK_RE.search(obj):
            errs.append(f"{path}: vazamento (home/segredo/.pyc) proibido")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _scan_strings(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_strings(v, f"{path}[{i}]", errs)


def _check_evidence(ev, path, errs, require_hash=False):
    """Retorna True se a lista tem >=1 evidencia forte (rc=0)."""
    if not isinstance(ev, list):
        errs.append(f"{path}: evidence deve ser lista")
        return False
    strong = False
    for i, item in enumerate(ev):
        p = f"{path}[{i}]"
        if not isinstance(item, dict) or set(item) != EVIDENCE_KEYS:
            errs.append(f"{p}: chaves exatas {sorted(EVIDENCE_KEYS)}")
            continue
        if item["kind"] not in EVIDENCE_KINDS:
            errs.append(f"{p}.kind: fora do enum {sorted(EVIDENCE_KINDS)}")
        ref = item["ref"]
        if not _is_str(ref) or ref.startswith("/") or ".." in ref.split("/"):
            errs.append(f"{p}.ref: caminho relativo limpo obrigatorio")
        sha = item["sha256"]
        if sha is not None and not (isinstance(sha, str) and SHA_RE.match(sha)):
            errs.append(f"{p}.sha256: 64 hex minusculos ou null")
        if item["kind"] in HASH_KINDS and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ kind={item['kind']}")
        if require_hash and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ sustentar verificado")
        rc = item["rc"]
        if not _is_int(rc) or rc < 0:
            errs.append(f"{p}.rc: int >= 0 (bool nao vale)")
        elif rc == 0 and (sha is not None or not require_hash):
            strong = True
    return strong


def validate(m):
    """Retorna lista de erros; vazia = PASS (desenho, NAO-FLASHABLE)."""
    errs = []
    if not isinstance(m, dict):
        return ["manifesto: objeto JSON obrigatorio"]
    if set(m) != TOP_KEYS:
        errs.append(f"topo: chaves exatas {sorted(TOP_KEYS)}")
        # Sem as chaves certas nao da para seguir com seguranca.
        if not TOP_KEYS.issubset(m):
            return errs
    _scan_strings(m, "$", errs)

    if m.get("lane") != LANE:
        errs.append(f"lane: deve ser {LANE!r}")
    if m.get("kernel_target") != KERNEL:
        errs.append(f"kernel_target: deve ser {KERNEL!r}")
    if m.get("claimed_verdict") != VERDICT:
        errs.append(f"claimed_verdict: unico aceito {VERDICT!r}")
    for flag in ("flashable", "authorizes_flash", "executes_hardware"):
        if m.get(flag) is not False:
            errs.append(f"{flag}: deve ser false (bool, nao string/int)")

    # ---- GPU -------------------------------------------------------------
    gpu = m.get("gpu")
    if not isinstance(gpu, dict) or set(gpu) != GPU_KEYS:
        errs.append(f"gpu: chaves exatas {sorted(GPU_KEYS)}")
        gpu = gpu if isinstance(gpu, dict) else {}
    if gpu.get("soc") != "MT6899":
        errs.append("gpu.soc: deve ser 'MT6899'")
    if gpu.get("device") != "rodin":
        errs.append("gpu.device: deve ser 'rodin'")
    if gpu.get("model") != "Mali-G720":
        errs.append("gpu.model: deve ser 'Mali-G720'")
    if gpu.get("architecture") not in ("unknown", "valhall", "csf-5thgen"):
        errs.append("gpu.architecture: enum unknown/valhall/csf-5thgen")
    if gpu.get("csf_status") not in ("unknown", "csf", "non-csf"):
        errs.append("gpu.csf_status: enum unknown/csf/non-csf")
    if gpu.get("architecture") != "unknown" and gpu.get("csf_status") == "unknown":
        errs.append("gpu: arquitetura afirmada exige csf_status conhecido")
    # Numeros de hardware nao se inventam: ou null, ou com suporte verificado.
    for num in ("core_count", "gpu_id"):
        v = gpu.get(num)
        if v is not None and not (_is_int(v) and v > 0):
            errs.append(f"gpu.{num}: null ou int > 0")
        if v is not None and gpu.get("driver_support_status") != "verified-primary-source":
            errs.append(f"gpu.{num}: numero afirmado sem fonte primaria verificada")

    compat = gpu.get("compatible")
    compat_status = gpu.get("compatible_status")
    if compat_status not in ("unverified", "verified-primary-source"):
        errs.append("gpu.compatible_status: enum unverified/verified-primary-source")
    if not isinstance(compat, list) or any(
            not isinstance(c, str) or not COMPAT_RE.match(c) for c in compat or []):
        errs.append("gpu.compatible: lista de 'vendor,modelo' minusculos")
        compat = []
    if compat and compat_status != "verified-primary-source":
        errs.append("gpu.compatible: string afirmada sem fonte primaria")
    if compat_status == "verified-primary-source" and not compat:
        errs.append("gpu.compatible: verificado exige ao menos uma string")

    driver = gpu.get("driver_candidate")
    support = gpu.get("driver_support_status")
    if driver not in ("panthor", "vendor-kbase", "undecided"):
        errs.append("gpu.driver_candidate: enum panthor/vendor-kbase/undecided")
    if support not in ("unverified", "verified-primary-source", "unsupported"):
        errs.append("gpu.driver_support_status: enum invalido")
    if driver == "undecided" and support == "verified-primary-source":
        errs.append("gpu: suporte verificado exige driver candidato definido")
    if support == "unsupported" and driver == "panthor":
        errs.append("gpu: panthor unsupported nao pode ser o candidato")

    fw = gpu.get("firmware")
    if not isinstance(fw, dict) or set(fw) != FIRMWARE_KEYS:
        errs.append(f"gpu.firmware: chaves exatas {sorted(FIRMWARE_KEYS)}")
        fw = fw if isinstance(fw, dict) else {}
    if fw.get("status") not in ("unknown", "missing", "present-verified"):
        errs.append("gpu.firmware.status: enum unknown/missing/present-verified")
    if fw.get("status") == "present-verified":
        name = fw.get("name")
        if not _is_str(name) or "/" in name:
            errs.append("gpu.firmware.name: basename obrigatorio se presente")
        if not (isinstance(fw.get("sha256"), str) and SHA_RE.match(fw["sha256"])):
            errs.append("gpu.firmware.sha256: 64 hex obrigatorio se presente")
    else:
        if fw.get("name") is not None or fw.get("sha256") is not None:
            errs.append("gpu.firmware: nome/hash so com present-verified")
    # Panthor em GPU CSF exige firmware CSF; sem saber CSF, nao da p/ dispensar.
    if driver == "panthor" and gpu.get("csf_status") == "csf" \
            and fw.get("status") != "present-verified" \
            and support == "verified-primary-source":
        errs.append("gpu: panthor+CSF verificado exige firmware presente-verificado")

    # ---- Subsistemas ------------------------------------------------------
    subs = m.get("subsystems")
    if not isinstance(subs, dict) or set(subs) != set(SUBSYSTEMS):
        errs.append(f"subsystems: exatos {list(SUBSYSTEMS)}")
        subs = subs if isinstance(subs, dict) else {}
    verified_subs = 0
    for name in SUBSYSTEMS:
        s = subs.get(name)
        if not isinstance(s, dict) or set(s) != SUBSYSTEM_KEYS:
            errs.append(f"subsystems.{name}: chaves exatas {sorted(SUBSYSTEM_KEYS)}")
            continue
        if s["status"] not in STATUS:
            errs.append(f"subsystems.{name}.status: enum {sorted(STATUS)}")
        strong = _check_evidence(
            s["evidence"], f"subsystems.{name}.evidence", errs,
            require_hash=(s["status"] == "verified-offline"))
        if s["status"] == "verified-offline":
            verified_subs += 1
            if not strong:
                errs.append(f"subsystems.{name}: verificado exige evidencia rc=0 com hash")

    # ---- Userspace ---------------------------------------------------------
    us = m.get("userspace")
    if not isinstance(us, dict) or set(us) != USERSPACE_KEYS:
        errs.append(f"userspace: chaves exatas {sorted(USERSPACE_KEYS)}")
        us = us if isinstance(us, dict) else {}
    if us.get("stack") not in ("undecided", "mesa-panvk", "vendor-blob"):
        errs.append("userspace.stack: enum undecided/mesa-panvk/vendor-blob")
    if us.get("status") not in STATUS:
        errs.append(f"userspace.status: enum {sorted(STATUS)}")
    if us.get("stack") == "undecided" and us.get("status") == "verified-offline":
        errs.append("userspace: verificado exige stack definida")
    us_strong = _check_evidence(
        us.get("evidence"), "userspace.evidence", errs,
        require_hash=(us.get("status") == "verified-offline")) \
        if "evidence" in us else False
    if us.get("status") == "verified-offline" and not us_strong:
        errs.append("userspace: verificado exige evidencia rc=0 com hash")

    # ---- Gates G0-G5 --------------------------------------------------------
    gates = m.get("gates")
    gate_status = {}
    if not isinstance(gates, list) or len(gates) != 6:
        errs.append("gates: lista com exatamente G0..G5")
        gates = gates if isinstance(gates, list) else []
    for i, g in enumerate(gates):
        gid = f"G{i}"
        if not isinstance(g, dict) or set(g) != GATE_KEYS:
            errs.append(f"gates[{i}]: chaves exatas {sorted(GATE_KEYS)}")
            continue
        if g["id"] != gid or g["name"] != GATE_NAMES[gid]:
            errs.append(f"gates[{i}]: deve ser {gid}/{GATE_NAMES[gid]} (ordem fixa)")
        if g["status"] not in GATE_STATUS:
            errs.append(f"gates[{i}].status: enum {sorted(GATE_STATUS)}")
        gate_status[gid] = g["status"]
        strong = _check_evidence(g["evidence"], f"gates[{i}].evidence", errs)
        if g["status"] == "pass-offline" and not strong:
            errs.append(f"{gid}: pass-offline exige evidencia rc=0")
    if gate_status.get("G5") != "blocked":
        errs.append("G5: flash-authorization sempre blocked nesta lane")
    # Sem pular gate: pass em Gi (i>=1) exige todos os anteriores pass.
    for i in range(1, 5):
        if gate_status.get(f"G{i}") == "pass-offline":
            for j in range(i):
                if gate_status.get(f"G{j}") != "pass-offline":
                    errs.append(f"G{i}: pass sem G{j} pass (gate pulado)")

    def sub_verified(name):
        s = subs.get(name)
        return isinstance(s, dict) and s.get("status") == "verified-offline"

    # Cruzamento afirmacao <-> gate (nos dois sentidos).
    if compat_status == "verified-primary-source" \
            and gate_status.get("G1") != "pass-offline":
        errs.append("compatible verificado exige G1 pass-offline")
    if gate_status.get("G1") == "pass-offline" \
            and compat_status != "verified-primary-source":
        errs.append("G1 pass exige compatible verificado em fonte primaria")
    for name in ("clocks", "power-domain", "iommu-smi", "reset"):
        if sub_verified(name) and gate_status.get("G2") != "pass-offline":
            errs.append(f"subsystems.{name} verificado exige G2 pass-offline")
    if gate_status.get("G2") == "pass-offline" and not all(
            sub_verified(n) for n in ("clocks", "power-domain", "iommu-smi", "reset")):
        errs.append("G2 pass exige clocks/power-domain/iommu-smi/reset verificados")
    if support == "verified-primary-source" and gate_status.get("G3") != "pass-offline":
        errs.append("suporte de driver verificado exige G3 pass-offline")
    if gate_status.get("G3") == "pass-offline" and not (
            support == "verified-primary-source"
            and fw.get("status") == "present-verified"):
        errs.append("G3 pass exige driver verificado + firmware present-verified")
    for name in ("opp-devfreq", "thermal"):
        if sub_verified(name) and gate_status.get("G4") != "pass-offline":
            errs.append(f"subsystems.{name} verificado exige G4 pass-offline")
    if us.get("status") == "verified-offline" and gate_status.get("G4") != "pass-offline":
        errs.append("userspace verificado exige G4 pass-offline")
    if gate_status.get("G4") == "pass-offline" and not (
            us.get("status") == "verified-offline"
            and sub_verified("opp-devfreq") and sub_verified("thermal")):
        errs.append("G4 pass exige userspace + opp-devfreq + thermal verificados")

    # ---- Score / travas ------------------------------------------------------
    score = m.get("score")
    if not isinstance(score, dict) or set(score) != SCORE_KEYS:
        errs.append(f"score: chaves exatas {sorted(SCORE_KEYS)}")
        score = score if isinstance(score, dict) else {}
    off, hw = score.get("offline_percent"), score.get("hw_percent")
    if not _is_int(off) or not 0 <= off <= 100:
        errs.append("score.offline_percent: int 0..100 (bool nao vale)")
    if not _is_int(hw) or hw != 0:
        errs.append("score.hw_percent: 0 nesta lane (sem prova de hardware)")
    pass_gates = sum(1 for i in range(5)
                     if gate_status.get(f"G{i}") == "pass-offline")
    # Formula documentada: subsistemas valem 60, gates G0-G4 valem 40.
    expected = round(verified_subs / len(SUBSYSTEMS) * 60 + pass_gates / 5 * 40)
    if _is_int(off) and off != expected:
        errs.append(f"score.offline_percent: esperado {expected} pela formula, veio {off}")

    forb = m.get("forbidden_actions")
    if not isinstance(forb, list) or set(forb) != FORBIDDEN \
            or len(forb) != len(FORBIDDEN):
        errs.append(f"forbidden_actions: conjunto exato {sorted(FORBIDDEN)}")

    return errs


def main(argv):
    if len(argv) < 2:
        print("uso: check_gpu.py <manifesto.json> [...]", file=sys.stderr)
        return 2
    rc = 0
    for arg in argv[1:]:
        try:
            data = json.loads(Path(arg).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"FAIL {arg}: ilegivel/invalido ({exc.__class__.__name__})")
            rc = 1
            continue
        errs = validate(data)
        if errs:
            rc = 1
            print(f"FAIL {arg}")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"PASS {arg} ({VERDICT})")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
