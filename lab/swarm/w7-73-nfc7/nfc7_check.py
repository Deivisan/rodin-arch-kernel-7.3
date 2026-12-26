#!/usr/bin/env python3
"""Checker fail-closed do contrato ABI /dev/nq-nci (w7-73-nfc7, 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Eixo distinto das lanes irmas:
w1-73-nfc valida o descritor do controlador (barramento/GPIO/supply) e
w3-73-nfc3 o plano de sessao NCI (fases/discovery/routing/power). Aqui
o objeto e o CONTRATO USERSPACE do char device no transplante 6.6->7.3:
no /dev/nq-nci servido pelo driver nxp_i2c (fato do 6.6 dado no
handoff da lane, NAO prova de hardware no 7.3), eSE fora de escopo,
abertura exclusiva, framing de pacote NCI na fronteira read/write,
poll, ioctls fechados, mapa condicao->errno e comportamento em
suspend. Descritor sintetico: permissoes/ioctls/errnos aqui sao o
contrato proposto a conferir contra o driver vendor (fonte primaria)
antes de qualquer uso real. Qualquer duvida => FAIL.
"""
import json
import re
import sys

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence", "device"}
DEV = {"node", "driver", "bus", "ese_present", "nfcee", "permissions",
       "owner", "group", "open", "framing", "poll_events", "ioctls",
       "errors", "power"}
OPEN = {"exclusive", "max_openers", "blocking", "nonblocking"}
FRAMING = {"header_bytes", "length_field_offset", "length_includes_header",
           "max_payload_bytes", "max_packet_bytes", "read_whole_packet",
           "write_atomic", "mt_values", "gid_max", "oid_max"}
POWER = {"suspend_blocks_io", "wake_on_irq", "resume_requires_reopen"}
# MT NCI: 0=data, 1=command, 2=response, 3=notification (3 bits no byte0).
MT_ALL = {0, 1, 2, 3}
POLL = {"in", "out", "err", "hup", "pri"}
NFCEE_OK = {"host", "uicc"}  # eSE fora: nunca entra aqui
IOCTL_DIRS = {"none", "in", "out", "inout"}
IOCTL_RE = re.compile(r"^nfc7_[a-z][a-z0-9_]*$")
PERM_RE = re.compile(r"^0[67][46]0$")  # dono rw, grupo r/rw, outros nada
# Mapa fechado condicao -> errno (negativo). Trocar um errno quebra o
# contrato que o HAL/userspace espera: reprova.
ERRORS = {"second-open": -16, "oversize-write": -90, "bad-header": -22,
          "i2c-nack": -5, "io-timeout": -110, "suspended-io": -11}


def is_int(x):
    return type(x) is int  # bool e subclasse de int: rejeitado


def exact(obj, keys, where, errs):
    if type(obj) is not dict:
        errs.append(f"{where}: objeto obrigatorio")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj))} != {sorted(keys)}")
        return False
    return True


def check_open(o, errs):
    if not exact(o, OPEN, "open", errs):
        return
    for k in ("exclusive", "blocking", "nonblocking"):
        if type(o[k]) is not bool:
            errs.append(f"open.{k}: bool estrito obrigatorio")
    if not is_int(o["max_openers"]) or not 1 <= o["max_openers"] <= 4:
        errs.append("open.max_openers: inteiro em [1,4]")
    # /dev/nq-nci e de um unico dono (HAL): exclusivo <=> 1 opener.
    if o["exclusive"] is True and o["max_openers"] != 1:
        errs.append("open: exclusive exige max_openers=1")
    if o["exclusive"] is False:
        errs.append("open: /dev/nq-nci exige abertura exclusiva")
    if o["blocking"] is not True or o["nonblocking"] is not True:
        errs.append("open: blocking e nonblocking ambos exigidos")


def check_framing(f, errs):
    if not exact(f, FRAMING, "framing", errs):
        return
    # Cabecalho NCI fixo de 3 bytes; byte2 = tamanho do payload.
    if f["header_bytes"] != 3 or not is_int(f["header_bytes"]):
        errs.append("framing.header_bytes: exatamente 3")
    if f["length_field_offset"] != 2 or not is_int(f["length_field_offset"]):
        errs.append("framing.length_field_offset: exatamente 2")
    if f["length_includes_header"] is not False:
        errs.append("framing: length conta so o payload, nao o cabecalho")
    for k in ("read_whole_packet", "write_atomic"):
        if f[k] is not True:
            errs.append(f"framing.{k}: true obrigatorio (sem pacote parcial)")
    mp, mk = f["max_payload_bytes"], f["max_packet_bytes"]
    if not is_int(mp) or not 1 <= mp <= 255:
        errs.append("framing.max_payload_bytes: inteiro em [1,255] "
                    "(campo de tamanho de 1 byte)")
    if not is_int(mk) or (is_int(mp) and mk != 3 + mp):
        errs.append("framing.max_packet_bytes: deve ser 3+max_payload_bytes")
    mt = f["mt_values"]
    if (type(mt) is not list or not mt
            or any(not is_int(v) for v in mt)
            or len(set(mt)) != len(mt) or set(mt) != MT_ALL):
        errs.append("framing.mt_values: exatamente [0,1,2,3] sem duplicar")
    # GID 4 bits, OID 6 bits no cabecalho de controle.
    if f["gid_max"] != 15 or not is_int(f["gid_max"]):
        errs.append("framing.gid_max: exatamente 15")
    if f["oid_max"] != 63 or not is_int(f["oid_max"]):
        errs.append("framing.oid_max: exatamente 63")


