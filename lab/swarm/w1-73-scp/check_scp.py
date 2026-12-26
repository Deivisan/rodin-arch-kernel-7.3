#!/usr/bin/env python3
"""Checker fail-closed SCP (lane w1-73-scp, Linux 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Valida um descritor JSON sintetico
do subsistema SCP (System Control Processor): cores, firmware (presenca,
hash, tamanho vs regiao), regioes de memoria (firmware/shared/log, sem
overlap), canais IPI/mailbox (core/regiao compartilhada existentes,
payload cabendo na regiao, IRQ unica) e a sequencia de ciclo de vida
(load -> start -> open -> send -> close -> stop -> unload) como maquina
de estados com teardown limpo obrigatorio.

Nao afirma fatos de hardware MT6899/rodin: ids, enderecos, IRQs, nomes e
limites sao os declarados no descritor e conferidos apenas quanto a
consistencia interna. Carregar firmware, bootar core ou enviar IPI de
verdade nunca e autorizado aqui (load_authorized deve ser false).
Qualquer duvida de tipo, campo ausente/desconhecido ou regra violada
=> FAIL (fail-closed). check() nunca levanta excecao em entrada malformada.
"""
import json
import re
import sys

TOP_KEYS = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
            "cores", "firmware", "regions", "channels", "sequence"}
