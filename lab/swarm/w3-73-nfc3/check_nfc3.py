#!/usr/bin/env python3
"""Checker fail-closed de sessao NCI (lane w3-73-nfc3, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Complementa a w1-73-nfc (que
valida o descritor do controlador: barramento/GPIO/supply): aqui o
objeto e o PLANO DE SESSAO sintetico -- ordem canonica das fases NCI
(reset->init->config->routing->discover->activate->data->deactivate
->idle), pares (tech,mode,bitrate) do loop de descoberta, tabela de
roteamento listen-mode (protocol/technology/AID -> host/eSE/UICC com
prioridade unica), estados de tela/power e interfaces RF. Regras sao
de consistencia interna do descritor; nao afirmam fatos do
MT6899/rodin (chip NFC, NFCEE, AIDs e bitrates reais exigem
DTS/headers vendor + config do stack como fonte primaria). Qualquer
duvida de tipo, campo ausente/desconhecido ou regra violada => FAIL.
"""
import json
import re
import sys

TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
            "session"}
SESSION_KEYS = {"steps", "discovery", "routing", "power_states",
                "rf_interfaces"}
PHASES = ["core-reset", "core-init", "config-set", "routing-set",
          "rf-discover", "rf-activate", "data-exchange",
          "rf-deactivate", "idle"]
MANDATORY = {"core-reset", "core-init", "routing-set", "rf-discover",
             "rf-deactivate", "idle"}
# Bitrates (kbps) aceitos por tecnologia neste descritor sintetico.
BITRATES = {"nfc-a": {106, 212, 424, 848}, "nfc-b": {106, 212, 424, 848},
            "nfc-f": {212, 424}, "nfc-v": {26}}
MODES = {"poll", "listen"}
PROTOCOLS = {"iso-dep", "nfc-dep", "t1t", "t2t", "t3t", "t4t", "t5t"}
DESTS = {"host", "ese", "uicc"}
RF_IFACES = {"frame", "iso-dep", "nfc-dep"}
POWER_KEYS = {"screen-off", "screen-on-locked", "screen-on-unlocked"}
AID_RE = re.compile(r"^[0-9A-F]+$")


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado aqui


def exact_keys(obj, keys, where, errs):
    if type(obj) is not dict:
        errs.append(f"{where}: objeto obrigatorio")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj))} != "
                    f"{sorted(keys)}")
        return False
    return True


def check_steps(steps, errs):
    """Retorna conjunto de fases presentes (validas)."""
    if type(steps) is not list or not steps:
        errs.append("steps: lista nao-vazia obrigatoria")
        return set()
    phases = []
    for i, st in enumerate(steps):
        if not exact_keys(st, {"phase", "timeout_ms"}, f"steps[{i}]",
                          errs):
            continue
        if st["phase"] not in PHASES:
            errs.append(f"steps[{i}]: fase desconhecida {st['phase']!r}")
            continue
        phases.append(st["phase"])
        t = st["timeout_ms"]
        if not is_int(t) or not 1 <= t <= 10000:
            errs.append(f"steps[{i}]: timeout_ms inteiro em [1,10000]")
        elif st["phase"] in ("core-reset", "core-init") and t > 2000:
            errs.append(f"steps[{i}]: reset/init timeout <= 2000ms")
        elif st["phase"] == "rf-discover" and t < 100:
            errs.append(f"steps[{i}]: rf-discover timeout >= 100ms")
    if len(set(phases)) != len(phases):
        errs.append("steps: fase duplicada")
    idx = [PHASES.index(p) for p in phases]
    if idx != sorted(idx):
        errs.append("steps: fora da ordem canonica NCI")
    present = set(phases)
    if phases and phases[0] != "core-reset":
        errs.append("steps: primeira fase deve ser core-reset")
    if phases and phases[-1] != "idle":
        errs.append("steps: ultima fase deve ser idle")
    missing = MANDATORY - present
    if missing:
        errs.append(f"steps: fases obrigatorias ausentes {sorted(missing)}")
    if "data-exchange" in present and "rf-activate" not in present:
        errs.append("steps: data-exchange exige rf-activate")
    if "rf-activate" in present and "data-exchange" not in present:
        errs.append("steps: rf-activate sem data-exchange (ativou a toa)")
    return present


