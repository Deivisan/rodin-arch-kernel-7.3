#!/usr/bin/env python3
"""Checker fail-closed CONSYS8: grafo WMT/STP/funcoes (w8-73-connsys8).

Julga um plano declarativo JSON (rodin/MT6899, Linux 7.3): dependencias
WMT->STP->radio aciclicas e na precedencia canonica, funcao/canal
unicos, coexistencia Wi-Fi+BT declarada, acoes so declarativas.
NAO-FLASHABLE, HW=0: nao abre dispositivo, nao liga CONSYS, nao carrega
firmware, nao le NVRAM, nao executa nada -- so julga o papel.
Qualquer duvida/tipo errado/campo desconhecido = FAIL.
Uso: connsys8_checker.py PLANO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from connsys8_matrix import (  # noqa: E402
    ALLOWED_ACTIONS, CHANNELS, COEXISTENCE_MODES, FORBIDDEN_ACTIONS,
    FORBIDDEN_KEYS, FUNCTIONS, RADIO_FUNCTIONS, REQUIRED_FUNCTIONS,
    SCHEMA, STAGE_KEYS, TOP_KEYS,
)

ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
FALSE_FIELDS = ("flashable", "authorizes", "authorizes_flash",
                "authorizes_write")


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (identidade/NVRAM/RF)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _check_top(m, errs):
    unknown = set(m) - TOP_KEYS
    if unknown:
        errs.append(f"top: chaves desconhecidas {sorted(unknown)}")
    if m.get("schema") != SCHEMA:
        errs.append(f"schema: esperado {SCHEMA!r}")
    for key, want in (("kernel", "7.3"), ("device", "rodin"),
                      ("soc", "mt6899")):
        if m.get(key) != want:
            errs.append(f"{key}: esperado {want!r}")
    for key in FALSE_FIELDS:
        # bool exato False: 0, "false", None ou ausencia nao contam.
        if m.get(key) is not False:
            errs.append(f"{key}: deve ser false (bool exato)")
    if m.get("synthetic") is not True:
        errs.append("synthetic: deve ser true (bool exato, plano em papel)")
    if m.get("coexistence_mode") not in COEXISTENCE_MODES:
        errs.append("coexistence_mode: fora da allowlist")


def _check_stages(m, errs):
    stages = m.get("stages")
    if not isinstance(stages, list) or not stages:
        errs.append("stages: lista nao-vazia obrigatoria")
        return
    by_id, by_fn, channels = {}, {}, {}
    for idx, st in enumerate(stages):
        where = f"stages[{idx}]"
        if not isinstance(st, dict):
            errs.append(f"{where}: nao e objeto")
            continue
        if set(st) - STAGE_KEYS:
            errs.append(f"{where}: chaves desconhecidas {sorted(set(st)-STAGE_KEYS)}")
        if set(st) != STAGE_KEYS:
            errs.append(f"{where}: chaves exigidas {sorted(STAGE_KEYS)}")
        sid, fn = st.get("id"), st.get("function")
        if not isinstance(sid, str) or not ID_RE.match(sid):
            errs.append(f"{where}.id: invalido {sid!r}")
            continue
        if sid in by_id:
            errs.append(f"{where}.id: duplicado {sid!r}")
        by_id[sid] = st
        if fn not in FUNCTIONS:
            errs.append(f"{where}.function: desconhecida {fn!r}")
            continue
        if fn in by_fn:
            errs.append(f"{where}.function: duplicada {fn!r}")
        by_fn.setdefault(fn, st)
        chan = st.get("channel")
        if chan not in CHANNELS:
            errs.append(f"{where}.channel: fora da allowlist {chan!r}")
        elif chan != FUNCTIONS[fn][1]:
            errs.append(f"{where}.channel: {chan!r} != canal de {fn!r}")
        if isinstance(chan, str):
            if chan in channels:
                errs.append(f"{where}.channel: duplicado {chan!r}")
            channels.setdefault(chan, sid)
        action = st.get("action")
        if action in FORBIDDEN_ACTIONS:
            errs.append(f"{where}.action: proibida {action!r}")
        elif action not in ALLOWED_ACTIONS:
            errs.append(f"{where}.action: fora da allowlist {action!r}")
        deps = st.get("depends_on")
        if (not isinstance(deps, list)
                or any(not isinstance(d, str) for d in deps)
                or len(deps) != len(set(deps))):
            errs.append(f"{where}.depends_on: lista de ids unicos obrigatoria")
    # Funcoes obrigatorias e ao menos uma de radio.
    for fn in sorted(REQUIRED_FUNCTIONS - set(by_fn)):
        errs.append(f"stages: funcao obrigatoria ausente {fn!r}")
    if not (set(by_fn) & RADIO_FUNCTIONS):
        errs.append("stages: nenhuma funcao de radio declarada")
    # Dependencias: existem, sem auto-laco, rank estritamente menor
    # (logo aciclico) e cobrem as exigidas da funcao.
    for sid, st in by_id.items():
        fn = st.get("function")
        if fn not in FUNCTIONS or not isinstance(st.get("depends_on"), list):
            continue
        dep_fns = []
        for dep in st["depends_on"]:
            if dep == sid:
                errs.append(f"stages.{sid}: auto-dependencia")
            elif dep not in by_id:
                errs.append(f"stages.{sid}: dependencia desconhecida {dep!r}")
            else:
                dep_fn = by_id[dep].get("function")
                dep_fns.append(dep_fn)
                if (dep_fn in FUNCTIONS
                        and FUNCTIONS[dep_fn][0] >= FUNCTIONS[fn][0]):
                    errs.append(
                        f"stages.{sid}: dependencia {dep!r} viola precedencia "
                        f"({dep_fn} nao precede {fn})")
        for req in FUNCTIONS[fn][2]:
            if req not in dep_fns:
                errs.append(f"stages.{sid}: falta dependencia exigida {req!r}")
        if fn == "wmt_core" and st["depends_on"]:
            errs.append("stages: wmt_core nao pode depender de nada")
    # Coexistencia coerente com o par wifi+bt presente/ausente.
    pair = {"wifi", "bt"} <= set(by_fn)
    want = "declared_arbitration" if pair else "not_applicable"
    if m.get("coexistence_mode") in COEXISTENCE_MODES \
            and m["coexistence_mode"] != want:
        errs.append(f"coexistence_mode: esperado {want!r} p/ este plano")


def check(manifest):
    """Retorna lista de erros (vazia = PASS). Fail-closed em tudo."""
    errs = []
    if not isinstance(manifest, dict) or not manifest:
        return ["manifesto: objeto nao-vazio obrigatorio"]
    _scan_forbidden(manifest, "$", errs)
    _check_top(manifest, errs)
    _check_stages(manifest, errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: connsys8_checker.py PLANO.json", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL ilegivel: {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS plano CONSYS8 consistente (papel, NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
