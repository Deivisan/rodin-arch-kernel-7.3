#!/usr/bin/env python3
"""Checker fail-closed APDMA canais/cyclic (lane w10-73-dmaengine10, 7.3).

NAO-FLASHABLE, HW=0, authorizes=false, IOMMU/GIC sem ITS.

Eixo NOVO vs w9-73-dmaheap9: la e alocacao dma-buf heap system/CMA +
fence entre camera/display/GPU. Aqui e o desenho dmaengine do APDMA:
atribuicao exclusiva canal<->cliente (uart/audio/spi), descritor
cyclic (audio: periodos, callback em ordem com wrap, pause/resume sem
pular periodo, terminate obrigatorio, nunca complete sozinho) vs
slave_sg/single (uart/spi: complete antes de release), um descritor
vivo por canal, id nunca reutilizado, sem vazamento no fecho.

Valores de hardware sem fonte primaria sao null, nunca inventados:
channel_count/fifo_bytes/max_burst do controlador e index de canal
so existem com source; sem source => null obrigatorio. Fixtures
sinteticas: nenhum numero aqui e fato do MT6899/rodin.
Duvida de tipo/chave/regra => FAIL (fail-closed).
"""
import json
import sys

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
       "its_present", "msi_via_iommu", "controller", "channels",
       "clients", "operations"}
CONTROLLER = {"name", "source", "channel_count", "fifo_bytes",
              "max_burst", "cyclic_supported"}
CHANNEL = {"name", "index", "source"}
CLIENT = {"name", "channel", "needs_cyclic", "direction"}
OPS = {
    "prep_cyclic": {"op", "id", "client", "channel", "direction",
                    "periods", "period_bytes", "buffer_bytes"},
    "prep_slave": {"op", "id", "client", "channel", "direction",
                   "len_bytes", "burst"},
    "submit": {"op", "id"},
    "issue": {"op", "id"},
    "callback": {"op", "id", "period_index"},
    "residue": {"op", "id", "residue_bytes"},
    "pause": {"op", "id"},
    "resume": {"op", "id"},
    "complete": {"op", "id"},
    "terminate": {"op", "id"},
    "release": {"op", "id"},
}
REQUIRED_CLIENTS = {"uart", "audio", "spi"}
DIRECTIONS = {"mem_to_dev", "dev_to_mem"}
HW_FIELDS = ("channel_count", "fifo_bytes", "max_burst")


def is_int(x):
    return type(x) is int  # bool rejeitado


def is_name(x):
    return type(x) is str and bool(x.strip()) and x == x.strip()


