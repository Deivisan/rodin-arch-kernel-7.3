#!/usr/bin/env python3
"""Checker fail-closed w8-73-net8 (offline, nao executa nada).

Valida manifestos de series temporais sinteticas de contadores/carrier
para o desenho de rede do Linux 7.3 em rodin/MT6899. Passar NAO autoriza
executar, mudar rede nem flash: authorizes=false sempre, HW=0.

Uso:
  net8_checker.py                 # valida fixtures/ (pass-* PASS, fail-* FAIL)
  net8_checker.py arq.json [...]  # cada arquivo deve ser um manifesto PASS
Saida: 0 PASS, 1 FAIL, 2 entrada ilegivel (tambem fail-closed).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net8_matrix as M  # noqa: E402

_IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_MAC = re.compile(r"\b[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}\b")
_HOME = "/" + "home" + "/"
_META = set("*?;`$|&<>\n\r\t ")


def _is_int(v):
    return type(v) is int  # bool e subclasse de int: rejeitado


def _scan(node, errs, where="$"):
    """Chaves proibidas, authorizes* verdadeiro e identidade em string."""
    if isinstance(node, dict):
        for k, v in node.items():
            if not isinstance(k, str):
                errs.append(f"{where}: chave nao-string")
                continue
            if k in M.FORBIDDEN_KEYS:
                errs.append(f"{where}.{k}: chave proibida")
            if (k.startswith("authorizes") or k in ("flashable",
                    "executes_hardware")) and v is not False:
                errs.append(f"{where}.{k}: deve ser false exato")
            _scan(v, errs, f"{where}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _scan(v, errs, f"{where}[{i}]")
    elif isinstance(node, str):
        if _IPV4.search(node) or _MAC.search(node) or _HOME in node:
            errs.append(f"{where}: identidade embutida em string")
        if any(c in _META for c in node):
            errs.append(f"{where}: metacaractere/espaco em string")


def _exact_keys(obj, keys, errs, where):
    if not isinstance(obj, dict):
        errs.append(f"{where}: deve ser objeto")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj) ^ keys)} fora do schema")
        return False
    return True


def compute_declared(samples):
    """Deriva o declarado da serie; delta so dentro do mesmo epoch."""
    d = dict(samples=len(samples), epochs=0, carrier_flaps=0,
             rx_bytes_delta=0, tx_bytes_delta=0, dropped_delta=0,
             errors_delta=0, drop_ratio_ppm=0)
    if not samples:
        return d
    d["epochs"] = samples[-1]["epoch"] + 1
    rx_pkt = tx_pkt = 0
    for prev, cur in zip(samples, samples[1:]):
        if cur["carrier"] != prev["carrier"]:
            d["carrier_flaps"] += 1
        if cur["epoch"] != prev["epoch"]:
            continue  # fronteira de reset: nada e somado atraves dela
        d["rx_bytes_delta"] += cur["rx_bytes"] - prev["rx_bytes"]
        d["tx_bytes_delta"] += cur["tx_bytes"] - prev["tx_bytes"]
        d["dropped_delta"] += (cur["rx_dropped"] - prev["rx_dropped"]
                               + cur["tx_dropped"] - prev["tx_dropped"])
        d["errors_delta"] += (cur["rx_errors"] - prev["rx_errors"]
                              + cur["tx_errors"] - prev["tx_errors"])
        rx_pkt += cur["rx_packets"] - prev["rx_packets"]
        tx_pkt += cur["tx_packets"] - prev["tx_packets"]
    denom = rx_pkt + tx_pkt + d["dropped_delta"]
    d["drop_ratio_ppm"] = (d["dropped_delta"] * 1_000_000 // denom
                           if denom > 0 else 0)
    return d


def _check_trace(trace, errs, where):
    if not _exact_keys(trace, M.TRACE_KEYS, errs, where):
        return None
    iface, kind, mtu = trace["iface"], trace["kind"], trace["mtu"]
    if iface not in M.IFACE_KIND:
        errs.append(f"{where}.iface: fora da allowlist")
        return None
    if kind != M.IFACE_KIND[iface]:
        errs.append(f"{where}.kind: {iface} exige {M.IFACE_KIND[iface]}")
    if not _is_int(mtu) or not (M.MTU_MIN <= mtu <= M.MTU_MAX):
        errs.append(f"{where}.mtu: inteiro em [{M.MTU_MIN},{M.MTU_MAX}]")
        mtu = M.MTU_MAX
    samples = trace["samples"]
    if not isinstance(samples, list) or not (
            M.MIN_SAMPLES <= len(samples) <= M.MAX_SAMPLES):
        errs.append(f"{where}.samples: lista de {M.MIN_SAMPLES}..{M.MAX_SAMPLES}")
        return None
    ok = True
    for i, s in enumerate(samples):
        w = f"{where}.samples[{i}]"
        if not _exact_keys(s, M.SAMPLE_KEYS, errs, w):
            ok = False
            continue
        for f in ("t_ms", "epoch", *M.COUNTERS):
            if not _is_int(s[f]) or s[f] < 0:
                errs.append(f"{w}.{f}: inteiro >= 0 (bool nao conta)")
                ok = False
        if s["carrier"] not in M.CARRIERS:
            errs.append(f"{w}.carrier: up/down provado, unknown nao prova")
            ok = False
        if s["event"] not in M.EVENTS:
            errs.append(f"{w}.event: fora da allowlist")
            ok = False
    if not ok:
        return None
    first = samples[0]
    if first["epoch"] != 0 or first["event"] != "none":
        errs.append(f"{where}: primeira amostra epoch=0 event=none")
    suspended = False
    last_flap_t = None
    for prev, cur in zip(samples, samples[1:]):
        w = f"{where} t={cur['t_ms']}"
        dt = cur["t_ms"] - prev["t_ms"]
        if dt < M.MIN_INTERVAL_MS:
            errs.append(f"{w}: t_ms nao estritamente crescente (>={M.MIN_INTERVAL_MS}ms)")
        if dt > M.MAX_GAP_MS and cur["event"] not in ("resume", "reenumerate"):
            errs.append(f"{w}: gap >{M.MAX_GAP_MS}ms sem resume/reenumerate")
        # epoch: +1 exatamente nos eventos de reset, nunca fora deles
        depoch = cur["epoch"] - prev["epoch"]
        if depoch not in (0, 1):
            errs.append(f"{w}: epoch salta {depoch}")
        if (depoch == 1) != (cur["event"] in M.EPOCH_EVENTS):
            errs.append(f"{w}: epoch+1 <=> event reset/reenumerate")
        if depoch == 0:
            for c in M.COUNTERS:
                if cur[c] < prev[c]:
                    errs.append(f"{w}: contador {c} regrediu sem reset/epoch")
            if prev["carrier"] == cur["carrier"] == "down":
                for c in M.COUNTERS:
                    if cur[c] != prev[c]:
                        errs.append(f"{w}: {c} mexeu com carrier down/down")
            for direction in ("rx", "tx"):
                pkt = cur[f"{direction}_packets"] - prev[f"{direction}_packets"]
                byt = cur[f"{direction}_bytes"] - prev[f"{direction}_bytes"]
                if pkt == 0 and byt != 0:
                    errs.append(f"{w}: {direction}_bytes sem pacotes")
                if pkt > 0 and not (M.MIN_FRAME_BYTES * pkt <= byt
                                    <= (mtu + M.MIN_FRAME_BYTES) * pkt):
                    errs.append(f"{w}: {direction} bytes/pacote fora de "
                                f"[{M.MIN_FRAME_BYTES}, mtu+{M.MIN_FRAME_BYTES}]")
        # carrier/evento coerentes
        flipped = cur["carrier"] != prev["carrier"]
        if flipped:
            if last_flap_t is not None and cur["t_ms"] - last_flap_t < M.FLAP_DEBOUNCE_MS:
                errs.append(f"{w}: flap storm (<{M.FLAP_DEBOUNCE_MS}ms entre transicoes)")
            last_flap_t = cur["t_ms"]
            allowed = ({"carrier_up", "resume", "reenumerate"}
                       if cur["carrier"] == "up"
                       else {"carrier_down", "suspend", "reenumerate", "reset"})
            if cur["event"] not in allowed:
                errs.append(f"{w}: transicao p/ {cur['carrier']} com event {cur['event']}")
        elif cur["event"] in ("carrier_up", "carrier_down"):
            errs.append(f"{w}: event {cur['event']} sem transicao de carrier")
        if cur["event"] == "suspend" and cur["carrier"] != "down":
            errs.append(f"{w}: suspend exige carrier down")
        if suspended and cur["event"] not in ("resume", "reenumerate", "none"):
            errs.append(f"{w}: {cur['event']} durante suspend sem resume")
        if suspended and cur["carrier"] == "up" and cur["event"] not in (
                "resume", "reenumerate"):
            errs.append(f"{w}: carrier up durante suspend")
        if cur["event"] == "suspend":
            suspended = True
        elif cur["event"] in ("resume", "reenumerate"):
            if cur["event"] == "resume" and not suspended:
                errs.append(f"{w}: resume sem suspend anterior")
            suspended = False
    declared = trace["declared"]
    if _exact_keys(declared, M.DECLARED_KEYS, errs, f"{where}.declared"):
        for k, v in declared.items():
            if not _is_int(v) or v < 0:
                errs.append(f"{where}.declared.{k}: inteiro >= 0")
        derived = compute_declared(samples)
        if declared != derived:
            errs.append(f"{where}.declared: {declared} != derivado {derived} "
                        "(subdeclarar drop e FAIL, nao qualidade)")
        return derived
    return None


def check_manifest(manifest):
    """Retorna lista de erros; vazia = PASS (no papel, sem autorizar)."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: deve ser objeto JSON"]
    _scan(manifest, errs)
    if not _exact_keys(manifest, M.TOP_KEYS, errs, "$"):
        return errs
    exact = {"schema": M.SCHEMA, "kernel": M.KERNEL, "device": M.DEVICE,
             "soc": M.SOC, "verdict": M.VERDICT, "mode": M.MODE}
    for k, v in exact.items():
        if manifest[k] != v:
            errs.append(f"$.{k}: exige {v!r}")
    if not _is_int(manifest["hw_percent"]) or manifest["hw_percent"] != 0:
        errs.append("$.hw_percent: lane offline prova 0 de hardware")
    for f in M.FALSE_FLAGS:
        if manifest[f] is not False:
            errs.append(f"$.{f}: false exato (0/\"false\" nao contam)")
    ref = manifest["reference_66"]
    if _exact_keys(ref, M.REFERENCE_KEYS, errs, "$.reference_66"):
        if not _is_int(ref["usb_ecm_acm_drops"]) or ref["usb_ecm_acm_drops"] != 0:
            errs.append("$.reference_66.usb_ecm_acm_drops: referencia 6.6 = 0")
        if ref["proves_73"] is not False:
            errs.append("$.reference_66.proves_73: 6.6 nao prova 7.3")
    ctl = manifest["control_channel"]
    if _exact_keys(ctl, M.CONTROL_KEYS, errs, "$.control_channel"):
        if ctl["kind"] != "acm" or ctl["counted_as_net"] is not False \
                or not _is_int(ctl["drops_attributed"]) \
                or ctl["drops_attributed"] != 0:
            errs.append("$.control_channel: ACM e controle, nao conta como "
                        "rede nem recebe drop de rede")
    traces = manifest["traces"]
    derived_by_iface = {}
    if not isinstance(traces, list) or not (
            M.MIN_TRACES <= len(traces) <= M.MAX_TRACES):
        errs.append(f"$.traces: lista de {M.MIN_TRACES}..{M.MAX_TRACES}")
        traces = traces if isinstance(traces, list) else []
    seen = []
    for i, trace in enumerate(traces):
        if isinstance(trace, dict) and isinstance(trace.get("iface"), str):
            if trace["iface"] in seen:
                errs.append(f"$.traces[{i}]: iface duplicada")
            seen.append(trace["iface"])
        derived = _check_trace(trace, errs, f"$.traces[{i}]")
        if derived is not None and isinstance(trace, dict):
            derived_by_iface[trace.get("iface")] = derived
    if M.REQUIRED_IFACE not in seen:
        errs.append(f"$.traces: {M.REQUIRED_IFACE} (ECM) obrigatoria")
    summary = manifest["summary"]
    if _exact_keys(summary, M.SUMMARY_KEYS, errs, "$.summary") \
            and len(derived_by_iface) == len(traces) and traces:
        total_dropped = sum(d["dropped_delta"] for d in derived_by_iface.values())
        expected = {
            "traces": len(traces),
            "total_flaps": sum(d["carrier_flaps"] for d in derived_by_iface.values()),
            "total_dropped_delta": total_dropped,
            "any_drop": total_dropped > 0,
            "ecm_zero_drop_in_trace":
                derived_by_iface.get(M.REQUIRED_IFACE, {}).get("dropped_delta") == 0,
        }
        for k in ("traces", "total_flaps", "total_dropped_delta"):
            if not _is_int(summary[k]):
                errs.append(f"$.summary.{k}: inteiro (bool nao conta)")
        for k in ("any_drop", "ecm_zero_drop_in_trace"):
            if type(summary[k]) is not bool:
                errs.append(f"$.summary.{k}: bool exato")
        if summary != expected:
            errs.append(f"$.summary: {summary} != derivado {expected}")
    return errs


def main(argv):
    here = Path(__file__).resolve().parent
    if argv:
        rc = 0
        for name in argv:
            try:
                data = json.loads(Path(name).read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                print(f"FAIL-ILEGIVEL {name}: {exc}")
                return 2
            errs = check_manifest(data)
            print(("PASS " if not errs else "FAIL ") + name)
            for e in errs:
                print(f"  - {e}")
            rc = rc or (1 if errs else 0)
        return rc
    fixtures = sorted((here / "fixtures").glob("*.json"))
    if not fixtures:
        print("FAIL sem fixtures")
        return 2
    rc = 0
    for path in fixtures:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"FAIL-ILEGIVEL {path.name}: {exc}")
            return 2
        errs = check_manifest(data)
        want_pass = path.name.startswith("pass-")
        ok = (not errs) == want_pass
        print(f"{'OK  ' if ok else 'ERRO'} {path.name}: "
              f"{'PASS' if not errs else 'FAIL'} (esperado "
              f"{'PASS' if want_pass else 'FAIL'})")
        if not ok:
            rc = 1
            for e in errs:
                print(f"  - {e}")
    print(f"{len(fixtures)} fixtures, rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