def check_discovery(disc, errs):
    """Retorna (poll_techs, listen_techs)."""
    poll, listen = set(), set()
    if type(disc) is not list or not disc:
        errs.append("discovery: lista nao-vazia obrigatoria")
        return poll, listen
    seen = set()
    for i, d in enumerate(disc):
        if not exact_keys(d, {"tech", "mode", "bitrate_kbps"},
                          f"discovery[{i}]", errs):
            continue
        tech, mode, br = d["tech"], d["mode"], d["bitrate_kbps"]
        if tech not in BITRATES:
            errs.append(f"discovery[{i}]: tech desconhecida {tech!r}")
            continue
        if mode not in MODES:
            errs.append(f"discovery[{i}]: mode desconhecido {mode!r}")
            continue
        if not is_int(br) or br not in BITRATES[tech]:
            errs.append(f"discovery[{i}]: bitrate {br!r} invalido "
                        f"para {tech}")
        if (tech, mode) in seen:
            errs.append(f"discovery[{i}]: par (tech,mode) duplicado")
        seen.add((tech, mode))
        (poll if mode == "poll" else listen).add(tech)
    if not poll:
        errs.append("discovery: ao menos um par poll obrigatorio")
    return poll, listen


def check_routing(routing, listen_techs, errs):
    """Retorna (destinos usados, protocolos roteados)."""
    dests, protos = set(), set()
    if type(routing) is not list or not routing:
        errs.append("routing: lista nao-vazia obrigatoria")
        return dests, protos
    seen, prios = set(), set()
    for i, r in enumerate(routing):
        if not exact_keys(r, {"kind", "value", "destination",
                              "priority"}, f"routing[{i}]", errs):
            continue
        kind, val, dest, prio = (r["kind"], r["value"],
                                 r["destination"], r["priority"])
        if dest not in DESTS:
            errs.append(f"routing[{i}]: destino desconhecido {dest!r}")
        else:
            dests.add(dest)
        if not is_int(prio) or not 1 <= prio <= 255:
            errs.append(f"routing[{i}]: priority inteira em [1,255]")
        elif prio in prios:
            errs.append(f"routing[{i}]: priority duplicada")
        prios.add(prio) if is_int(prio) else None
        if kind == "protocol":
            if val not in PROTOCOLS:
                errs.append(f"routing[{i}]: protocolo desconhecido")
            else:
                protos.add(val)
        elif kind == "technology":
            if val not in BITRATES:
                errs.append(f"routing[{i}]: tecnologia desconhecida")
            elif val not in listen_techs:
                errs.append(f"routing[{i}]: rota technology sem "
                            f"discovery listen de {val}")
        elif kind == "aid":
            if (type(val) is not str or len(val) % 2 or
                    not 10 <= len(val) <= 32 or not AID_RE.match(val)):
                errs.append(f"routing[{i}]: AID hex maiusculo par, "
                            f"10-32 chars")
        else:
            errs.append(f"routing[{i}]: kind desconhecido {kind!r}")
            continue
        if (kind, val) in seen:
            errs.append(f"routing[{i}]: (kind,value) duplicado")
        seen.add((kind, val))
        if dest in ("ese", "uicc") and not listen_techs:
            errs.append(f"routing[{i}]: rota p/ {dest} sem discovery "
                        f"listen (card-emulation impossivel)")
    if "host" not in dests:
        errs.append("routing: ao menos uma rota host obrigatoria")
    if any(r.get("kind") == "aid" for r in routing
           if type(r) is dict) and "iso-dep" not in protos:
        errs.append("routing: rota AID exige rota protocol iso-dep")
    return dests, protos