def exact(obj, keys, where, errs):
    if type(obj) is not dict:
        errs.append(f"{where}: deve ser objeto")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj))} != {sorted(keys)}")
        return False
    return True


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) != TOP:
        errs.append(f"chaves topo {sorted(set(doc))} != {sorted(TOP)}")
        if TOP - set(doc):
            return errs
    if doc.get("lane") != "w10-73-dmaengine10":
        errs.append("lane != w10-73-dmaengine10")
    if doc.get("kernel") != "7.3":
        errs.append("kernel != 7.3")
    if doc.get("flashable") is not False:
        errs.append("flashable deve ser false (bool)")
    if doc.get("authorizes") is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc.get("hw_evidence")) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    if doc.get("its_present") is not False:
        errs.append("its_present deve ser false (IOMMU/GIC sem ITS)")
    if doc.get("msi_via_iommu") is not False:
        errs.append("msi_via_iommu deve ser false (sem ITS)")

    ctrl = doc.get("controller")
    if not exact(ctrl, CONTROLLER, "controller", errs):
        ctrl = {}
    else:
        if ctrl["name"] != "apdma":
            errs.append("controller.name deve ser apdma")
        if type(ctrl["cyclic_supported"]) is not bool:
            errs.append("controller.cyclic_supported deve ser bool")
        # Valor de HW sem fonte e invencao: sem source => null.
        if ctrl["source"] is None:
            for f in HW_FIELDS:
                if ctrl[f] is not None:
                    errs.append(f"controller.{f} sem source deve ser null")
        elif is_name(ctrl["source"]):
            for f in HW_FIELDS:
                if not is_int(ctrl[f]) or ctrl[f] <= 0:
                    errs.append(f"controller.{f} com source: inteiro >0")
            if is_int(ctrl["max_burst"]) and ctrl["max_burst"] & (ctrl["max_burst"] - 1):
                errs.append("controller.max_burst deve ser potencia de 2")
        else:
            errs.append("controller.source deve ser null ou string nao-vazia")

    channels = {}
    seen_index = set()
    raw = doc.get("channels")
    if type(raw) is not list or not raw:
        errs.append("channels deve ser lista nao-vazia")
        raw = []
    for i, ch in enumerate(raw):
        w = f"channels[{i}]"
        if not exact(ch, CHANNEL, w, errs):
            continue
        if not is_name(ch["name"]):
            errs.append(f"{w}: nome invalido")
            continue
        if ch["name"] in channels:
            errs.append(f"{w}: canal duplicado {ch['name']}")
            continue
        if ch["source"] is None:
            if ch["index"] is not None:
                errs.append(f"{w}: index sem source deve ser null")
        elif is_name(ch["source"]):
            if not is_int(ch["index"]) or ch["index"] < 0:
                errs.append(f"{w}: index com source: inteiro >=0")
            elif ch["index"] in seen_index:
                errs.append(f"{w}: index duplicado {ch['index']}")
            else:
                seen_index.add(ch["index"])
                cc = ctrl.get("channel_count")
                if is_int(cc) and ch["index"] >= cc:
                    errs.append(f"{w}: index >= channel_count com fonte")
        else:
            errs.append(f"{w}: source deve ser null ou string nao-vazia")
        channels[ch["name"]] = ch
    cc = ctrl.get("channel_count")
    if is_int(cc) and len(channels) > cc:
        errs.append("mais canais desenhados que channel_count com fonte")

    clients = {}
    channel_owner = {}
    raw = doc.get("clients")
    if type(raw) is not list or not raw:
        errs.append("clients deve ser lista nao-vazia")
        raw = []
    for i, c in enumerate(raw):
        w = f"clients[{i}]"
        if not exact(c, CLIENT, w, errs):
            continue
        if c["name"] not in REQUIRED_CLIENTS:
            errs.append(f"{w}: cliente {c['name']!r} fora de uart/audio/spi")
            continue
        if c["name"] in clients:
            errs.append(f"{w}: cliente duplicado {c['name']}")
            continue
        if type(c["needs_cyclic"]) is not bool:
            errs.append(f"{w}: needs_cyclic deve ser bool")
            continue
        if c["direction"] not in DIRECTIONS:
            errs.append(f"{w}: direction invalida")
            continue
        # Desenho: audio e o cliente cyclic; uart/spi sao slave.
        if c["name"] == "audio" and c["needs_cyclic"] is not True:
            errs.append(f"{w}: audio exige needs_cyclic=true")
        if c["name"] in ("uart", "spi") and c["needs_cyclic"] is not False:
            errs.append(f"{w}: {c['name']} nao e cyclic neste desenho")
        if c["channel"] not in channels:
            errs.append(f"{w}: canal inexistente {c['channel']!r}")
            continue
        if c["channel"] in channel_owner:
            errs.append(f"{w}: canal compartilhado com {channel_owner[c['channel']]}")
            continue
        channel_owner[c["channel"]] = c["name"]
        clients[c["name"]] = c
    if clients and set(clients) != REQUIRED_CLIENTS:
        errs.append(f"clientes devem ser exatamente {sorted(REQUIRED_CLIENTS)}")
    if any(c["needs_cyclic"] for c in clients.values()) \
            and ctrl.get("cyclic_supported") is not True:
        errs.append("cliente cyclic exige controller.cyclic_supported=true")

    live = {}        # id -> estado do descritor
    busy = {}        # canal -> id vivo (um descritor por canal)
    seen_ids = set()
    raw = doc.get("operations")
    if type(raw) is not list or not raw:
        errs.append("operations deve ser lista nao-vazia")
        raw = []
    for i, op in enumerate(raw):
        w = f"operations[{i}]"
        if type(op) is not dict or op.get("op") not in OPS:
            errs.append(f"{w}: op desconhecida "
                        f"{op.get('op') if type(op) is dict else op!r}")
            continue
        if not exact(op, OPS[op["op"]], w, errs):
            continue
        kind, oid = op["op"], op["id"]
        if not is_name(oid):
            errs.append(f"{w}: id invalido")
            continue
        if kind in ("prep_cyclic", "prep_slave"):
            if oid in seen_ids:
                errs.append(f"{w}: id de descritor reutilizado {oid}")
                continue
            seen_ids.add(oid)
            cli = clients.get(op["client"])
            if cli is None:
                errs.append(f"{w}: cliente inexistente {op['client']!r}")
                continue
            if op["channel"] not in channels:
                errs.append(f"{w}: canal inexistente {op['channel']!r}")
                continue
            if op["channel"] != cli["channel"]:
                errs.append(f"{w}: prep fora do canal contratado do cliente")
            if op["direction"] != cli["direction"]:
                errs.append(f"{w}: direction diverge do cliente")
            if op["channel"] in busy:
                errs.append(f"{w}: canal ocupado por {busy[op['channel']]}")
                continue
            if kind == "prep_cyclic":
                if not cli["needs_cyclic"]:
                    errs.append(f"{w}: cyclic p/ cliente nao-cyclic")
                    continue
                if not is_int(op["periods"]) or op["periods"] < 2:
                    errs.append(f"{w}: periods inteiro >=2")
                    continue
                if not is_int(op["period_bytes"]) or op["period_bytes"] <= 0:
                    errs.append(f"{w}: period_bytes inteiro >0")
                    continue
                if not is_int(op["buffer_bytes"]) or \
                        op["buffer_bytes"] != op["periods"] * op["period_bytes"]:
                    errs.append(f"{w}: buffer_bytes != periods*period_bytes")
                    continue
                st = {"kind": "cyclic", "periods": op["periods"],
                      "buffer": op["buffer_bytes"], "next_period": 0}
            else:
                if cli["needs_cyclic"]:
                    errs.append(f"{w}: slave p/ cliente cyclic (audio)")
                    continue
                if not is_int(op["len_bytes"]) or op["len_bytes"] <= 0:
                    errs.append(f"{w}: len_bytes inteiro >0")
                    continue
                burst, max_burst = op["burst"], ctrl.get("max_burst")
                if max_burst is None:
                    if burst is not None:
                        errs.append(f"{w}: burst sem max_burst/fonte deve ser null")
                elif burst is not None:
                    if not is_int(burst) or burst <= 0 or burst & (burst - 1):
                        errs.append(f"{w}: burst potencia de 2 >0")
                    elif burst > max_burst:
                        errs.append(f"{w}: burst excede max_burst com fonte")
                    elif op["len_bytes"] % burst:
                        errs.append(f"{w}: len_bytes nao multiplo do burst")
                st = {"kind": "slave", "periods": None, "buffer": op["len_bytes"],
                      "next_period": None}
            st.update(channel=op["channel"], client=op["client"],
                      submitted=False, issued=False, paused=False,
                      completed=False, terminated=False)
            live[oid] = st
            busy[op["channel"]] = oid
            continue
        st = live.get(oid)
        if st is None:
            errs.append(f"{w}: {kind} sobre id nao-vivo {oid}")
            continue
        if kind == "submit":
            if st["submitted"]:
                errs.append(f"{w}: submit duplicado")
            else:
                st["submitted"] = True
        elif kind == "issue":
            if not st["submitted"]:
                errs.append(f"{w}: issue antes de submit")
            elif st["issued"]:
                errs.append(f"{w}: issue duplicado")
            else:
                st["issued"] = True
        elif kind == "callback":
            if st["kind"] != "cyclic":
                errs.append(f"{w}: callback de periodo em descritor slave")
            elif not st["issued"] or st["paused"] or st["terminated"]:
                errs.append(f"{w}: callback sem cyclic ativo")
            elif not is_int(op["period_index"]) or \
                    op["period_index"] != st["next_period"]:
                errs.append(f"{w}: callback fora de ordem/wrap "
                            f"(esperado {st['next_period']})")
            else:
                st["next_period"] = (st["next_period"] + 1) % st["periods"]
        elif kind == "residue":
            if st["kind"] != "cyclic":
                errs.append(f"{w}: residue em descritor slave")
            elif not st["issued"] or st["terminated"]:
                errs.append(f"{w}: residue sem cyclic emitido")
            elif not is_int(op["residue_bytes"]) or \
                    not 0 <= op["residue_bytes"] < st["buffer"]:
                errs.append(f"{w}: residue fora de [0,buffer_bytes)")
        elif kind == "pause":
            if not st["issued"] or st["paused"] or st["terminated"] \
                    or st["completed"]:
                errs.append(f"{w}: pause sem descritor ativo")
            else:
                st["paused"] = True
        elif kind == "resume":
            if not st["paused"]:
                errs.append(f"{w}: resume sem pause")
            else:
                st["paused"] = False  # next_period preservado: nao pula
        elif kind == "complete":
            if st["kind"] == "cyclic":
                errs.append(f"{w}: cyclic nunca completa sozinho (terminate)")
            elif not st["issued"] or st["paused"] or st["completed"]:
                errs.append(f"{w}: complete sem slave ativo")
            else:
                st["completed"] = True
        elif kind == "terminate":
            if st["kind"] != "cyclic":
                errs.append(f"{w}: terminate em slave (use complete)")
            elif not st["issued"] or st["terminated"]:
                errs.append(f"{w}: terminate sem cyclic emitido")
            else:
                st["terminated"] = True
                st["paused"] = False
        elif kind == "release":
            if st["kind"] == "cyclic" and not st["terminated"]:
                errs.append(f"{w}: release cyclic sem terminate")
            elif st["kind"] == "slave" and not st["completed"]:
                errs.append(f"{w}: release slave sem complete")
            else:
                del busy[st["channel"]]
                del live[oid]
    if live:
        errs.append(f"vazamento: descritores vivos ao fim {sorted(live)}")
    if raw and not seen_ids:
        errs.append("nenhum descritor no desenho")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: dmaengine10_checker.py <descritor.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    errs = check(doc)
    for e in errs:
        print(f"FAIL {e}")
    print("PASS" if not errs else f"FAIL {len(errs)} erro(s)")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