def check_ioctls(ioctls, errs):
    if type(ioctls) is not list or not ioctls:
        errs.append("ioctls: lista nao-vazia obrigatoria")
        return
    names = []
    for i, io in enumerate(ioctls):
        if not exact(io, {"name", "direction", "arg_bytes"},
                     f"ioctls[{i}]", errs):
            continue
        n = io["name"]
        if type(n) is not str or not IOCTL_RE.match(n):
            errs.append(f"ioctls[{i}].name: prefixo nfc7_ obrigatorio")
        elif re.search(r"(^|_)ese(_|$)", n):  # reset != ese
            errs.append(f"ioctls[{i}]: eSE fora de escopo")
        names.append(n)
        if io["direction"] not in IOCTL_DIRS:
            errs.append(f"ioctls[{i}].direction invalida")
        a = io["arg_bytes"]
        if not is_int(a) or not 0 <= a <= 64:
            errs.append(f"ioctls[{i}].arg_bytes: inteiro em [0,64]")
        elif io["direction"] == "none" and a != 0:
            errs.append(f"ioctls[{i}]: direction=none exige arg_bytes=0")
        elif io["direction"] != "none" and a == 0:
            errs.append(f"ioctls[{i}]: direction com dados exige arg>0")
    if len(set(names)) != len(names):
        errs.append("ioctls: nome duplicado")


def check_errors(errors, errs):
    if type(errors) is not list or not errors:
        errs.append("errors: lista nao-vazia obrigatoria")
        return
    seen = {}
    for i, e in enumerate(errors):
        if not exact(e, {"condition", "errno"}, f"errors[{i}]", errs):
            continue
        c, v = e["condition"], e["errno"]
        if c not in ERRORS:
            errs.append(f"errors[{i}]: condicao desconhecida {c!r}")
            continue
        if c in seen:
            errs.append(f"errors: condicao duplicada {c}")
        seen[c] = v
        if not is_int(v) or v != ERRORS[c]:
            errs.append(f"errors[{i}] {c}: errno deve ser {ERRORS[c]}")
    if set(seen) != set(ERRORS):
        errs.append(f"errors: faltam {sorted(set(ERRORS) - set(seen))}")


def check(doc):
    errs = []
    if not exact(doc, TOP, "doc", errs):
        return errs
    if doc["lane"] != "w7-73-nfc7":
        errs.append("lane: deve ser w7-73-nfc7")
    if doc["kernel"] != "7.3":
        errs.append("kernel: deve ser 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable: false estrito obrigatorio")
    if doc["authorizes"] is not False:
        errs.append("authorizes: false estrito obrigatorio")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence: inteiro 0 obrigatorio")
    d = doc["device"]
    if not exact(d, DEV, "device", errs):
        return errs
    # Identidade do transplante 6.6: no e driver exatos, barramento I2C.
    if d["node"] != "/dev/nq-nci":
        errs.append("device.node: exatamente /dev/nq-nci")
    if d["driver"] != "nxp_i2c":
        errs.append("device.driver: exatamente nxp_i2c")
    if d["bus"] != "i2c":
        errs.append("device.bus: nxp_i2c e I2C, nao spi/uart")
    if d["ese_present"] is not False:
        errs.append("device.ese_present: false estrito (eSE fora)")
    nf = d["nfcee"]
    if (type(nf) is not list or not nf or len(set(nf)) != len(nf)
            or not set(nf) <= NFCEE_OK or "host" not in nf):
        errs.append("device.nfcee: subconjunto de {host,uicc} com host, "
                    "sem duplicar e sem ese")
    p = d["permissions"]
    if type(p) is not str or not PERM_RE.match(p):
        # 0600/0700 trancam o grupo do HAL; x6x/x7 da acesso a outros.
        errs.append("device.permissions: 0660/0640/0760/0740 apenas")
    for k in ("owner", "group"):
        if d[k] != "nfc":
            errs.append(f"device.{k}: exatamente nfc (nunca root)")
    check_open(d["open"], errs)
    check_framing(d["framing"], errs)
    pe = d["poll_events"]
    if (type(pe) is not list or len(set(pe)) != len(pe)
            or not set(pe) <= POLL or not {"in", "err"} <= set(pe)):
        errs.append("poll_events: subconjunto unico com in+err obrigatorios")
    check_ioctls(d["ioctls"], errs)
    check_errors(d["errors"], errs)
    pw = d["power"]
    if exact(pw, POWER, "power", errs):
        if pw["suspend_blocks_io"] is not True:
            errs.append("power.suspend_blocks_io: true obrigatorio")
        if pw["wake_on_irq"] is not True:
            errs.append("power.wake_on_irq: true obrigatorio")
        if type(pw["resume_requires_reopen"]) is not bool:
            errs.append("power.resume_requires_reopen: bool estrito")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: nfc7_check.py <contrato.json>", file=sys.stderr)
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
    print("PASS contrato /dev/nq-nci nxp_i2c (NAO-FLASHABLE, HW=0, "
          "authorizes=false, eSE fora)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
