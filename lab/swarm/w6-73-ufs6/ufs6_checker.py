#!/usr/bin/env python3
"""Checker fail-closed UFS wave-6 (w6-73-ufs6) — rodin/MT6899, 7.3.

Julga offline o envelope capacidade-do-host x link-negociado
declarado: versao UFS limita gear, gear/lanes negociados cabem no
maximo do HBA, TX/RX explicam o resumo do link, a banda declarada
fecha com gear/rate/lanes, filas em uso cabem em NUTRS/NUTMRS e
feature ligada exige suporte + parametro coerente (timer do
auto-hibern8, buffer do write booster, chaves crypto em uso).
NAO-FLASHABLE, HW=0: nao abre dispositivo, nao le particao/LUN,
nao faz query, nao executa nada do manifesto. Sem escrita em UFS
em nenhuma hipotese. Campo desconhecido, tipo errado ou
contradicao de envelope = FAIL.
Uso: ufs6_checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ufs6_matrix import (  # noqa: E402
    AH_TIMER_MS_RANGE, AH_TIMER_MS_STEP, ALLOWED_SOURCES, BOOL_FIELDS,
    CRYPTO_SLOTS_RANGE, CRYPTO_VERSIONS, DEVICE, FALSE_EXACT_FIELDS,
    FORBIDDEN_KEYS, GEAR_RANGE, HW_EVIDENCE_REQUIRED, KERNEL,
    LANES_RANGE, MAX_TX_RX_GEAR_DIFF, MAX_TX_RX_LANES_DIFF,
    MBPS_PER_LANE, NUTMRS_RANGE, NUTRS_RANGE, POWER_MODES, RATES,
    SCHEMA, SECTION_KEYS, SOC, TOP_KEYS, VERSION_MAX_GEAR,
    WB_ALIGN, WB_BYTES_RANGE, WB_VERSIONS,
)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _int_in(sec, name, field, lo, hi, errs):
    """Int estrito em [lo,hi]; retorna valor ou None (com erro)."""
    v = sec.get(field)
    if not _is_int(v) or not lo <= v <= hi:
        errs.append(f"{name}.{field}: {v!r} fora de [{lo},{hi}] "
                    "(int estrito; bool/float nao contam)")
        return None
    return v


def _sections(manifest, errs):
    """Secoes com conjunto exato de chaves e bools exatos, ou None."""
    out = {}
    for name, keys in SECTION_KEYS.items():
        sec = manifest.get(name)
        if not isinstance(sec, dict) or set(sec) != keys:
            errs.append(f"{name}: exige objeto com chaves exatas "
                        f"{sorted(keys)} (fail-closed)")
            out[name] = None
            continue
        out[name] = sec
        for field in BOOL_FIELDS.get(name, ()):
            if not isinstance(sec[field], bool):
                errs.append(f"{name}.{field}: nao e bool exato")
                out[name] = None
    return out


def _check_hba(hba, errs):
    """Capacidade declarada; retorna dict de valores utilizaveis."""
    vals = {}
    version = hba["ufs_version"]
    if not isinstance(version, str) or version not in VERSION_MAX_GEAR:
        errs.append(f"hba.ufs_version: {version!r} fora da allowlist "
                    f"{sorted(VERSION_MAX_GEAR)}")
        version = None
    vals["version"] = version
    vals["max_gear"] = _int_in(hba, "hba", "max_gear",
                               GEAR_RANGE[0], GEAR_RANGE[1], errs)
    vals["max_lanes"] = _int_in(hba, "hba", "max_lanes",
                                LANES_RANGE[0], LANES_RANGE[1], errs)
    if version and vals["max_gear"] is not None and \
            vals["max_gear"] > VERSION_MAX_GEAR[version]:
        errs.append(f"hba.max_gear: {vals['max_gear']} acima do teto "
                    f"{VERSION_MAX_GEAR[version]} da versao {version}")
    if not hba["rate_a_supported"] and not hba["rate_b_supported"]:
        errs.append("hba: nenhuma serie (A/B) suportada declarada")
    # RPMB e sagrado no rodin: declarar ausencia e incoerente aqui.
    if hba["rpmb_supported"] is not True:
        errs.append("hba.rpmb_supported: exige true exato")
    vals["nutrs"] = _int_in(hba, "hba", "nutrs",
                            NUTRS_RANGE[0], NUTRS_RANGE[1], errs)
    vals["nutmrs"] = _int_in(hba, "hba", "nutmrs",
                             NUTMRS_RANGE[0], NUTMRS_RANGE[1], errs)
    # Suporte sem recurso (ou recurso sem suporte) nao prova nada.
    slots = hba["crypto_slots"]
    if hba["crypto_supported"]:
        if version and version not in CRYPTO_VERSIONS:
            errs.append(f"hba.crypto_supported: versao {version} fora "
                        "do envelope crypto declarado")
        vals["crypto_slots"] = _int_in(
            hba, "hba", "crypto_slots",
            CRYPTO_SLOTS_RANGE[0], CRYPTO_SLOTS_RANGE[1], errs)
    else:
        if not _is_int(slots) or slots != 0:
            errs.append("hba.crypto_slots: sem suporte exige 0 exato")
        vals["crypto_slots"] = 0 if _is_int(slots) else None
    wb_max = hba["wb_max_bytes"]
    if hba["write_booster_supported"]:
        if version and version not in WB_VERSIONS:
            errs.append(f"hba.write_booster_supported: versao "
                        f"{version} anterior ao envelope WB (3.1+)")
        vals["wb_max"] = _int_in(hba, "hba", "wb_max_bytes",
                                 WB_BYTES_RANGE[0],
                                 WB_BYTES_RANGE[1], errs)
        if vals["wb_max"] is not None and vals["wb_max"] % WB_ALIGN:
            errs.append("hba.wb_max_bytes: nao alinhado a 1 MiB")
    else:
        if not _is_int(wb_max) or wb_max != 0:
            errs.append("hba.wb_max_bytes: sem suporte exige 0 exato")
        vals["wb_max"] = 0 if _is_int(wb_max) else None
    return vals


def _check_link_power(link, power, hba, vals, errs):
    gear = _int_in(link, "link", "gear",
                   GEAR_RANGE[0], GEAR_RANGE[1], errs)
    lanes = _int_in(link, "link", "lanes",
                    LANES_RANGE[0], LANES_RANGE[1], errs)
    rate = link["rate"]
    if not isinstance(rate, str) or rate not in RATES:
        errs.append(f"link.rate: {rate!r} fora de A/B")
        rate = None
    elif not hba[f"rate_{rate.lower()}_supported"]:
        errs.append(f"link.rate: serie {rate} nao suportada pelo HBA")
    if gear is not None and vals["max_gear"] is not None and \
            gear > vals["max_gear"]:
        errs.append(f"link.gear: {gear} acima de hba.max_gear "
                    f"{vals['max_gear']}")
    if lanes is not None and vals["max_lanes"] is not None and \
            lanes > vals["max_lanes"]:
        errs.append(f"link.lanes: {lanes} acima de hba.max_lanes "
                    f"{vals['max_lanes']}")
    total = link["declared_total_mbps"]
    if not _is_int(total) or total <= 0:
        errs.append("link.declared_total_mbps: exige int positivo")
    elif gear is not None and lanes is not None and rate is not None:
        expect = MBPS_PER_LANE[(gear, rate)] * lanes
        if total != expect:
            errs.append(f"link.declared_total_mbps: {total} != "
                        f"{expect} (gear{gear}/{rate} x {lanes} lane(s))")
    mode = power["mode"]
    if not isinstance(mode, str) or mode not in POWER_MODES:
        errs.append(f"power.mode: {mode!r} fora do escopo HS "
                    f"{sorted(POWER_MODES)}")
    tx_g = _int_in(power, "power", "tx_gear",
                   GEAR_RANGE[0], GEAR_RANGE[1], errs)
    rx_g = _int_in(power, "power", "rx_gear",
                   GEAR_RANGE[0], GEAR_RANGE[1], errs)
    tx_l = _int_in(power, "power", "tx_lanes",
                   LANES_RANGE[0], LANES_RANGE[1], errs)
    rx_l = _int_in(power, "power", "rx_lanes",
                   LANES_RANGE[0], LANES_RANGE[1], errs)
    for label, g in (("tx_gear", tx_g), ("rx_gear", rx_g)):
        if g is not None and vals["max_gear"] is not None and \
                g > vals["max_gear"]:
            errs.append(f"power.{label}: {g} acima de hba.max_gear")
    for label, n in (("tx_lanes", tx_l), ("rx_lanes", rx_l)):
        if n is not None and vals["max_lanes"] is not None and \
                n > vals["max_lanes"]:
            errs.append(f"power.{label}: {n} acima de hba.max_lanes")
    # Assimetria TX/RX limitada e resumo do link = gargalo (min).
    if tx_g is not None and rx_g is not None:
        if abs(tx_g - rx_g) > MAX_TX_RX_GEAR_DIFF:
            errs.append("power: assimetria TX/RX de gear acima de 1")
        if gear is not None and gear != min(tx_g, rx_g):
            errs.append("link.gear: != min(tx_gear, rx_gear) "
                        "(resumo nao e o gargalo declarado)")
    if tx_l is not None and rx_l is not None:
        if abs(tx_l - rx_l) > MAX_TX_RX_LANES_DIFF:
            errs.append("power: assimetria TX/RX de lanes acima de 1")
        if lanes is not None and lanes != min(tx_l, rx_l):
            errs.append("link.lanes: != min(tx_lanes, rx_lanes)")


def _check_queues(queues, vals, errs):
    cmds = queues["outstanding_cmds"]
    if not _is_int(cmds) or cmds < 0:
        errs.append("queues.outstanding_cmds: exige int >= 0")
    elif vals["nutrs"] is not None and cmds > vals["nutrs"]:
        errs.append(f"queues.outstanding_cmds: {cmds} acima de "
                    f"hba.nutrs {vals['nutrs']} (fila nao cabe)")
    tm = queues["outstanding_task_mgmt"]
    if not _is_int(tm) or tm < 0:
        errs.append("queues.outstanding_task_mgmt: exige int >= 0")
    elif vals["nutmrs"] is not None and tm > vals["nutmrs"]:
        errs.append(f"queues.outstanding_task_mgmt: {tm} acima de "
                    f"hba.nutmrs {vals['nutmrs']}")


def _check_features(feat, hba, vals, errs):
    # Feature ligada sem suporte, ou parametro sem feature: FAIL.
    timer = feat["auto_hibern8_timer_ms"]
    if feat["auto_hibern8_enabled"]:
        if not hba["auto_hibern8_supported"]:
            errs.append("features.auto_hibern8_enabled: sem suporte "
                        "declarado no HBA")
        t = _int_in(feat, "features", "auto_hibern8_timer_ms",
                    AH_TIMER_MS_RANGE[0], AH_TIMER_MS_RANGE[1], errs)
        if t is not None and t % AH_TIMER_MS_STEP:
            errs.append("features.auto_hibern8_timer_ms: fora do "
                        f"passo de {AH_TIMER_MS_STEP} ms")
    elif not _is_int(timer) or timer != 0:
        errs.append("features.auto_hibern8_timer_ms: desligado "
                    "exige 0 exato")
    if feat["clock_scaling_enabled"]:
        if not hba["clock_scaling_supported"]:
            errs.append("features.clock_scaling_enabled: sem suporte "
                        "declarado no HBA")
        if vals["max_gear"] is not None and vals["max_gear"] < 2:
            errs.append("features.clock_scaling_enabled: sem headroom "
                        "(hba.max_gear < 2, nada p/ escalar)")
    buf = feat["wb_buffer_bytes"]
    if feat["write_booster_enabled"]:
        if not hba["write_booster_supported"]:
            errs.append("features.write_booster_enabled: sem suporte "
                        "declarado no HBA")
        b = _int_in(feat, "features", "wb_buffer_bytes",
                    WB_BYTES_RANGE[0], WB_BYTES_RANGE[1], errs)
        if b is not None:
            if b % WB_ALIGN:
                errs.append("features.wb_buffer_bytes: nao alinhado "
                            "a 1 MiB")
            if vals["wb_max"] is not None and b > vals["wb_max"]:
                errs.append(f"features.wb_buffer_bytes: {b} acima de "
                            f"hba.wb_max_bytes {vals['wb_max']}")
    elif not _is_int(buf) or buf != 0:
        errs.append("features.wb_buffer_bytes: desligado exige 0")
    keys = feat["crypto_keys_in_use"]
    if feat["crypto_enabled"]:
        if not hba["crypto_supported"]:
            errs.append("features.crypto_enabled: sem suporte "
                        "declarado no HBA")
        k = _int_in(feat, "features", "crypto_keys_in_use",
                    1, CRYPTO_SLOTS_RANGE[1], errs)
        if k is not None and vals["crypto_slots"] is not None and \
                k > vals["crypto_slots"]:
            errs.append(f"features.crypto_keys_in_use: {k} acima de "
                        f"hba.crypto_slots {vals['crypto_slots']}")
    elif not _is_int(keys) or keys != 0:
        errs.append("features.crypto_keys_in_use: desligado exige 0")


def check(manifest):
    """Retorna lista de erros (vazia = PASS). Fail-closed sempre."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: exige objeto JSON"]
    _scan_forbidden(manifest, "$", errs)
    if set(manifest) != TOP_KEYS:
        errs.append(f"topo: chaves fora do conjunto exato "
                    f"{sorted(TOP_KEYS)} (fail-closed)")
        return errs
    for field, want in (("schema", SCHEMA), ("kernel", KERNEL),
                        ("device", DEVICE), ("soc", SOC)):
        if manifest[field] != want:
            errs.append(f"{field}: {manifest[field]!r} != {want!r}")
    for field in FALSE_EXACT_FIELDS:
        if manifest[field] is not False:
            errs.append(f"{field}: exige false exato (NAO-FLASHABLE; "
                        "authorizes=false sempre)")
    hw = manifest["hw_evidence"]
    if not _is_int(hw) or hw != HW_EVIDENCE_REQUIRED:
        errs.append("hw_evidence: exige 0 exato (HW=0, lane offline)")
    synthetic, source = manifest["synthetic"], manifest["source"]
    if not isinstance(synthetic, bool):
        errs.append("synthetic: exige bool exato")
    if not isinstance(source, str) or source not in ALLOWED_SOURCES:
        errs.append(f"source: {source!r} fora da allowlist")
    elif isinstance(synthetic, bool) and \
            synthetic != (source == "synthetic_fixture"):
        errs.append("proveniencia incoerente: synthetic != "
                    "(source == synthetic_fixture)")
    secs = _sections(manifest, errs)
    if any(sec is None for sec in secs.values()):
        return errs
    vals = _check_hba(secs["hba"], errs)
    _check_link_power(secs["link"], secs["power"], secs["hba"],
                      vals, errs)
    _check_queues(secs["queues"], vals, errs)
    _check_features(secs["features"], secs["hba"], vals, errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: ufs6_checker.py MANIFESTO.json", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL ilegivel: {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for err in errs:
            print(f"FAIL {err}")
        return 1
    print("PASS envelope HBA/link UFS coerente (NAO-FLASHABLE, HW=0; "
          "nao autoriza execucao, flash nem escrita)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