REGION_KINDS = {"firmware", "shared", "log"}
DIRECTIONS = {"ap_to_scp", "scp_to_ap", "bidirectional"}
ACTIONS = {"load_firmware", "start_core", "open_channel", "send_ipi",
           "close_channel", "stop_core", "unload_firmware"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado aqui


def is_name(x):
    return type(x) is str and bool(x.strip())


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    extra = set(doc) - TOP_KEYS
    if extra:
        errs.append(f"chaves desconhecidas: {sorted(extra)}")
    missing = TOP_KEYS - set(doc)
    if missing:
        errs.append(f"chaves ausentes: {sorted(missing)}")
        return errs
    if doc["lane"] != "w1-73-scp":
        errs.append("lane != w1-73-scp")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")

    names = set()

    def reg_name(n, where):
        if not is_name(n):
            errs.append(f"{where}: nome vazio/invalido")
            return False
        if n in names:
            errs.append(f"{where}: nome duplicado {n}")
            return False
        names.add(n)
        return True

    def as_list(key):
        if type(doc[key]) is not list:
            errs.append(f"{key} deve ser lista")
            return []
        return doc[key]

    # --- Cores: >=1, id/nome unicos
    cores = {}  # name -> id
    core_ids = set()
    for c in as_list("cores"):
        if type(c) is not dict or set(c) != {"name", "id"}:
            errs.append("core: chaves devem ser {name,id}")
            continue
        ok_name = reg_name(c["name"], "core")
        if not is_int(c["id"]) or c["id"] < 0:
            errs.append(f"{c['name']}: id inteiro >=0")
        elif c["id"] in core_ids:
            errs.append(f"core id duplicado: {c['id']}")
        else:
            core_ids.add(c["id"])
        if ok_name:
            cores[c["name"]] = c["id"]
    if not cores:
        errs.append("cores vazio: SCP sem core nao passa")

    # --- Regioes: alinhadas 4K, sem overlap, >=1 firmware e >=1 shared
    regions = {}  # name -> (kind, size)
    spans = []
    kinds_seen = set()
    for r in as_list("regions"):
        if type(r) is not dict or set(r) != {"name", "kind", "base", "size"}:
            errs.append("region: chaves devem ser {name,kind,base,size}")
            continue
        ok_name = reg_name(r["name"], "region")
        if type(r["kind"]) is not str or r["kind"] not in REGION_KINDS:
            errs.append(f"{r['name']}: kind invalido {r['kind']!r}")
            continue
        kinds_seen.add(r["kind"])
        if not (is_int(r["base"]) and is_int(r["size"])) or r["base"] < 0 or r["size"] <= 0:
            errs.append(f"{r['name']}: base>=0 size>0 inteiros")
            continue
        if r["base"] % 0x1000 or r["size"] % 0x1000:
            errs.append(f"{r['name']}: regiao desalinhada de pagina (4K)")
            continue
        spans.append((r["base"], r["base"] + r["size"], r["name"]))
        if ok_name:
            regions[r["name"]] = (r["kind"], r["size"])
    for kind in ("firmware", "shared"):
        if kind not in kinds_seen:
            errs.append(f"regions: falta regiao kind={kind}")
    spans.sort()
    for (a0, a1, an), (b0, b1, bn) in zip(spans, spans[1:]):
        if b0 < a1:
            errs.append(f"region: overlap {an} x {bn}")
    fw_capacity = sum(size for kind, size in regions.values() if kind == "firmware")

    # --- Firmware: presenca coerente com hash/tamanho; load nunca autorizado
    fw = doc["firmware"]
    fw_present = None
    if type(fw) is not dict or set(fw) != {"name", "present", "size", "sha256",
                                            "load_authorized"}:
        errs.append("firmware: chaves devem ser "
                    "{name,present,size,sha256,load_authorized}")
        fw = {}
    if fw:
        if not is_name(fw["name"]) or "/" in fw["name"] or "\\" in fw["name"]:
            errs.append("firmware.name deve ser basename nao-vazio (sem path)")
        if fw["load_authorized"] is not False:
            errs.append("firmware.load_authorized deve ser false (bool)")
        if type(fw["present"]) is not bool:
            errs.append("firmware.present deve ser bool")
        else:
            fw_present = fw["present"]
        if not is_int(fw["size"]) or fw["size"] < 0:
            errs.append("firmware.size inteiro >=0")
        elif fw_present is True:
            if fw["size"] == 0:
                errs.append("firmware presente com size 0")
            if fw_capacity and fw["size"] > fw_capacity:
                errs.append(f"firmware.size {fw['size']} excede regiao "
                            f"firmware ({fw_capacity})")
            if type(fw["sha256"]) is not str or not SHA256_RE.match(fw["sha256"]):
                errs.append("firmware presente exige sha256 de 64 hex minusculos")
        elif fw_present is False:
            if fw["size"] != 0:
                errs.append("firmware ausente com size != 0")
            if fw["sha256"] is not None:
                errs.append("firmware ausente exige sha256 null")

    # --- Canais IPI: core/regiao shared existentes, payload cabe, IRQ unica
    channels = {}  # name -> core name
    chan_ids, irqs = set(), {}
    for ch in as_list("channels"):
        if type(ch) is not dict or set(ch) != {"name", "id", "core", "region",
                                                "direction", "max_payload", "irq"}:
            errs.append("channel: chaves devem ser {name,id,core,region,"
                        "direction,max_payload,irq}")
            continue
        ok_name = reg_name(ch["name"], "channel")
        if not is_int(ch["id"]) or ch["id"] < 0:
            errs.append(f"{ch['name']}: id inteiro >=0")
        elif ch["id"] in chan_ids:
            errs.append(f"channel id duplicado: {ch['id']}")
        else:
            chan_ids.add(ch["id"])
        if not is_name(ch["core"]) or ch["core"] not in cores:
            errs.append(f"{ch['name']}: core desconhecido {ch['core']!r}")
        region = regions.get(ch["region"]) if is_name(ch["region"]) else None
        if region is None:
            errs.append(f"{ch['name']}: region desconhecida {ch['region']!r}")
        elif region[0] != "shared":
            errs.append(f"{ch['name']}: region {ch['region']} nao e shared "
                        f"(kind={region[0]})")
        if type(ch["direction"]) is not str or ch["direction"] not in DIRECTIONS:
            errs.append(f"{ch['name']}: direction invalida {ch['direction']!r}")
        if not is_int(ch["max_payload"]) or ch["max_payload"] <= 0:
            errs.append(f"{ch['name']}: max_payload inteiro >0")
        else:
            if ch["max_payload"] % 4:
                errs.append(f"{ch['name']}: max_payload nao multiplo de 4")
            if region is not None and ch["max_payload"] > region[1]:
                errs.append(f"{ch['name']}: max_payload excede regiao shared")
        if not is_int(ch["irq"]) or ch["irq"] <= 0:
            errs.append(f"{ch['name']}: irq inteiro >0")
        elif ch["irq"] in irqs:
            errs.append(f"irq duplicada: {ch['irq']} ({irqs[ch['irq']]} x {ch['name']})")
        else:
            irqs[ch["irq"]] = ch["name"]
        if ok_name and is_name(ch["core"]):
            channels[ch["name"]] = ch["core"]

    # --- Sequencia: maquina de estados, teardown limpo no fim
    seq = as_list("sequence")
    if fw_present is False and seq:
        errs.append("firmware ausente com sequence nao-vazia")
    loaded, running, opened = False, set(), set()
    for i, step in enumerate(seq):
        if type(step) is not dict or set(step) != {"action", "target"}:
            errs.append(f"sequence[{i}]: chaves devem ser {{action,target}}")
            continue
        action, target = step["action"], step["target"]
        if type(action) is not str or action not in ACTIONS:
            errs.append(f"sequence[{i}]: action proibida/desconhecida {action!r}")
            continue
        if action in ("load_firmware", "unload_firmware"):
            if target is not None:
                errs.append(f"sequence[{i}]: {action} exige target null")
                continue
            if action == "load_firmware":
                if fw_present is not True:
                    errs.append(f"sequence[{i}]: load sem firmware presente")
                elif loaded or running or opened:
                    errs.append(f"sequence[{i}]: load duplicado/com core ativo")
                else:
                    loaded = True
            else:
                if not loaded:
                    errs.append(f"sequence[{i}]: unload sem load")
                elif running or opened:
                    errs.append(f"sequence[{i}]: unload com core/canal ativo")
                else:
                    loaded = False
        elif action in ("start_core", "stop_core"):
            if not is_name(target) or target not in cores:
                errs.append(f"sequence[{i}]: core desconhecido {target!r}")
                continue
            if action == "start_core":
                if not loaded:
                    errs.append(f"sequence[{i}]: start_core antes de load_firmware")
                elif target in running:
                    errs.append(f"sequence[{i}]: start_core duplicado {target}")
                else:
                    running.add(target)
            else:
                if target not in running:
                    errs.append(f"sequence[{i}]: stop_core de core parado {target}")
                elif any(channels.get(c) == target for c in opened):
                    errs.append(f"sequence[{i}]: stop_core com canal aberto {target}")
                else:
                    running.discard(target)
        else:  # open_channel / send_ipi / close_channel
            if not is_name(target) or target not in channels:
                errs.append(f"sequence[{i}]: canal desconhecido {target!r}")
                continue
            if action == "open_channel":
                if channels[target] not in running:
                    errs.append(f"sequence[{i}]: open_channel com core parado {target}")
                elif target in opened:
                    errs.append(f"sequence[{i}]: open_channel duplicado {target}")
                else:
                    opened.add(target)
            elif action == "send_ipi":
                if target not in opened:
                    errs.append(f"sequence[{i}]: send_ipi em canal fechado {target}")
            else:
                if target not in opened:
                    errs.append(f"sequence[{i}]: close_channel de canal fechado {target}")
                else:
                    opened.discard(target)
    if loaded or running or opened:
        errs.append(f"teardown sujo: loaded={loaded} running={sorted(running)} "
                    f"open={sorted(opened)}")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: check_scp.py <descritor.json>")
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 2
    errs = check(doc)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS descritor SCP consistente (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
