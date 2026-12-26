"""Modelo pmic7: semantica temporal evdev do mtk-pmic-keys (offline).

Eixo novo: w1-73-pmic valida forma de rails/chip/barramento e
w1-73-keys desenha teclas (volume via gpio-keys, GPIO TBD). Aqui o
objeto e o fluxo de eventos evdev do dispositivo que o 6.6 expoe como
mtk-pmic-keys (event2, KEY 114/115/116): pareamento press/release,
framing SYN_REPORT, long-press, chord, autorepeat e stuck-key.
Nada aqui e captura real: trace e sintetico de forma ou ausente.
NAO-FLASHABLE, HW=0, authorizes=false sempre.
"""
import json

SCHEMA = "w7-73-pmic7/v1"
LANE = "w7-73-pmic7"
KERNEL = "7.3"
SOC = "MT6899"
DEVICE_NAME = "mtk-pmic-keys"
# input-event-codes: 114=KEY_VOLUMEDOWN, 115=KEY_VOLUMEUP, 116=KEY_POWER
KEYMAP = {114: "KEY_VOLUMEDOWN", 115: "KEY_VOLUMEUP", 116: "KEY_POWER"}
KEYS = [114, 115, 116]
EV_TYPES = ["EV_KEY", "EV_SYN"]
GATES = ["captura_evdev_73", "binding_pmic_keys_73", "dono_pmic_73",
         "wakeup_suspend", "long_press_power_policy", "ok_explicito_hw"]
LONG_PRESS_MS = 500
CHORD_WINDOW_MS = 150
MAX_TRACE_MS = 60000
MAX_EVENTS = 512

TOP_KEYS = {"schema", "lane", "kernel", "soc", "verdict", "authorizes",
            "flashable", "hw_executado", "gates", "estado", "device",
            "evidence", "policy", "claims", "trace", "expected"}
DEVICE_KEYS = {"name", "evdev_node_hw66", "node_number_stable",
               "keymap", "ev_types"}
EVIDENCE_KEYS = {"source", "transfers_to_73", "trace_provenance", "sha256"}
POLICY_KEYS = {"long_press_ms", "chord_window_ms", "autorepeat_allowed"}
CLAIMS_KEYS = {"bind_73", "wakeup", "reboot", "shutdown", "evtest_73"}
EVENT_KEYS = {"t_ms", "type", "code", "value"}
EXPECTED_KEYS = {"press_count", "long_presses", "chords"}
LONG_KEYS = {"code", "duration_ms"}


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


def derive(trace):
    """Deriva press_count/long_presses/chords de um trace ja pareado.

    Press = EV_KEY value 1; release = value 0. Long-press: duracao
    >= LONG_PRESS_MS, registrado na ordem do release. Chord: episodio
    em que o conjunto pressionado passa de <2 para >=2 com o press
    novo a <= CHORD_WINDOW_MS do press mais antigo ainda segurado;
    registrado uma vez por episodio, codigos ordenados.
    """
    press_count = {str(c): 0 for c in KEYS}
    long_presses, chords = [], []
    held = {}  # code -> t_ms do press
    for ev in trace:
        if ev["type"] != "EV_KEY" or ev["code"] not in KEYMAP:
            continue
        code, t = ev["code"], ev["t_ms"]
        if ev["value"] == 1:
            before = len(held)
            held[code] = t
            press_count[str(code)] += 1
            if before < 2 <= len(held) and t - min(held.values()) <= CHORD_WINDOW_MS:
                chords.append(sorted(held))
        elif ev["value"] == 0:
            start = held.pop(code, None)
            if start is not None and t - start >= LONG_PRESS_MS:
                long_presses.append({"code": code, "duration_ms": t - start})
    return {"press_count": press_count, "long_presses": long_presses,
            "chords": chords}
