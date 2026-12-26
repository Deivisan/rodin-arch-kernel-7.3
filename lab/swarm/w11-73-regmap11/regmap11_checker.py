"""Checker fail-closed regmap11: cache/volatile de regmap (offline).

NAO-FLASHABLE, HW=0, authorizes=false, verdict BLOCKED sempre: mesmo
um desenho completo e coerente continua bloqueado. Registradores
reais null (NAO_EXTRAIDO); desenho so sintetico de forma ou com
proveniencia vendor/serie/hw66 (hw66 nao transfere para 7.3).
"""
import re
import sys

from regmap11_model import (
    CACHE_TYPES, CLAIMS_KEYS, CONFIG_KEYS, EVIDENCE_KEYS, EXPECTED_KEYS,
    GATES, KERNEL, LANE, MAX_FLAT_ENTRIES, MAX_PAD_BITS, MAX_RANGES,
    MAX_REGISTER_CAP, MAX_STRIDE, RANGE_KEYS, REGISTERS_KEYS, REG_BITS,
    SCHEMA, SOC, SOURCES, TOP_KEYS, VAL_BITS, count_regs, derive,
    is_int, load_strict,
)

SHA_RE = re.compile(r"^[0-9a-f]{64}$")


class Fail(Exception):
    pass


def exact_keys(obj, keys, where):
    if not isinstance(obj, dict):
        raise Fail(f"{where}: esperado objeto")
    if set(obj) != keys:
        raise Fail(f"{where}: chaves {sorted(obj)} != {sorted(keys)}")


def check_top(doc):
    exact_keys(doc, TOP_KEYS, "topo")
    if doc["schema"] != SCHEMA or doc["lane"] != LANE:
        raise Fail("schema/lane divergentes")
    if doc["kernel"] != KERNEL or doc["soc"] != SOC:
        raise Fail("kernel/soc divergentes")
    if doc["verdict"] != "BLOCKED":
        raise Fail("verdict tem de ser BLOCKED")
    for k in ("authorizes", "flashable"):
        if doc[k] is not False:
            raise Fail(f"{k} tem de ser false (bool de verdade)")
    if not is_int(doc["hw_executado"]) or doc["hw_executado"] != 0:
        raise Fail("hw_executado tem de ser int 0")
    exact_keys(doc["gates"], set(GATES), "gates")
    for g in GATES:
        if doc["gates"][g] != "NAO-RODADO":
            raise Fail(f"gate {g} tem de ser NAO-RODADO")
    exact_keys(doc["claims"], CLAIMS_KEYS, "claims")
    for k, v in doc["claims"].items():
        if v is not False:
            raise Fail(f"claim {k} tem de ser false")


def check_evidence(ev, estado):
    exact_keys(ev, EVIDENCE_KEYS, "evidence")
    if ev["transfers_to_73"] is not False:
        raise Fail("transfers_to_73 tem de ser false")
    if estado == "NAO_EXTRAIDO":
        if ev["source"] != "nenhuma" or ev["sha256"] is not None:
            raise Fail("NAO_EXTRAIDO: source nenhuma e sha256 null")
    else:
        if ev["source"] not in SOURCES:
            raise Fail(f"source {ev['source']!r} nao apresenta desenho "
                       "(binding/datasheet/hw73 nao apresentam)")
        if not isinstance(ev["sha256"], str) or not SHA_RE.match(ev["sha256"]):
            raise Fail("sha256 tem de ser 64 hex minusculo")


def check_config(cfg):
    exact_keys(cfg, CONFIG_KEYS, "config")
    if cfg["cache_type"] not in CACHE_TYPES:
        raise Fail(f"cache_type {cfg['cache_type']!r} desconhecido")
    if cfg["reg_bits"] not in REG_BITS or not is_int(cfg["reg_bits"]):
        raise Fail("reg_bits fora de 8/16/32")
    if cfg["val_bits"] not in VAL_BITS or not is_int(cfg["val_bits"]):
        raise Fail("val_bits fora de 8/16/32")
    if not is_int(cfg["pad_bits"]) or not 0 <= cfg["pad_bits"] <= MAX_PAD_BITS:
        raise Fail("pad_bits fora de 0..16")
    if cfg["reg_bits"] + cfg["pad_bits"] > 32:
        raise Fail("reg_bits+pad_bits passa de 32")
    stride = cfg["reg_stride"]
    if not is_int(stride) or not 1 <= stride <= MAX_STRIDE \
            or stride & (stride - 1):
        raise Fail("reg_stride tem de ser potencia de dois em 1..256")
    for k in ("cache_bypass", "use_single_rw"):
        if not isinstance(cfg[k], bool):
            raise Fail(f"{k} tem de ser bool de verdade")
    if cfg["cache_bypass"] and cfg["cache_type"] != "none":
        raise Fail("cache_bypass inicial true com cache ligado: "
                   "desenho se anula")
    max_reg = cfg["max_register"]
    if cfg["cache_type"] == "flat" and max_reg is None:
        raise Fail("cache flat exige max_register (array dimensionado)")
    if max_reg is not None:
        if not is_int(max_reg) or not 0 <= max_reg <= MAX_REGISTER_CAP:
            raise Fail("max_register fora do teto de sanidade")
        if max_reg % stride:
            raise Fail("max_register desalinhado do stride")
        if max_reg >= (1 << cfg["reg_bits"]):
            raise Fail("max_register nao cabe em reg_bits")
        if cfg["cache_type"] == "flat" \
                and max_reg // stride + 1 > MAX_FLAT_ENTRIES:
            raise Fail("cache flat passa do teto de entradas de forma")
    masks = {}
    for k in ("read_flag_mask", "write_flag_mask"):
        m = cfg[k]
        if not is_int(m) or not 0 <= m < (1 << cfg["reg_bits"]):
            raise Fail(f"{k} fora da largura de reg_bits")
        if max_reg is not None and m & max_reg:
            raise Fail(f"{k} invade bits de endereco de max_register")
        masks[k] = m
    if masks["read_flag_mask"] & masks["write_flag_mask"]:
        raise Fail("read/write flag masks se sobrepoem")


