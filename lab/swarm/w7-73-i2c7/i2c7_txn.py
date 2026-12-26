"""w7-73-i2c7: gramatica de transacao I2C/SMBus offline (fail-closed).

Eixo novo vs lanes i2c anteriores (inventario de buses, mapa
consumidor x bus, colisoes de endereco, matriz/hipoteses de pai,
timing SCL do barramento): aqui o objeto e a *transacao planejada*
-- sequencia de mensagens, repeated START, flags i2c_msg, PEC,
retry/NACK, clock stretching e orcamento de bits/tempo no fio.

Nada executa: sem probe, scan, bind ou transferencia. Descritor
sintetico; nenhum bus/endereco aqui e fato do MT6899/rodin.
NAO-FLASHABLE, HW=0, authorizes=false.
"""

import math
import re

LANE = "w7-73-i2c7"
KERNEL = "7.3"
SPEEDS = {100_000, 400_000, 1_000_000, 3_400_000}
MAX_MSGS = 42          # teto i2cdev RDWR
MAX_LEN = 8192         # teto sintetico por transacao (bytes)
MAX_RETRIES = 3
MAX_TIMEOUT_MS = 1000
MAX_STRETCH_US = 100_000

ENVELOPE_KEYS = {"lane", "kernel", "flashable", "authorizes",
                 "hw_evidence", "transactions"}
TXN_KEYS = {"name", "bus", "address", "addressing_bits", "kind",
            "messages", "repeated_start", "stop_after", "stop_between",
            "pec", "retries", "nack_policy", "timeout_ms",
            "clock_stretch_us", "speed_hz", "budget_bits",
            "interleave_allowed"}
MSG_KEYS = {"direction", "length", "flags"}

# kind -> (direcoes esperadas, repetido_start, smbus?)
KINDS = {
    "write": (["write"], False, False),
    "read": (["read"], False, False),
    "combined_write_read": (["write", "read"], True, False),
    "smbus_quick": ([], False, True),
    "smbus_byte": (["write"], False, True),
    "smbus_byte_data": (["write"], False, True),
    "smbus_word_data": (["write"], False, True),
    "smbus_block_data": (["write"], False, True),
}
# comprimento exato (ou faixa) da unica mensagem SMBus, cmd incluido
SMBUS_LEN = {
    "smbus_byte": (1, 1),
    "smbus_byte_data": (2, 2),
    "smbus_word_data": (3, 3),
    "smbus_block_data": (3, 34),  # cmd + count + ate 32 dados
}
FLAGS_OK = {"I2C_M_RD", "I2C_M_TEN", "I2C_M_REV_DIR_ADDR"}
# mascaram erro/ausencia do escravo: proibidas neste plano, sempre
FLAGS_FORBIDDEN = {"I2C_M_IGNORE_NAK", "I2C_M_NO_RD_ACK", "I2C_M_NOSTART"}
NAME_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
BUS_RE = re.compile(r"^bus-[0-9]+$")  # rotulo sintetico, nao label DTS


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_bool(v):
    return isinstance(v, bool)


def wire_bits(txn):
    """Bits no fio: 9 por byte (8+ACK), endereco incluido por mensagem."""
    if txn.get("kind") == "smbus_quick":
        return 9
    bits = sum(9 * (m["length"] + 1) for m in txn.get("messages", [])
               if isinstance(m, dict) and _is_int(m.get("length")))
    if txn.get("pec") is True:
        bits += 9
    return bits


def _check_msg(msg, idx, txn, errs, where):
    if not isinstance(msg, dict) or set(msg) != MSG_KEYS:
        errs.append(f"{where}: mensagem {idx} chaves invalidas")
        return
    direction, length, flags = msg["direction"], msg["length"], msg["flags"]
    if direction not in ("write", "read"):
        errs.append(f"{where}: direction invalida {direction!r}")
    if not _is_int(length) or not 1 <= length <= MAX_LEN:
        errs.append(f"{where}: length invalido {length!r}")
    if (not isinstance(flags, list)
            or any(not isinstance(f, str) for f in flags)
            or len(set(flags)) != len(flags)):
        errs.append(f"{where}: flags invalidas {flags!r}")
        return
    for f in flags:
        if f in FLAGS_FORBIDDEN:
            errs.append(f"{where}: flag proibida {f}")
        elif f not in FLAGS_OK:
            errs.append(f"{where}: flag desconhecida {f}")
    if ("I2C_M_RD" in flags) != (direction == "read"):
        errs.append(f"{where}: I2C_M_RD incoerente com direction")
    if ("I2C_M_TEN" in flags) != (txn.get("addressing_bits") == 10):
        errs.append(f"{where}: I2C_M_TEN incoerente com addressing_bits")
    if "I2C_M_REV_DIR_ADDR" in flags and not (
            txn.get("addressing_bits") == 10
            and txn.get("kind") == "combined_write_read"
            and direction == "read"):
        errs.append(f"{where}: I2C_M_REV_DIR_ADDR fora de leitura 10-bit "
                    "combinada")


