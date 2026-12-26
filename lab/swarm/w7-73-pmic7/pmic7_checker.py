#!/usr/bin/env python3
"""Checker fail-closed pmic7: fluxo evdev mtk-pmic-keys (offline).

Valida a descricao + trace sintetico: identidade hw66 (event2,
KEY 114/115/116) nao transfere para 7.3, numero de event nao e
estavel, press/release pareados, framing SYN_REPORT, sem autorepeat
(value 2), sem stuck-key, long-press/chord derivados conferidos
celula a celula, claims de bind/wakeup/reboot/shutdown/evtest 7.3
sempre false. Verdict maximo BLOCKED; authorizes=false sempre.
Uso: pmic7_checker.py doc.json [--json]  (exit 0=PASS, 1=FAIL, 2=uso/IO)
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pmic7_model as m  # noqa: E402

SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _exact(obj, keys, where, err):
    if not isinstance(obj, dict) or set(obj) != keys:
        err.append(f"SCHEMA: {where} chaves != {sorted(keys)}")
        return False
    return True


def _check_trace(trace, err):
    if not isinstance(trace, list):
        err.append("SCHEMA: trace deve ser lista")
        return
    if len(trace) > m.MAX_EVENTS:
        err.append(f"TRACE: mais de {m.MAX_EVENTS} eventos")
        return
    held, prev_t, since_syn, frame_codes, frame_t = {}, None, 0, set(), None
    for i, ev in enumerate(trace):
        if not _exact(ev, m.EVENT_KEYS, f"trace[{i}]", err):
            continue
        t, typ, code, val = ev["t_ms"], ev["type"], ev["code"], ev["value"]
        if not m.is_int(t) or not 0 <= t <= m.MAX_TRACE_MS:
            err.append(f"TRACE: t_ms invalido em trace[{i}]: {t!r}")
            continue
        if prev_t is not None and t < prev_t:
            err.append(f"TRACE: tempo nao-monotonico em trace[{i}]")
        prev_t = t
        if typ == "EV_SYN":
            if code != 0 or val != 0:
                err.append(f"SYN: SYN_REPORT deve ser code=0 value=0 em trace[{i}]")
            if since_syn == 0:
                err.append(f"SYN: SYN_REPORT sem EV_KEY no frame em trace[{i}]")
            since_syn, frame_codes, frame_t = 0, set(), None
            continue
        if typ != "EV_KEY":
            err.append(f"TRACE: type desconhecido em trace[{i}]: {typ!r}")
            continue
        if code not in m.KEYMAP:
            err.append(f"KEY: code fora de 114/115/116 em trace[{i}]: {code!r}")
            continue
        if not m.is_int(val) or val not in (0, 1):
            err.append(f"KEY: value deve ser 0/1 (autorepeat proibido) "
                       f"em trace[{i}]: {val!r}")
            continue
        if frame_t is None:
            frame_t = t
        elif t != frame_t:
            err.append(f"SYN: EV_KEY fora do t_ms do frame em trace[{i}]")
        if code in frame_codes:
            err.append(f"SYN: code repetido no mesmo frame em trace[{i}]")
        frame_codes.add(code)
        since_syn += 1
        if val == 1:
            if code in held:
                err.append(f"KEY: press duplo sem release code={code} trace[{i}]")
            held[code] = t
        else:
            if code not in held:
                err.append(f"KEY: release orfao code={code} trace[{i}]")
            held.pop(code, None)
    if trace and since_syn:
        err.append("SYN: trace termina sem SYN_REPORT (frame aberto)")
    if held:
        err.append(f"KEY: stuck-key no fim do trace: {sorted(held)}")


def validate(doc):
    """Devolve lista de erros; vazia = PASS de forma (segue BLOCKED)."""
    err = []
    if not _exact(doc, m.TOP_KEYS, "topo", err):
        return err
    if doc["schema"] != m.SCHEMA or doc["lane"] != m.LANE:
        err.append("SCHEMA: schema/lane divergente")
    if doc["kernel"] != m.KERNEL or doc["soc"] != m.SOC:
        err.append("SCHEMA: kernel/soc divergente")
    # Travas do topo: sem excecao, mesmo com documento consistente.
    if doc["verdict"] != "BLOCKED":
        err.append("TRAVA: verdict deve ser BLOCKED")
    if doc["authorizes"] is not False:
        err.append("TRAVA: authorizes deve ser false (bool)")
    if doc["flashable"] is not False:
        err.append("TRAVA: flashable deve ser false (bool)")
    if not m.is_int(doc["hw_executado"]) or doc["hw_executado"] != 0:
        err.append("TRAVA: hw_executado deve ser int 0")
    gates = doc["gates"]
    if not isinstance(gates, dict) or set(gates) != set(m.GATES) \
            or any(v != "NAO-RODADO" for v in gates.values()):
        err.append("TRAVA: gates devem ser exatamente os 6 NAO-RODADO")

    dev = doc["device"]
    if _exact(dev, m.DEVICE_KEYS, "device", err):
        if dev["name"] != m.DEVICE_NAME:
            err.append("DEVICE: name deve ser mtk-pmic-keys")
        if dev["evdev_node_hw66"] != "event2":
            err.append("DEVICE: evdev_node_hw66 deve ser event2")
        if dev["node_number_stable"] is not False:
            err.append("DEVICE: numero de event nao e estavel; "
                       "node_number_stable deve ser false")
        if dev["keymap"] != {str(k): v for k, v in m.KEYMAP.items()}:
            err.append("DEVICE: keymap deve ser 114/115/116 exato")
        if dev["ev_types"] != m.EV_TYPES:
            err.append("DEVICE: ev_types deve ser [EV_KEY, EV_SYN] exato")

    estado = doc["estado"]
    if estado not in ("SEM_CAPTURA_73", "TRACE_SINTETICO"):
        err.append(f"ESTADO: desconhecido: {estado!r}")
    evd = doc["evidence"]
    if _exact(evd, m.EVIDENCE_KEYS, "evidence", err):
        if evd["source"] != "hw66":
            err.append("EVIDENCIA: source deve ser hw66 (hw73 com HW=0, "
                       "binding/datasheet nao apresentam evento)")
        if evd["transfers_to_73"] is not False:
            err.append("EVIDENCIA: hw66 nao transfere para 7.3")
        want_prov = "nenhuma" if estado == "SEM_CAPTURA_73" else "sintetico_forma"
        if evd["trace_provenance"] != want_prov:
            err.append(f"EVIDENCIA: trace_provenance deve ser {want_prov} "
                       f"para estado {estado} (sintetico nao e captura)")
        if not isinstance(evd["sha256"], str) or not SHA_RE.match(evd["sha256"]):
            err.append("EVIDENCIA: sha256 deve ser 64 hex minusculo")

    pol = doc["policy"]
    if _exact(pol, m.POLICY_KEYS, "policy", err):
        if pol["long_press_ms"] != m.LONG_PRESS_MS or not m.is_int(pol["long_press_ms"]):
            err.append(f"POLICY: long_press_ms deve ser {m.LONG_PRESS_MS}")
        if pol["chord_window_ms"] != m.CHORD_WINDOW_MS or not m.is_int(pol["chord_window_ms"]):
            err.append(f"POLICY: chord_window_ms deve ser {m.CHORD_WINDOW_MS}")
        if pol["autorepeat_allowed"] is not False:
            err.append("POLICY: autorepeat_allowed deve ser false "
                       "(sem EV_REP neste dispositivo)")

    claims = doc["claims"]
    if _exact(claims, m.CLAIMS_KEYS, "claims", err):
        for k in sorted(m.CLAIMS_KEYS):
            if claims[k] is not False:
                err.append(f"CLAIM: {k} deve ser false (nada alegado em 7.3)")

    trace = doc["trace"]
    if estado == "SEM_CAPTURA_73" and trace != []:
        err.append("ESTADO: SEM_CAPTURA_73 exige trace vazio")
    if estado == "TRACE_SINTETICO" and trace == []:
        err.append("ESTADO: TRACE_SINTETICO exige trace nao-vazio")
    _check_trace(trace, err)

    exp = doc["expected"]
    if _exact(exp, m.EXPECTED_KEYS, "expected", err) and isinstance(trace, list) \
            and all(isinstance(e, dict) and set(e) == m.EVENT_KEYS
                    and e.get("type") in ("EV_KEY", "EV_SYN")
                    and m.is_int(e.get("t_ms")) and m.is_int(e.get("value"))
                    and e.get("code") in (*m.KEYS, 0) for e in trace):
        if exp != m.derive(trace):
            err.append(f"EXPECTED: derivado diverge: {m.derive(trace)}")
    return err


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("doc")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        text = Path(args.doc).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"ERRO-IO: {exc}", file=sys.stderr)
        return 2
    try:
        doc = m.load_strict(text)
    except ValueError as exc:
        errors = [f"JSON: {exc}"]
    else:
        errors = validate(doc)
    verdict = "PASS" if not errors else "FAIL"
    if args.json:
        print(json.dumps({"verdict": verdict, "authorizes": False,
                          "flashable": False, "hw_executado": 0,
                          "errors": errors}, ensure_ascii=False))
    else:
        print(f"{verdict} {args.doc} (BLOCKED, authorizes=false, HW=0)")
        for e in errors:
            print(f"  - {e}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