def check_ranges(ranges, name, cfg):
    if not isinstance(ranges, list) or len(ranges) > MAX_RANGES:
        raise Fail(f"{name}: lista de ate {MAX_RANGES} ranges")
    stride = cfg["reg_stride"]
    prev_max = None
    for r in ranges:
        exact_keys(r, RANGE_KEYS, f"{name}[]")
        if not is_int(r["min"]) or not is_int(r["max"]):
            raise Fail(f"{name}: min/max tem de ser int (bool nao passa)")
        if r["min"] < 0 or r["min"] > r["max"]:
            raise Fail(f"{name}: range invertido/negativo")
        if r["min"] % stride or r["max"] % stride:
            raise Fail(f"{name}: range desalinhado do stride")
        if cfg["max_register"] is not None and r["max"] > cfg["max_register"]:
            raise Fail(f"{name}: range passa de max_register")
        if prev_max is not None and r["min"] <= prev_max + stride:
            raise Fail(f"{name}: ranges sobrepostos/desordenados/"
                       "adjacentes nao fundidos (forma canonica)")
        prev_max = r["max"]


def subset(inner, outer):
    """Todo range inner contido na uniao dos outer (ordenados)."""
    for r in inner:
        cur = r["min"]
        for o in outer:
            if o["min"] <= cur <= o["max"]:
                cur = o["max"] + 1
            if cur > r["max"]:
                break
        if cur <= r["max"]:
            return False
    return True


def overlaps(a, b):
    return any(x["min"] <= y["max"] and y["min"] <= x["max"]
               for x in a for y in b)


def check_registers(regs, cfg):
    exact_keys(regs, REGISTERS_KEYS, "registers")
    for name in ("readable", "writeable", "volatile", "precious"):
        check_ranges(regs[name], name, cfg)
    if not regs["readable"]:
        raise Fail("readable vazio: desenho sem registrador legivel")
    if cfg["cache_type"] == "none" and (regs["volatile"] or regs["precious"]):
        raise Fail("sem cache, volatile/precious nao tem efeito: "
                   "desenho incoerente")
    if not subset(regs["volatile"], regs["readable"]):
        raise Fail("volatile fora de readable (volatile so faz sentido "
                   "em registrador legivel)")
    if not subset(regs["precious"], regs["readable"]):
        raise Fail("precious fora de readable")
    if overlaps(regs["volatile"], regs["precious"]):
        raise Fail("volatile e precious se sobrepoem: sempre ler do HW "
                   "vs nunca ler (clear-on-read) e contradicao")
    if cfg["cache_type"] != "none":
        derived = derive(cfg, regs)
        if derived["cacheable_regs"] == 0:
            raise Fail("cache ligado mas nada cacheavel "
                       "(volatile+precious cobrem readable): cache morto")


def validate(doc):
    if not isinstance(doc, dict):
        raise Fail("documento tem de ser objeto")
    check_top(doc)
    estado = doc["estado"]
    if estado == "NAO_EXTRAIDO":
        if doc["config"] is not None or doc["registers"] is not None \
                or doc["expected"] is not None:
            raise Fail("NAO_EXTRAIDO: config/registers/expected null "
                       "(registrador solto e FAIL)")
        check_evidence(doc["evidence"], estado)
        return "PASS NAO_EXTRAIDO (registradores null, BLOCKED)"
    if estado != "DESENHO":
        raise Fail(f"estado {estado!r} desconhecido")
    if doc["config"] is None or doc["registers"] is None:
        raise Fail("DESENHO parcial: config e registers obrigatorios")
    check_evidence(doc["evidence"], estado)
    check_config(doc["config"])
    check_registers(doc["registers"], doc["config"])
    exact_keys(doc["expected"], EXPECTED_KEYS, "expected")
    for k, v in doc["expected"].items():
        if v is not None and not is_int(v):
            raise Fail(f"expected.{k} tem de ser int ou null")
    derived = derive(doc["config"], doc["registers"])
    if doc["expected"] != derived:
        raise Fail(f"expected {doc['expected']} != derivado {derived}")
    return (f"PASS DESENHO cache={doc['config']['cache_type']} "
            f"cacheable={derived['cacheable_regs']} (BLOCKED)")


def main(argv):
    if len(argv) != 2:
        print("uso: regmap11_checker.py <arquivo.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"IO: {exc}", file=sys.stderr)
        return 2
    try:
        doc = load_strict(text)
        print(validate(doc))
        return 0
    except (ValueError, Fail) as exc:
        print(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