def _check_txn(txn, errs, seen_names):
    if not isinstance(txn, dict) or set(txn) != TXN_KEYS:
        errs.append(f"transacao chaves invalidas: {txn!r:.80}")
        return
    name = txn["name"]
    where = name if isinstance(name, str) else "?"
    if not isinstance(name, str) or not NAME_RE.match(name):
        errs.append(f"nome invalido {name!r}")
    elif name in seen_names:
        errs.append(f"nome duplicado {name}")
    seen_names.add(name)
    if not isinstance(txn["bus"], str) or not BUS_RE.match(txn["bus"]):
        errs.append(f"{where}: bus sintetico invalido {txn['bus']!r}")

    kind = txn["kind"]
    if kind not in KINDS:
        errs.append(f"{where}: kind desconhecido {kind!r}")
        return
    directions, want_repeated, is_smbus = KINDS[kind]

    bits_addr = txn["addressing_bits"]
    if not _is_int(bits_addr) or bits_addr not in (7, 10):
        errs.append(f"{where}: addressing_bits invalido {bits_addr!r}")
    addr = txn["address"]
    if not _is_int(addr):
        errs.append(f"{where}: address nao-inteiro {addr!r}")
    elif bits_addr == 7 and not 0x08 <= addr <= 0x77:
        errs.append(f"{where}: address 7-bit reservado/fora {addr:#x}")
    elif bits_addr == 10 and not 0 <= addr <= 0x3FF:
        errs.append(f"{where}: address 10-bit fora {addr:#x}")
    if is_smbus and bits_addr != 7:
        errs.append(f"{where}: SMBus exige enderecamento 7-bit")
    if kind == "read" and bits_addr == 10:
        # leitura 10-bit exige header write + repeated START antes
        errs.append(f"{where}: leitura 10-bit isolada sem header")

    for key in ("repeated_start", "stop_after", "stop_between", "pec",
                "interleave_allowed"):
        if not _is_bool(txn[key]):
            errs.append(f"{where}: {key} nao-bool {txn[key]!r}")
    if txn["repeated_start"] is not want_repeated:
        errs.append(f"{where}: repeated_start incoerente com {kind}")
    if txn["stop_after"] is not True:
        errs.append(f"{where}: transacao sem STOP final")
    if txn["stop_between"] is not False:
        errs.append(f"{where}: STOP entre mensagens quebra atomicidade")
    if txn["interleave_allowed"] is not False:
        errs.append(f"{where}: interleave permitido quebra atomicidade")
    if txn["pec"] is True and (not is_smbus or kind == "smbus_quick"):
        errs.append(f"{where}: PEC fora de SMBus com dados")

    msgs = txn["messages"]
    if not isinstance(msgs, list) or len(msgs) > MAX_MSGS:
        errs.append(f"{where}: messages invalida")
        return
    if [m.get("direction") if isinstance(m, dict) else None
            for m in msgs] != directions:
        errs.append(f"{where}: sequencia de mensagens != {kind}")
    for i, m in enumerate(msgs):
        _check_msg(m, i, txn, errs, where)
    if kind in SMBUS_LEN and len(msgs) == 1 and _is_int(msgs[0].get("length")):
        lo, hi = SMBUS_LEN[kind]
        if not lo <= msgs[0]["length"] <= hi:
            errs.append(f"{where}: length SMBus fora de [{lo},{hi}]")
    total = sum(m["length"] for m in msgs
                if isinstance(m, dict) and _is_int(m.get("length")))
    if total > MAX_LEN:
        errs.append(f"{where}: total {total} > {MAX_LEN}")

    retries, policy = txn["retries"], txn["nack_policy"]
    if not _is_int(retries) or not 0 <= retries <= MAX_RETRIES:
        errs.append(f"{where}: retries invalido {retries!r}")
    if policy not in ("abort", "retry_within_budget"):
        errs.append(f"{where}: nack_policy desconhecida {policy!r}")
    elif policy == "abort" and retries != 0:
        errs.append(f"{where}: abort com retries>0")
    elif policy == "retry_within_budget" and _is_int(retries) and retries < 1:
        errs.append(f"{where}: retry_within_budget sem retries")

    speed, timeout = txn["speed_hz"], txn["timeout_ms"]
    stretch, budget = txn["clock_stretch_us"], txn["budget_bits"]
    if not _is_int(speed) or speed not in SPEEDS:
        errs.append(f"{where}: speed_hz fora do padrao {speed!r}")
    if not _is_int(timeout) or not 1 <= timeout <= MAX_TIMEOUT_MS:
        errs.append(f"{where}: timeout_ms invalido {timeout!r}")
    if not _is_int(stretch) or not 0 <= stretch <= MAX_STRETCH_US:
        errs.append(f"{where}: clock_stretch_us invalido {stretch!r}")
    if not _is_int(budget) or budget < 1:
        errs.append(f"{where}: budget_bits invalido {budget!r}")
    if all(_is_int(v) for v in (speed, timeout, stretch, budget)) \
            and speed in SPEEDS:
        bits = wire_bits(txn)
        if not bits <= budget <= 2 * bits:
            errs.append(f"{where}: budget_bits {budget} fora de "
                        f"[{bits},{2 * bits}] (recomputado)")
        wire_us = math.ceil(bits * 1_000_000 / speed)
        if timeout * 1000 <= wire_us + stretch:
            errs.append(f"{where}: timeout {timeout}ms nao cobre fio "
                        f"{wire_us}us + stretch {stretch}us")


def check(doc):
    """Retorna lista de erros; vazia = plano coerente (nunca autoriza)."""
    errs = []
    if not isinstance(doc, dict) or set(doc) != ENVELOPE_KEYS:
        return ["envelope: chaves ausentes/desconhecidas ou nao-objeto"]
    if doc["lane"] != LANE:
        errs.append(f"lane != {LANE}")
    if doc["kernel"] != KERNEL:
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable != false")
    if doc["authorizes"] is not False:
        errs.append("authorizes != false")
    if not _is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence != 0 (inteiro)")
    txns = doc["transactions"]
    if not isinstance(txns, list) or not txns:
        errs.append("transactions vazio/nao-lista")
        return errs
    seen = set()
    for txn in txns:
        _check_txn(txn, errs, seen)
    return errs
