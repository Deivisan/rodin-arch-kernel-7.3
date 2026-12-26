#!/usr/bin/env python3
"""Checker fail-closed de janela de observacao do modem (w3-73-modem3).

Julga um manifesto JSON de *observacao* somente-leitura do modem no
rodin (MT6899, Linux 7.3): janela/amostragem limitada, fontes e
contadores de metadado, grafo de transicoes de estado do MD sem
auto-restart, limiar sem wakelock/power-vote e relatorio com tempo
relativo. NAO-FLASHABLE: nao abre canal, nao reseta o MD, nao le
particao, nao executa nada do manifesto. Duvida, campo desconhecido,
tipo errado, ciclo no grafo ou identidade = FAIL.
Uso: checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel/ausente).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_INCLUDE, ALLOWED_ON_THRESHOLD, ALLOWED_REPORT_FORMATS,
    ALLOWED_TRANSITIONS, ALLOWED_TRIGGERS, COUNTER_KEYS, COUNTER_POLICY,
    FORBIDDEN_COUNTERS, FORBIDDEN_INCLUDE, FORBIDDEN_KEYS,
    FORBIDDEN_TRIGGERS, MAX_COUNTERS, MAX_DURATION_S,
    MAX_EXCEPTION_THRESHOLD, MAX_INTERVAL_S, MAX_SAMPLES, MAX_SOURCES,
    MAX_TRANSITIONS, MIN_DURATION_S, MIN_INTERVAL_S, REPORT_KEYS,
    REQUIRED_INCLUDE, REQUIRED_SOURCES, SCHEMA, SOURCE_KEYS,
    SOURCE_POLICY, STATES, THRESHOLD_KEYS, TOP_KEYS, TRANSITION_KEYS,
    WINDOW_KEYS,
)


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (conteudo/identidade)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _exact_keys(raw, keys, where, errs):
    if not isinstance(raw, dict):
        errs.append(f"{where}: nao e objeto")
        return False
    extra, missing = set(raw) - keys, keys - set(raw)
    if extra:
        errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
    if missing:
        errs.append(f"{where}: chaves ausentes {sorted(missing)}")
    return not extra and not missing


def _is_int(v):
    return type(v) is int  # bool nao e int aqui


def _check_window(window, errs):
    if not _exact_keys(window, WINDOW_KEYS, "window", errs):
        return
    dur, iv, cap = (window.get("duration_s"), window.get("interval_s"),
                    window.get("max_samples"))
    for name, v in (("duration_s", dur), ("interval_s", iv),
                    ("max_samples", cap)):
        if not _is_int(v):
            errs.append(f"window.{name}: int exato obrigatorio, veio {v!r}")
    if not all(_is_int(v) for v in (dur, iv, cap)):
        return
    if not MIN_DURATION_S <= dur <= MAX_DURATION_S:
        errs.append(f"window.duration_s: {dur} fora de "
                    f"{MIN_DURATION_S}..{MAX_DURATION_S}")
    if not MIN_INTERVAL_S <= iv <= MAX_INTERVAL_S:
        errs.append(f"window.interval_s: {iv} fora de "
                    f"{MIN_INTERVAL_S}..{MAX_INTERVAL_S} (polling nao)")
    if iv and dur % iv:
        errs.append("window: duration_s deve ser multiplo de interval_s")
    if iv and cap != dur // iv:
        errs.append(f"window.max_samples: deve ser duration/interval "
                    f"={dur // iv if iv else '?'}, veio {cap}")
    if cap > MAX_SAMPLES:
        errs.append(f"window.max_samples: {cap} > teto {MAX_SAMPLES}")


def _check_sources(sources, errs):
    if not isinstance(sources, list) or not sources:
        errs.append("sources: lista nao-vazia obrigatoria")
        return
    if len(sources) > MAX_SOURCES:
        errs.append(f"sources: {len(sources)} > teto {MAX_SOURCES}")
    seen = set()
    for i, raw in enumerate(sources):
        where = f"sources[{i}]"
        if not _exact_keys(raw, SOURCE_KEYS, where, errs):
            continue
        name = raw.get("name")
        if name not in SOURCE_POLICY:
            errs.append(f"{where}.name: fonte fora da allowlist {name!r}")
            continue
        if name in seen:
            errs.append(f"{where}.name: fonte duplicada {name!r}")
        seen.add(name)
        kinds, accesses = SOURCE_POLICY[name]
        if raw.get("kind") not in kinds:
            errs.append(f"{where}.kind: {raw.get('kind')!r} invalido "
                        f"p/ {name} (esperado {sorted(kinds)})")
        if raw.get("access") not in accesses:
            errs.append(f"{where}.access: {raw.get('access')!r} proibido "
                        f"p/ {name} (so estado/metadado/grosso)")
    if REQUIRED_SOURCES - seen:
        errs.append(f"sources: obrigatoria ausente "
                    f"{sorted(REQUIRED_SOURCES - seen)}")


def _check_counters(counters, errs):
    if not isinstance(counters, list) or not counters:
        errs.append("counters: lista nao-vazia obrigatoria")
        return
    if len(counters) > MAX_COUNTERS:
        errs.append(f"counters: {len(counters)} > teto {MAX_COUNTERS}")
    seen = set()
    for i, raw in enumerate(counters):
        where = f"counters[{i}]"
        if not _exact_keys(raw, COUNTER_KEYS, where, errs):
            continue
        name = raw.get("name")
        if name in FORBIDDEN_COUNTERS:
            errs.append(f"{where}.name: contador proibido {name!r}")
            continue
        if name not in COUNTER_POLICY:
            errs.append(f"{where}.name: fora da allowlist {name!r}")
            continue
        if name in seen:
            errs.append(f"{where}.name: contador duplicado {name!r}")
        seen.add(name)
        if raw.get("unit") != COUNTER_POLICY[name]:
            errs.append(f"{where}.unit: deve ser "
                        f"{COUNTER_POLICY[name]!r}, veio {raw.get('unit')!r}")
        if raw.get("monotonic") is not True:
            errs.append(f"{where}.monotonic: deve ser true exato")
        if raw.get("reset_on_read") is not False:
            errs.append(f"{where}.reset_on_read: deve ser false exato "
                        "(ler nao muta o MD)")


def _check_transitions(transitions, errs):
    if not isinstance(transitions, list) or not transitions:
        errs.append("transitions: lista nao-vazia obrigatoria")
        return
    if len(transitions) > MAX_TRANSITIONS:
        errs.append(f"transitions: {len(transitions)} > teto {MAX_TRANSITIONS}")
    seen, edges = set(), []
    for i, raw in enumerate(transitions):
        where = f"transitions[{i}]"
        if not _exact_keys(raw, TRANSITION_KEYS, where, errs):
            continue
        frm, to, trig = (raw.get("from_state"), raw.get("to_state"),
                         raw.get("trigger"))
        if trig in FORBIDDEN_TRIGGERS:
            errs.append(f"{where}.trigger: gatilho proibido {trig!r}")
        elif trig not in ALLOWED_TRIGGERS:
            errs.append(f"{where}.trigger: fora da allowlist {trig!r}")
        if frm not in STATES or to not in STATES:
            errs.append(f"{where}: estado fora da allowlist {frm!r}->{to!r}")
            continue
        if frm == to:
            errs.append(f"{where}: self-loop {frm!r} proibido")
        if (frm, to) not in ALLOWED_TRANSITIONS:
            errs.append(f"{where}: transicao {frm}->{to} proibida "
                        "(halted/exception nao reiniciam)")
        key = (frm, to, trig)
        if key in seen:
            errs.append(f"{where}: transicao duplicada {key}")
        seen.add(key)
        edges.append((frm, to))
    # Ciclo no grafo observado = loop de restart disfarcado = FAIL.
    graph = {}
    for frm, to in edges:
        graph.setdefault(frm, []).append(to)
    visiting, done = set(), set()

    def dfs(node):
        if node in visiting:
            return True
        if node in done:
            return False
        visiting.add(node)
        cyc = any(dfs(n) for n in graph.get(node, []))
        visiting.discard(node)
        done.add(node)
        return cyc

    if any(dfs(n) for n in list(graph)):
        errs.append("transitions: ciclo no grafo de estados proibido")


def _check_thresholds(th, errs):
    if not _exact_keys(th, THRESHOLD_KEYS, "thresholds", errs):
        return
    mx = th.get("max_exceptions")
    if not _is_int(mx) or not 0 <= mx <= MAX_EXCEPTION_THRESHOLD:
        errs.append(f"thresholds.max_exceptions: int "
                    f"0..{MAX_EXCEPTION_THRESHOLD}, veio {mx!r}")
    if th.get("on_threshold") not in ALLOWED_ON_THRESHOLD:
        errs.append(f"thresholds.on_threshold: "
                    f"{th.get('on_threshold')!r} proibido (parar/reportar)")
    resets = th.get("max_auto_resets")
    if type(resets) is not int or resets != 0:
        errs.append(f"thresholds.max_auto_resets: 0 exato, veio {resets!r}")
    for flag in ("wake_lock", "power_vote"):
        if th.get(flag) is not False:
            errs.append(f"thresholds.{flag}: deve ser false exato")


def _check_report(report, errs):
    if not _exact_keys(report, REPORT_KEYS, "report", errs):
        return
    if report.get("format") not in ALLOWED_REPORT_FORMATS:
        errs.append(f"report.format: {report.get('format')!r} proibido")
    if report.get("timestamp_mode") != "relative_seconds":
        errs.append("report.timestamp_mode: deve ser relative_seconds "
                    "(relogio de parede nao)")
    include = report.get("include")
    if not isinstance(include, list) or not include:
        errs.append("report.include: lista nao-vazia obrigatoria")
        return
    if len(set(map(str, include))) != len(include):
        errs.append("report.include: itens duplicados")
    for item in include:
        if item in FORBIDDEN_INCLUDE:
            errs.append(f"report.include: coleta proibida {item!r}")
        elif item not in ALLOWED_INCLUDE:
            errs.append(f"report.include: fora da allowlist {item!r}")
    if REQUIRED_INCLUDE - set(include):
        errs.append(f"report.include: obrigatorios ausentes "
                    f"{sorted(REQUIRED_INCLUDE - set(include))}")


def check(manifest):
    """Retorna lista de erros; vazia = PASS. Fail-closed em tudo."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: nao e objeto JSON"]
    _scan_forbidden(manifest, "$", errs)
    extra, missing = set(manifest) - TOP_KEYS, TOP_KEYS - set(manifest)
    if extra:
        errs.append(f"chaves desconhecidas no topo: {sorted(extra)}")
    if missing:
        errs.append(f"chaves obrigatorias ausentes: {sorted(missing)}")
    if manifest.get("schema") != SCHEMA:
        errs.append(f"schema: deve ser {SCHEMA!r}")
    if manifest.get("kernel") != "7.3":
        errs.append("kernel: esta lane e so 7.3")
    if manifest.get("device") != "rodin":
        errs.append("device: deve ser rodin")
    if manifest.get("soc") != "mt6899":
        errs.append("soc: deve ser mt6899")
    for flag in ("flashable", "authorizes_flash", "authorizes_write",
                 "authorizes_reset", "authorizes_power"):
        if manifest.get(flag) is not False:
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    if not isinstance(manifest.get("synthetic"), bool):
        errs.append("synthetic: deve ser bool explicito")
    _check_window(manifest.get("window"), errs)
    _check_sources(manifest.get("sources"), errs)
    _check_counters(manifest.get("counters"), errs)
    _check_transitions(manifest.get("transitions"), errs)
    _check_thresholds(manifest.get("thresholds"), errs)
    _check_report(manifest.get("report"), errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("FAIL uso: checker.py MANIFESTO.json")
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL entrada ilegivel (fail-closed): {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS janela observacao modem (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
