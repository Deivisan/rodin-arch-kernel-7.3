#!/usr/bin/env python3
"""Checker fail-closed LVTS (w1-73-therm, Linux 7.3, rodin/MT6899, HW0).

Julga um bundle JSON de evidencia/proposta de coleta termica somente-
leitura. NAO-FLASHABLE: nao abre sysfs/DT, nao escreve trip/governor/
cur_state, nao habilita zona/cooler e nao inventa canal LVTS (segue
disabled, channel=null). `authorizes_flip` e sempre False, inclusive
em PASS estrutural. Multi-erro: acumula todos os bloqueios.
Uso: checker.py BUNDLE.json (exit 0=estrutural ok, 1=bloqueado,
2=entrada ilegivel/ausente, tambem fail-closed).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_MODES, ALLOWED_OPS, CALIBRATION_KEYS, DEVICE, FORBIDDEN_KEYS,
    FORBIDDEN_OPS, KERNEL, LVTS_KEYS, LVTS_STATUSES, MAX_RATE_MC_PER_S,
    MIN_SAMPLES, MODES, OFFSET_MAX_MC, OFFSET_MIN_MC, OP_KEYS, PROOF_KEYS,
    PROOF_SOURCES, READING_KEYS, SCHEMA, SOC, SYNTHETIC_SOURCE,
    TEMP_MAX_MC, TEMP_MIN_MC, TOP_KEYS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SHELL_META = set(";&|$`\\'\"<>\n\r\t *?[]{}()!#~")
TARGET_RES = {
    "read_sysfs_temp": re.compile(
        r"^/sys/class/thermal/thermal_zone\d+/temp$"),
    "read_sysfs_type": re.compile(
        r"^/sys/class/thermal/thermal_zone\d+/type$"),
    "read_hwmon_temp": re.compile(
        r"^/sys/class/hwmon/hwmon\d+/temp\d+_input$"),
    "read_cooling_state": re.compile(
        r"^/sys/class/thermal/cooling_device\d+/(max_state|type)$"),
    # Dump do no DT: caminho devicetree contendo lvts ou thermal.
    "dump_dt_lvts": re.compile(
        r"^/(proc/device-tree|sys/firmware/devicetree/base)"
        r"(/[a-z0-9_,.@+-]+)*/(lvts|thermal)[a-z0-9_,.@+-]*"
        r"(/[a-z0-9_,.@+-]+)*$"),
}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_forbidden(obj, path, block):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                block("non_string_key")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                block("forbidden_key")
            _scan_forbidden(v, f"{path}.{k}", block)
    elif isinstance(obj, list):
        for v in obj:
            _scan_forbidden(v, path, block)


def _check_ops(ops, mode, block):
    if not isinstance(ops, list):
        block("operations_not_list")
        return
    if mode == "atual" and ops:
        block("atual_must_have_no_operations")
    for raw in ops:
        if not isinstance(raw, dict):
            block("operation_not_object")
            continue
        if set(raw) - OP_KEYS:
            block("operation_unknown_key")
        op = raw.get("op")
        if op in FORBIDDEN_OPS:
            block("operation_forbidden")
            continue
        if op not in ALLOWED_OPS:
            block("operation_not_allowlisted")
            continue
        if raw.get("mode") not in ALLOWED_MODES:
            block("operation_mode_not_readonly")
        target = raw.get("target")
        if not isinstance(target, str) or not target:
            block("operation_target_missing")
        elif any(c in SHELL_META for c in target) or ".." in target:
            block("operation_target_metachar_or_traversal")
        elif not TARGET_RES[op].match(target):
            block("operation_target_outside_allowlist")
        if op == "dump_dt_lvts":
            if raw.get("hash_algo") != "sha256":
                block("dt_dump_hash_algo_not_sha256")
            hashes = raw.get("hashes")
            if (not isinstance(hashes, list) or len(hashes) < 2
                    or not all(isinstance(h, str) and SHA256_RE.match(h)
                               for h in hashes)):
                block("dt_dump_hashes_need_double_sha256")
            elif len(set(hashes)) != 1:
                block("dt_dump_hashes_divergent")
            rc = raw.get("read_count")
            if not _is_int(rc) or rc < 2:
                block("dt_dump_read_count_invalid")
            elif isinstance(hashes, list) and rc != len(hashes):
                block("dt_dump_read_count_mismatch")
        elif {"hash_algo", "hashes", "read_count"} & set(raw):
            block("hash_fields_only_for_dt_dump")


def check(bundle):
    """Retorna dict structural_ok/blockers/flip_blockers/authorizes_flip."""
    b, flip = [], []

    def block(code):
        if code not in b:
            b.append(code)

    def flip_block(code):
        if code not in flip:
            flip.append(code)

    if not isinstance(bundle, dict):
        return {"structural_ok": False, "blockers": ["bundle_not_object"],
                "flip_blockers": ["hw0_lane_never_authorizes_flip"],
                "authorizes_flip": False}
    _scan_forbidden(bundle, "$", block)
    if set(bundle) - TOP_KEYS:
        block("unknown_top_key")
    if bundle.get("schema") != SCHEMA:
        block("schema_mismatch")
    if bundle.get("kernel") != KERNEL:
        block("kernel_mismatch")
    if bundle.get("device") != DEVICE:
        block("device_mismatch")
    if bundle.get("soc") != SOC:
        block("soc_mismatch")
    # bool estrito: "false"/0/1 nao sao False (fail-closed anti-bloqueio).
    if bundle.get("flashable") is not False:
        block("bundle_claims_flashable_or_invalid")
    if bundle.get("authorizes_flip") is not False:
        block("bundle_claims_authorizes_flip_or_invalid")
    synthetic = bundle.get("synthetic")
    if not isinstance(synthetic, bool):
        block("synthetic_not_bool")
        synthetic = False
    mode = bundle.get("mode")
    if mode not in MODES:
        block("mode_unknown")
    if mode == "desenho_sintetico" and synthetic is not True:
        block("desenho_must_be_synthetic")
    if mode == "atual" and synthetic is not False:
        block("atual_must_not_be_synthetic")
    if synthetic:
        flip_block("desenho_sintetico_nao_e_mapa_do_rodin")

    # --- LVTS: estado/canal/prova --------------------------------------
    lvts = bundle.get("lvts")
    channel = None
    if not isinstance(lvts, dict):
        block("lvts_missing")
        lvts = {}
    else:
        if set(lvts) - LVTS_KEYS:
            block("lvts_unknown_key")
        status = lvts.get("status")
        if status not in LVTS_STATUSES:
            block("lvts_status_unknown")
        channel = lvts.get("channel")
        if status in ("disabled", "unknown"):
            flip_block(f"lvts_{status}")
            if channel is not None:
                block("lvts_disabled_or_unknown_with_channel")
        elif status == "okay":
            if not _is_int(channel) or channel < 0:
                block("lvts_okay_without_valid_channel")
            proof = lvts.get("proof")
            if not isinstance(proof, dict) or not proof:
                block("lvts_channel_proof_missing")
            else:
                if set(proof) - PROOF_KEYS:
                    block("proof_unknown_key")
                src = proof.get("source")
                if synthetic and src == SYNTHETIC_SOURCE:
                    pass  # desenho: prova sintetica declarada, sem flip
                elif src not in PROOF_SOURCES:
                    block("lvts_channel_proof_source_untrusted")
                if proof.get("synthetic") is True and not synthetic:
                    block("synthetic_proof_in_real_bundle")
                ref = proof.get("reference")
                if not isinstance(ref, str) or not ref \
                        or any(c in SHELL_META for c in ref):
                    block("lvts_channel_proof_reference_invalid")
                if not synthetic and proof.get("hw_validated") is not True:
                    block("lvts_channel_not_hw_validated")
        if mode == "atual" and status == "okay":
            block("atual_lvts_must_not_be_okay")

    _check_ops(bundle.get("operations"), mode, block)

    # --- calibracao ------------------------------------------------------
    cal = bundle.get("calibration")
    offset = None
    if cal is not None:
        if not isinstance(cal, dict):
            block("calibration_not_object")
            cal = {}
        if set(cal) - CALIBRATION_KEYS:
            block("calibration_unknown_key")
        offset = cal.get("offset_mc")
        if not _is_int(offset) or not (OFFSET_MIN_MC <= offset <= OFFSET_MAX_MC):
            block("calibration_offset_invalid")
            offset = None
        src = cal.get("source")
        if synthetic and src == SYNTHETIC_SOURCE:
            pass
        elif src not in PROOF_SOURCES:
            block("calibration_source_untrusted")
        ref = cal.get("reference")
        if not isinstance(ref, str) or not ref \
                or any(c in SHELL_META for c in ref):
            block("calibration_reference_invalid")

    # --- leituras --------------------------------------------------------
    readings = bundle.get("readings")
    if not isinstance(readings, list):
        block("readings_not_list")
        readings = []
    if mode == "atual" and readings:
        block("atual_must_have_no_readings")
    if readings and len(readings) < MIN_SAMPLES:
        block("readings_insufficient")
    if readings and offset is None:
        block("readings_without_calibration_offset")
    prev = None
    for r in readings:
        if not isinstance(r, dict):
            block("reading_not_object")
            continue
        if set(r) - READING_KEYS:
            block("reading_unknown_key")
        if channel is not None and r.get("channel") != channel:
            block("reading_channel_mismatch")
        if channel is None and r.get("channel") is not None:
            block("reading_channel_without_lvts_channel")
        ts, raw_mc, temp = r.get("ts_ms"), r.get("raw_mc"), r.get("temp_mc")
        if not _is_int(temp) or not (TEMP_MIN_MC <= temp <= TEMP_MAX_MC):
            block("reading_temp_out_of_range")
        if not _is_int(raw_mc):
            block("reading_raw_invalid")
        elif offset is not None and _is_int(temp) \
                and temp != raw_mc + offset:
            block("reading_temp_not_raw_plus_offset")
        if not _is_int(ts) or ts < 0:
            block("reading_ts_invalid")
        elif prev is not None:
            if ts <= prev[0]:
                block("reading_ts_not_monotonic")
            elif _is_int(temp) and _is_int(prev[1]):
                rate = abs(temp - prev[1]) * 1000 // (ts - prev[0])
                if rate > MAX_RATE_MC_PER_S:
                    block("reading_thermal_rate_implausible")
        if _is_int(ts):
            prev = (ts, temp)

    flip_block("hw0_lane_never_authorizes_flip")
    return {"structural_ok": not b, "blockers": b, "flip_blockers": flip,
            "authorizes_flip": False}


def main(argv):
    if len(argv) != 2:
        print("uso: checker.py <bundle.json>", file=sys.stderr)
        return 2
    try:
        data = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(json.dumps({"structural_ok": False,
                          "blockers": [f"unreadable_input:{exc}"],
                          "authorizes_flip": False}))
        return 2
    bundle = data.get("bundle", data) if isinstance(data, dict) else data
    result = check(bundle)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["structural_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