def check_power(power, dests, listen_techs, errs):
    if not exact_keys(power, POWER_KEYS, "power_states", errs):
        return
    for name in sorted(POWER_KEYS):
        st = power[name]
        if not exact_keys(st, {"discovery", "listen_routing"},
                          f"power_states.{name}", errs):
            continue
        if type(st["discovery"]) is not bool:
            errs.append(f"power_states.{name}: discovery bool estrito")
        lr = st["listen_routing"]
        if lr not in DESTS | {"none"}:
            errs.append(f"power_states.{name}: listen_routing invalido")
        elif lr in ("ese", "uicc") and lr not in dests:
            errs.append(f"power_states.{name}: listen_routing={lr} "
                        f"sem rota para {lr}")
        elif lr != "none" and not listen_techs:
            errs.append(f"power_states.{name}: listen_routing sem "
                        f"discovery listen")
    off = power.get("screen-off", {})
    locked = power.get("screen-on-locked", {})
    unlocked = power.get("screen-on-unlocked", {})
    if type(unlocked) is dict and unlocked.get("discovery") is not True:
        errs.append("power_states: screen-on-unlocked exige discovery")
    if type(off) is dict:
        if off.get("discovery") is not False:
            errs.append("power_states: screen-off exige discovery=false")
        if off.get("listen_routing") == "host":
            errs.append("power_states: screen-off nao roteia p/ host")
    # Monotonicidade: se tela apagada ja escuta, locked/unlocked tambem.
    if (type(off) is dict and off.get("listen_routing") not in
            (None, "none")):
        for name, st in (("screen-on-locked", locked),
                         ("screen-on-unlocked", unlocked)):
            if type(st) is dict and st.get("listen_routing") == "none":
                errs.append(f"power_states: {name} sem listen com "
                            f"screen-off escutando (nao-monotono)")


def check_rf(ifaces, poll, listen, protos, errs):
    if type(ifaces) is not list or not ifaces:
        errs.append("rf_interfaces: lista nao-vazia obrigatoria")
        return
    names = set()
    for i, f in enumerate(ifaces):
        if not exact_keys(f, {"name", "max_payload_bytes"},
                          f"rf_interfaces[{i}]", errs):
            continue
        if f["name"] not in RF_IFACES:
            errs.append(f"rf_interfaces[{i}]: nome desconhecido")
            continue
        if f["name"] in names:
            errs.append(f"rf_interfaces[{i}]: duplicada")
        names.add(f["name"])
        p = f["max_payload_bytes"]
        if not is_int(p) or not 32 <= p <= 4096:
            errs.append(f"rf_interfaces[{i}]: payload inteiro "
                        f"[32,4096]")
    if "iso-dep" in names and not (poll & {"nfc-a", "nfc-b"}):
        errs.append("rf_interfaces: iso-dep exige poll nfc-a/nfc-b")
    if "nfc-dep" in names and not (poll and listen):
        errs.append("rf_interfaces: nfc-dep exige poll+listen")
    for proto in ("iso-dep", "nfc-dep"):
        if proto in protos and proto not in names:
            errs.append(f"rf_interfaces: rota {proto} sem interface "
                        f"{proto}")


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if not exact_keys(doc, TOP_KEYS, "topo", errs):
        return errs
    if doc["lane"] != "w3-73-nfc3":
        errs.append("lane deve ser w3-73-nfc3")
    if doc["kernel"] != "7.3":
        errs.append("kernel deve ser 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (NAO-FLASHABLE)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    session = doc["session"]
    if not exact_keys(session, SESSION_KEYS, "session", errs):
        return errs
    check_steps(session["steps"], errs)
    poll, listen = check_discovery(session["discovery"], errs)
    dests, protos = check_routing(session["routing"], listen, errs)
    check_power(session["power_states"], dests, listen, errs)
    check_rf(session["rf_interfaces"], poll, listen, protos, errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: check_nfc3.py <sessao.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    errs = check(doc)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS sessao NCI consistente (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
