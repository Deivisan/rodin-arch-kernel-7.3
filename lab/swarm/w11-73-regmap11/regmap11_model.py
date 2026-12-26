"""Modelo regmap11: desenho de cache/volatile de regmap (offline).

Eixo novo: w1-73-pmic valida forma de chip/barramento/rails e
w7-73-pmic7 a semantica evdev das teclas do PMIC. Aqui o objeto e o
desenho da config regmap que um driver PMIC/SoC do rodin usaria:
cache_type (none/flat/rbtree/maple), reg/val/pad bits, stride,
max_register, flag masks e os conjuntos readable/writeable/volatile/
precious. Registradores reais sao null (NAO_EXTRAIDO honesto): nenhum
endereco, volatile ou precious do aparelho e afirmado. Fixtures de
desenho sao sinteticas de forma. NAO-FLASHABLE, HW=0,
authorizes=false sempre.
"""
import json

SCHEMA = "w11-73-regmap11/v1"
LANE = "w11-73-regmap11"
KERNEL = "7.3"
SOC = "MT6899"
CACHE_TYPES = ["none", "flat", "rbtree", "maple"]
REG_BITS = [8, 16, 32]
VAL_BITS = [8, 16, 32]
MAX_PAD_BITS = 16
MAX_STRIDE = 256
MAX_REGISTER_CAP = 0xFFFFFF        # teto de sanidade de forma
MAX_FLAT_ENTRIES = 65536           # flat aloca array: teto de forma
MAX_RANGES = 64                    # por conjunto
GATES = ["extracao_regmap_vendor", "binding_regmap_73",
         "dono_regmap_73", "cache_sync_suspend",
         "volatile_hw_validado", "ok_explicito_hw"]
# Fontes que podem apresentar desenho hoje; binding e schema, datasheet
# ausente e hw73 impossivel (HW=0): nenhum dos tres apresenta dado.
SOURCES = ["sintetico_forma", "vendor", "serie", "hw66"]

TOP_KEYS = {"schema", "lane", "kernel", "soc", "verdict", "authorizes",
            "flashable", "hw_executado", "gates", "estado", "config",
            "registers", "evidence", "claims", "expected"}
CONFIG_KEYS = {"cache_type", "reg_bits", "val_bits", "pad_bits",
               "reg_stride", "max_register", "cache_bypass",
               "use_single_rw", "read_flag_mask", "write_flag_mask"}
REGISTERS_KEYS = {"readable", "writeable", "volatile", "precious"}
RANGE_KEYS = {"min", "max"}
EVIDENCE_KEYS = {"source", "transfers_to_73", "sha256"}
CLAIMS_KEYS = {"bind_73", "cache_coerente_hw", "leitura_hw",
               "escrita_hw", "cache_sync_resume"}
EXPECTED_KEYS = {"readable_regs", "writeable_regs", "volatile_regs",
                 "precious_regs", "cacheable_regs", "flat_entries"}


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def load_strict(text):
    """JSON estrito: chave duplicada, NaN/Infinity e float sao FAIL."""
    def no_dup(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"chave JSON duplicada: {k}")
            out[k] = v
        return out

    def no_const(name):
        raise ValueError(f"constante JSON proibida: {name}")

    def no_float(s):
        raise ValueError(f"float proibido: {s}")

    return json.loads(text, object_pairs_hook=no_dup,
                      parse_constant=no_const, parse_float=no_float)


def count_regs(ranges, stride):
    """Registradores enderecaveis nos ranges, passo = stride."""
    return sum((r["max"] - r["min"]) // stride + 1 for r in ranges)


def derive(config, registers):
    """Derivado exato do desenho ja validado em forma.

    cacheable = readable - volatile - precious (volatile/precious sao
    subconjuntos disjuntos de readable, conferido no checker): e o que
    o cache de fato pode servir sem tocar o hardware. flat_entries e
    o tamanho do array do cache flat (null nos outros tipos).
    """
    stride = config["reg_stride"]
    readable = count_regs(registers["readable"], stride)
    volatile = count_regs(registers["volatile"], stride)
    precious = count_regs(registers["precious"], stride)
    flat = None
    if config["cache_type"] == "flat":
        flat = config["max_register"] // stride + 1
    return {
        "readable_regs": readable,
        "writeable_regs": count_regs(registers["writeable"], stride),
        "volatile_regs": volatile,
        "precious_regs": precious,
        "cacheable_regs": readable - volatile - precious,
        "flat_entries": flat,
    }
