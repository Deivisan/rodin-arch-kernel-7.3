#!/usr/bin/env python3
"""Checker fail-closed do plano de controle de rede (w3-73-net3).

Julga manifesto JSON de desenho/auditoria offline (rodin/MT6899,
Linux 7.3): policy routing, nft, BPF/netd, DNS, VPN tun, tethering
offload, IPv6/CLAT, conntrack/QoS. NAO-FLASHABLE: nao abre socket,
nao chama netd/ip/nft/bpftool, nao executa nada do manifesto.
Qualquer duvida, campo desconhecido, tipo errado, dominio omitido,
percentual inflado, gate fora de ordem ou operacao que aplique regra
= FAIL. Uso: checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_MODES, ALLOWED_OPS, BLOCKERS, CHAIN_POLICIES, COUNT_MAX,
    DOMAIN_KEYS, DOMAIN_STATES, DOMAINS, EVIDENCE_KEYS, FORBIDDEN_KEYS,
    FORBIDDEN_OPS, GATE_HW, GATE_KEYS, GATE_STATES, GATES, MTU_MAX,
    MTU_MIN, NUMERIC_OPS, OP_KEYS, OP_TARGETS, PRIORITY_MAX,
    PRIORITY_MIN, SCHEMA, TOP_KEYS, VERDICT,
)

SHELL_META = set(";&|$`\\'\"<> \t\n\r*?[]{}()!#~")
IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?\b")
MAC_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan(obj, path, errs):
    """Chave proibida ou identidade embutida em string, any depth."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (identidade/regra)")
            _scan(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan(v, f"{path}[{i}]", errs)
    elif isinstance(obj, str):
        if IPV4_RE.search(obj) or MAC_RE.search(obj):
            errs.append(f"{path}: endereco/MAC embutido em string: {obj!r}")


def _check_domains(manifest, errs):
    """Retorna {domain: state}; exige os 8, uma vez cada, honesto."""
    raw = manifest.get("domains")
    states = {}
    if not isinstance(raw, list) or not raw:
        errs.append("domains: lista nao-vazia obrigatoria")
        return states
    for i, item in enumerate(raw):
        where = f"domains[{i}]"
        if not isinstance(item, dict):
            errs.append(f"{where}: nao e objeto")
            continue
        extra = set(item) - DOMAIN_KEYS
        if extra:
            errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
        if set(item) != DOMAIN_KEYS:
            errs.append(f"{where}: exige exatamente {sorted(DOMAIN_KEYS)}")
        dom, state, blocker = (item.get("domain"), item.get("state"),
                               item.get("blocker"))
        if dom not in DOMAINS:
            errs.append(f"{where}.domain: fora da allowlist {dom!r}")
            continue
        if dom in states:
            errs.append(f"{where}.domain: duplicado {dom!r}")
        if state not in DOMAIN_STATES:
            errs.append(f"{where}.state: {state!r} nao prova desenho "
                        "(fail-closed)")
            continue
        states[dom] = state
        if state == "designed" and blocker is not None:
            errs.append(f"{where}.blocker: designed exige blocker null")
        if state != "designed" and blocker not in BLOCKERS:
            errs.append(f"{where}.blocker: {blocker!r} nao nomeia o "
                        "bloqueio (allowlist)")
    missing = DOMAINS - set(states)
    if missing:
        errs.append(f"domains: omitidos {sorted(missing)} (buraco escondido)")
    # Percentual e derivado, nao declarado livre: inflar = FAIL.
    pct = manifest.get("design_percent")
    if not _is_int(pct) or not 0 <= pct <= 100:
        errs.append(f"design_percent: inteiro 0..100, veio {pct!r}")
    elif len(states) == len(DOMAINS):
        expect = 100 * sum(s == "designed" for s in states.values()) \
            // len(DOMAINS)
        if pct != expect:
            errs.append(f"design_percent: {pct} != derivado {expect} "
                        "(percentual inflado/errado)")
    return states


def _check_op(raw, idx, errs, seen, priorities, domain_states):
    where = f"operations[{idx}]"
    if not isinstance(raw, dict):
        errs.append(f"{where}: nao e objeto")
        return
    extra = set(raw) - OP_KEYS
    if extra:
        errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
    op = raw.get("op")
    if op in FORBIDDEN_OPS:
        errs.append(f"{where}.op: operacao que aplica regra, proibida {op!r}")
        return
    if op not in ALLOWED_OPS:
        errs.append(f"{where}.op: fora da allowlist {op!r}")
        return
    if raw.get("mode") not in ALLOWED_MODES:
        errs.append(f"{where}.mode: deve ser ro/readonly, "
                    f"veio {raw.get('mode')!r}")
    domain, targets = OP_TARGETS[op]
    target = raw.get("target")
    if not isinstance(target, str) or any(c in SHELL_META for c in target) \
            or ".." in target:
        errs.append(f"{where}.target: metacaractere/traversal {target!r}")
    elif target not in targets:
        errs.append(f"{where}.target: fora da allowlist de {op}: {target!r}")
    if domain_states.get(domain) == "absent":
        errs.append(f"{where}: audita {domain} declarado absent "
                    "(contradicao)")
    key = (op, target)
    if key in seen:
        errs.append(f"{where}: operacao duplicada {key!r}")
    seen.add(key)

    for field, ops in NUMERIC_OPS.items():
        if field in raw and op not in ops:
            errs.append(f"{where}.{field}: nao cabe em {op}")
    if "priority" in raw:
        p = raw["priority"]
        if not _is_int(p) or not PRIORITY_MIN <= p <= PRIORITY_MAX:
            errs.append(f"{where}.priority: inteiro "
                        f"[{PRIORITY_MIN},{PRIORITY_MAX}], veio {p!r}")
        elif p in priorities:
            errs.append(f"{where}.priority: duplicada {p} "
                        "(ordem de ip rule ambigua)")
        else:
            priorities.add(p)
    if ("fwmark" in raw) != ("mask" in raw):
        errs.append(f"{where}: fwmark e mask andam juntos ou nenhum")
    elif "fwmark" in raw:
        mark, mask = raw["fwmark"], raw["mask"]
        if not _is_int(mark) or not _is_int(mask) \
                or not 0 <= mark <= 0xFFFFFFFF \
                or not 0 < mask <= 0xFFFFFFFF:
            errs.append(f"{where}: fwmark/mask inteiros 32-bit, mask != 0")
        elif mark & ~mask:
            errs.append(f"{where}: fwmark {mark:#x} fora da mask {mask:#x}")
    if "mtu" in raw:
        mtu = raw["mtu"]
        if not _is_int(mtu) or not MTU_MIN <= mtu <= MTU_MAX:
            errs.append(f"{where}.mtu: inteiro [{MTU_MIN},{MTU_MAX}], "
                        f"veio {mtu!r}")
    if "count" in raw:
        count = raw["count"]
        if not _is_int(count) or not 0 <= count <= COUNT_MAX:
            errs.append(f"{where}.count: agregado 0..{COUNT_MAX}, "
                        f"veio {count!r}")
    if "chain_policy" in raw:
        if op != "audit_nft_chain":
            errs.append(f"{where}.chain_policy: so em audit_nft_chain")
        elif raw["chain_policy"] not in CHAIN_POLICIES:
            errs.append(f"{where}.chain_policy: {raw['chain_policy']!r} "
                        "fora de accept/drop")


def _check_gates(manifest, errs):
    raw = manifest.get("gates")
    if not isinstance(raw, list) or len(raw) != len(GATES):
        errs.append(f"gates: exige exatamente {list(GATES)} em ordem")
        return
    seen_non_pass = False
    for i, (item, expect_gate) in enumerate(zip(raw, GATES)):
        where = f"gates[{i}]"
        if not isinstance(item, dict) or set(item) != GATE_KEYS:
            errs.append(f"{where}: exige exatamente {sorted(GATE_KEYS)}")
            continue
        if item.get("gate") != expect_gate:
            errs.append(f"{where}.gate: esperado {expect_gate}, "
                        f"veio {item.get('gate')!r} (ordem fixa)")
        state, ev = item.get("state"), item.get("evidence")
        if state not in GATE_STATES:
            errs.append(f"{where}.state: {state!r} fora de "
                        f"{sorted(GATE_STATES)}")
            continue
        if state == "pass":
            if expect_gate == GATE_HW:
                errs.append(f"{where}: {GATE_HW} e hardware; lane offline "
                            "nunca o passa (NAO-FLASHABLE)")
            if seen_non_pass:
                errs.append(f"{where}: pass depois de gate nao-pass "
                            "(gate pulado)")
            if not isinstance(ev, dict) or set(ev) != EVIDENCE_KEYS:
                errs.append(f"{where}.evidence: pass exige "
                            f"{sorted(EVIDENCE_KEYS)}")
            else:
                path = ev.get("path")
                if not isinstance(path, str) or not path \
                        or path.startswith("/") or ".." in path \
                        or any(c in SHELL_META for c in path):
                    errs.append(f"{where}.evidence.path: relativo limpo, "
                                f"veio {path!r}")
                if not isinstance(ev.get("sha256"), str) \
                        or not SHA256_RE.match(ev["sha256"]):
                    errs.append(f"{where}.evidence.sha256: 64 hex minusculo")
                if ev.get("rc") != 0 or isinstance(ev.get("rc"), bool):
                    errs.append(f"{where}.evidence.rc: deve ser 0")
        else:
            seen_non_pass = True
            if ev is not None:
                errs.append(f"{where}.evidence: gate nao-pass exige null")


def check(manifest):
    """Retorna lista de erros; vazia = PASS. Fail-closed em tudo."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: nao e objeto JSON"]
    _scan(manifest, "$", errs)
    extra = set(manifest) - TOP_KEYS
    if extra:
        errs.append(f"chaves desconhecidas no topo: {sorted(extra)}")
    missing = TOP_KEYS - set(manifest)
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
                 "authorizes_network_change", "executes_hardware"):
        # bool exato: 0/""/None nao contam como False declarado.
        if manifest.get(flag) is not False:
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    if not isinstance(manifest.get("synthetic"), bool):
        errs.append("synthetic: deve ser bool explicito")
    if manifest.get("verdict") != VERDICT:
        errs.append(f"verdict: deve ser {VERDICT!r}")
    hw = manifest.get("hw_percent")
    if not _is_int(hw) or hw != 0:
        errs.append(f"hw_percent: lane offline exige 0, veio {hw!r}")
    domain_states = _check_domains(manifest, errs)
    ops = manifest.get("operations")
    if not isinstance(ops, list) or not ops:
        errs.append("operations: lista nao-vazia obrigatoria")
    else:
        seen, priorities = set(), set()
        for i, raw in enumerate(ops):
            _check_op(raw, i, errs, seen, priorities, domain_states)
    _check_gates(manifest, errs)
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
    print("PASS desenho do plano de controle somente-leitura "
          "(NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
