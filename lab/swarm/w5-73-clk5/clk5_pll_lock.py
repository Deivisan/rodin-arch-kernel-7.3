#!/usr/bin/env python3
"""w5-73-clk5: PLL lock frac-N/integer-N + SSC + timeout (mt6899, 7.3).

Offline, NAO-FLASHABLE, HW=0%. Modelo declarado/sintetico, nao captura
de DTS/HW. Eixo distinto de w1 (topckgen mux/div/gate+update), w2
(flags set_rate CCF + prepare/enable) e w3 (notifier veto + phase/duty):
a maquina de estados de lock do PLL -- cfg frac-N/integer-N com
postdiv e SSC, enable -> locking -> poll (locked|timeout) -> failed,
tempo de estabilizacao pos-lock e consumidor so sobre PLL locked.
Stdlib apenas, fail-closed: schema estrito, 1 defeito = 1 erro, op
reprovada nao e aplicada e encerra a simulacao.
"""
import argparse
import copy
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

REF_HZ = 26_000_000
PLL_KEYS = {"frac_bits", "fbdiv_min", "fbdiv_max", "postdivs", "vco_min_hz",
            "vco_max_hz", "out_min_hz", "out_max_hz", "lock_us",
            "lock_timeout_us", "stable_us", "ssc_max_ppm", "ssc_step_ppm",
            "critical", "initial_state", "initial_cfg"}
CFG_KEYS = {"fbdiv", "frac", "postdiv", "ssc_ppm"}
CONS_KEYS = {"pll", "max_hz"}
SNAP_KEYS = {"states", "cfgs", "rates_hz", "consumers_active"}
TOP_KEYS = {"schema", "gate", "qemu", "plls", "consumers", "initial",
            "ops", "final"}
OP_KEYS = {
    "cfg": {"op", "t_us", "pll", "fbdiv", "frac", "postdiv", "ssc_ppm",
            "target_hz", "tolerance_ppm"},
    "enable": {"op", "t_us", "pll"},
    "poll_lock": {"op", "t_us", "pll", "expect"},
    "disable": {"op", "t_us", "pll"},
    "consumer_start": {"op", "t_us", "consumer"},
    "consumer_stop": {"op", "t_us", "consumer"},
}


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def rate_of(cfg, frac_bits):
    """Rate exata: ref * (fbdiv + frac/2^frac_bits) / postdiv."""
    mult = Fraction(cfg["fbdiv"])
    if frac_bits:
        mult += Fraction(cfg["frac"], 1 << frac_bits)
    return REF_HZ * mult / cfg["postdiv"]


def vco_of(cfg, frac_bits):
    return rate_of(cfg, frac_bits) * cfg["postdiv"]


def ssc_bounds(rate, ssc_ppm):
    delta = rate * Fraction(ssc_ppm, 1_000_000)
    return rate - delta, rate + delta


def rate_str(rate):
    return str(rate.numerator) if rate.denominator == 1 else \
        f"{rate.numerator}/{rate.denominator}"


def chain_head(bundle):
    sealed = {k: v for k, v in bundle.items() if k != "expect_head"}
    canon = json.dumps(sealed, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False).encode()
    return hashlib.sha256(canon).hexdigest()


class Checker:
    def __init__(self, bundle):
        self.b = bundle
        self.errors = []

    def err(self, code, detail=""):
        self.errors.append({"code": code, "detail": detail})

    # ---------- schema ----------
    def schema(self):
        b = self.b
        if not isinstance(b, dict):
            self.err("SCHEMA", "bundle nao e objeto")
            return False
        keys = set(b)
        if not TOP_KEYS <= keys <= TOP_KEYS | {"expect_head"}:
            self.err("SCHEMA", f"chaves topo {sorted(keys)}")
            return False
        if b["schema"] != "w5-73-clk5/1":
            self.err("SCHEMA", "schema desconhecido")
            return False
        if "expect_head" in b and not (
                isinstance(b["expect_head"], str)
                and len(b["expect_head"]) == 64
                and all(c in "0123456789abcdef" for c in b["expect_head"])):
            self.err("SCHEMA", "expect_head nao e sha256 hex")
            return False
        gate = b["gate"]
        if not isinstance(gate, dict) or set(gate) != {
                "flashable", "hw_percent", "gate_real_closed",
                "authorizes_flip"}:
            self.err("SCHEMA", "gate chaves")
            return False
        if gate["flashable"] is not False or gate["hw_percent"] != 0 \
                or not is_int(gate["hw_percent"]) \
                or gate["gate_real_closed"] is not False \
                or gate["authorizes_flip"] is not False:
            self.err("GATE_CLAIM", "claim de gate/flash/HW")
            return False
        qemu = b["qemu"]
        if not isinstance(qemu, dict) or set(qemu) != {
                "declared_timeout_s", "executed"} \
                or not is_int(qemu["declared_timeout_s"]) \
                or not 0 < qemu["declared_timeout_s"] <= 60 \
                or not isinstance(qemu["executed"], bool):
            self.err("SCHEMA", "qemu")
            return False
        if qemu["executed"]:
            self.err("QEMU_EXECUTED", "qemu executado declarado")
            return False
        if not isinstance(b["plls"], dict) or not b["plls"]:
            self.err("SCHEMA", "plls vazio")
            return False
        for name, p in b["plls"].items():
            if not self._pll_schema(name, p):
                return False
        if not isinstance(b["consumers"], dict) or not b["consumers"]:
            self.err("SCHEMA", "consumers vazio")
            return False
        for name, c in b["consumers"].items():
            if not isinstance(c, dict) or set(c) != CONS_KEYS \
                    or c["pll"] not in b["plls"] \
                    or not is_int(c["max_hz"]) or c["max_hz"] <= 0:
                self.err("SCHEMA", f"consumer {name}")
                return False
        for snap_name in ("initial", "final"):
            if not self._snap_schema(snap_name, b[snap_name]):
                return False
        if not isinstance(b["ops"], list) or not b["ops"]:
            self.err("SCHEMA", "ops vazio")
            return False
        return True

    def _cfg_schema(self, cfg):
        return isinstance(cfg, dict) and set(cfg) == CFG_KEYS and all(
            is_int(cfg[k]) and cfg[k] >= 0 for k in CFG_KEYS) \
            and cfg["postdiv"] > 0

    def _pll_schema(self, name, p):
        if not isinstance(p, dict) or set(p) != PLL_KEYS:
            self.err("SCHEMA", f"pll {name} chaves")
            return False
        ints = PLL_KEYS - {"postdivs", "critical", "initial_state",
                           "initial_cfg"}
        if any(not is_int(p[k]) or p[k] < 0 for k in ints):
            self.err("SCHEMA", f"pll {name} int/negativo/bool")
            return False
        if not isinstance(p["critical"], bool) \
                or p["initial_state"] not in ("disabled", "locked") \
                or not isinstance(p["postdivs"], list) or not p["postdivs"] \
                or any(not is_int(d) or d <= 0 for d in p["postdivs"]) \
                or p["postdivs"] != sorted(set(p["postdivs"])) \
                or not self._cfg_schema(p["initial_cfg"]):
            self.err("SCHEMA", f"pll {name} campos")
            return False
        if p["fbdiv_min"] > p["fbdiv_max"] or p["vco_min_hz"] > p["vco_max_hz"] \
                or p["out_min_hz"] > p["out_max_hz"] \
                or p["lock_timeout_us"] == 0 \
                or (p["ssc_max_ppm"] > 0 and p["ssc_step_ppm"] == 0) \
                or (p["critical"] and p["initial_state"] != "locked"):
            self.err("SCHEMA", f"pll {name} faixas")
            return False
        # cfg inicial tem de ser ela mesma valida (sem target)
        if self._cfg_defect(name, p, p["initial_cfg"]) is not None:
            self.err("SCHEMA", f"pll {name} initial_cfg invalida")
            return False
        return True

    def _snap_schema(self, snap_name, s):
        if not isinstance(s, dict) or set(s) != SNAP_KEYS:
            self.err("SCHEMA", f"{snap_name} chaves")
            return False
        plls = set(self.b["plls"])
        if not isinstance(s["states"], dict) or set(s["states"]) != plls \
                or any(v not in ("disabled", "locking", "locked", "failed")
                       for v in s["states"].values()) \
                or not isinstance(s["cfgs"], dict) \
                or set(s["cfgs"]) != plls \
                or any(not self._cfg_schema(c) for c in s["cfgs"].values()) \
                or not isinstance(s["rates_hz"], dict) \
                or set(s["rates_hz"]) != plls \
                or any(not isinstance(v, str) or not v
                       for v in s["rates_hz"].values()) \
                or not isinstance(s["consumers_active"], list) \
                or any(c not in self.b["consumers"]
                       for c in s["consumers_active"]) \
                or len(set(s["consumers_active"])) != len(s["consumers_active"]):
            self.err("SCHEMA", f"{snap_name} celulas")
            return False
        return True

    # ---------- cfg ----------
    def _cfg_defect(self, name, p, cfg):
        """Codigo do defeito da cfg, ou None. Ordem deterministica."""
        if not p["fbdiv_min"] <= cfg["fbdiv"] <= p["fbdiv_max"]:
            return "FBDIV_RANGE"
        if cfg["frac"] and p["frac_bits"] == 0:
            return "FRAC_UNSUPPORTED"
        if p["frac_bits"] and cfg["frac"] >= (1 << p["frac_bits"]):
            return "FRAC_RANGE"
        if cfg["postdiv"] not in p["postdivs"]:
            return "POSTDIV_INVALID"
        if cfg["ssc_ppm"] and p["ssc_max_ppm"] == 0:
            return "SSC_UNSUPPORTED"
        if cfg["ssc_ppm"] > p["ssc_max_ppm"]:
            return "SSC_RANGE"
        if p["ssc_step_ppm"] and cfg["ssc_ppm"] % p["ssc_step_ppm"]:
            return "SSC_STEP"
        vco = vco_of(cfg, p["frac_bits"])
        if not p["vco_min_hz"] <= vco <= p["vco_max_hz"]:
            return "VCO_RANGE"
        lo, hi = ssc_bounds(rate_of(cfg, p["frac_bits"]), cfg["ssc_ppm"])
        if lo < p["out_min_hz"] or hi > p["out_max_hz"]:
            return "OUT_RANGE"
        return None

    # ---------- simulacao ----------
    def run(self):
        b = self.b
        head = chain_head(b) if isinstance(b, dict) else ""
        pinned = isinstance(b, dict) and b.get("expect_head") == head
        result = {
            "lane": "w5-73-clk5", "flashable": False, "hw_percent": 0,
            "authorizes": False, "authorizes_flip": False,
            "gate_real_closed": False, "chain_head": head,
            "head_pinned": pinned,
            "blocking_criteria": ["external_anchor",
                                  "real_pll_lock_capture",
                                  "hw_boot_one_block_rollback",
                                  "deivison_explicit_ok"],
            "errors": self.errors, "verdict": "FAIL",
        }
        if not self.schema():
            return result
        if "expect_head" in b and not pinned:
            self.err("ANCHOR_MISMATCH", "expect_head != chain_head")
            return result
        if pinned:
            result["blocking_criteria"].remove("external_anchor")

        state = {n: p["initial_state"] for n, p in b["plls"].items()}
        cfg = {n: copy.deepcopy(p["initial_cfg"])
               for n, p in b["plls"].items()}
        # PLL critico nasce locked e estavel desde -inf (locked_at=0,
        # stable ja cumprido por construcao: locked_at=-stable_us).
        locked_at = {n: -b["plls"][n]["stable_us"] for n in state
                     if state[n] == "locked"}
        enable_t = {}
        active = set()

        def snapshot():
            return {
                "states": dict(state),
                "cfgs": copy.deepcopy(cfg),
                "rates_hz": {n: rate_str(rate_of(cfg[n],
                                                 b["plls"][n]["frac_bits"]))
                             for n in cfg},
                "consumers_active": sorted(active),
            }

        if snapshot() != {**b["initial"],
                          "consumers_active":
                          sorted(b["initial"]["consumers_active"])}:
            self.err("INITIAL_SNAPSHOT", "snapshot inicial diverge")
            return result

        last_t = None
        for op in b["ops"]:
            if not self._op(op, state, cfg, locked_at, enable_t, active,
                            last_t):
                return result
            last_t = op["t_us"]

        if snapshot() != {**b["final"],
                          "consumers_active":
                          sorted(b["final"]["consumers_active"])}:
            self.err("FINAL_SNAPSHOT", "snapshot final diverge")
            return result
        quiescent = not active and all(
            state[n] == ("locked" if b["plls"][n]["critical"]
                         else "disabled") for n in state)
        if not quiescent:
            self.err("FINAL_NOT_QUIESCENT",
                     "consumidor ativo ou PLL nao-critico nao-disabled")
            return result
        result["verdict"] = "OFFLINE_PASS_GATE_OPEN"
        return result

    def _op(self, op, state, cfg, locked_at, enable_t, active, last_t):
        b = self.b
        if not isinstance(op, dict) or op.get("op") not in OP_KEYS \
                or set(op) != OP_KEYS[op["op"]] \
                or not is_int(op["t_us"]) or op["t_us"] < 0:
            self.err("SCHEMA", f"op {op!r:.80}")
            return False
        if last_t is not None and op["t_us"] < last_t:
            self.err("TIME_REGRESSION", f"t={op['t_us']} < {last_t}")
            return False
        kind, t = op["op"], op["t_us"]
        if kind in ("consumer_start", "consumer_stop"):
            return self._consumer_op(op, state, cfg, locked_at, active)
        name = op["pll"]
        if name not in b["plls"]:
            self.err("UNKNOWN_PLL", str(name))
            return False
        p = b["plls"][name]
        if kind == "cfg":
            return self._cfg_op(op, name, p, state, cfg)
        if kind == "enable":
            if state[name] != "disabled":
                self.err("ENABLE_NOT_DISABLED", f"{name}={state[name]}")
                return False
            state[name] = "locking"
            enable_t[name] = t
            return True
        if kind == "poll_lock":
            if op["expect"] not in ("locked", "timeout"):
                self.err("SCHEMA", "expect")
                return False
            if state[name] != "locking":
                self.err("POLL_NOT_LOCKING", f"{name}={state[name]}")
                return False
            will_lock = p["lock_us"] <= p["lock_timeout_us"]
            ready_t = enable_t[name] + (p["lock_us"] if will_lock
                                        else p["lock_timeout_us"])
            if t < ready_t:
                self.err("LOCK_POLL_EARLY", f"{name} t={t} < {ready_t}")
                return False
            outcome = "locked" if will_lock else "timeout"
            if op["expect"] != outcome:
                self.err("LOCK_EXPECT_MISMATCH",
                         f"{name} expect={op['expect']} real={outcome}")
                return False
            if will_lock:
                state[name] = "locked"
                locked_at[name] = enable_t[name] + p["lock_us"]
            else:
                state[name] = "failed"
            return True
        if kind == "disable":
            if p["critical"]:
                self.err("DISABLE_CRITICAL", name)
                return False
            if any(b["consumers"][c]["pll"] == name for c in active):
                self.err("DISABLE_WITH_CONSUMER", name)
                return False
            if state[name] == "disabled":
                self.err("DISABLE_UNDERFLOW", name)
                return False
            if state[name] == "locking":
                self.err("DISABLE_WHILE_LOCKING", name)
                return False
            state[name] = "disabled"  # locked ou failed (limpa falha)
            locked_at.pop(name, None)
            return True
        self.err("SCHEMA", kind)  # inalcancavel
        return False

    def _cfg_op(self, op, name, p, state, cfg):
        new = {k: op[k] for k in CFG_KEYS}
        if any(not is_int(op[k]) or op[k] < 0
               for k in CFG_KEYS | {"target_hz", "tolerance_ppm"}) \
                or op["target_hz"] == 0 or new["postdiv"] == 0:
            self.err("SCHEMA", "cfg ints")
            return False
        if state[name] == "failed":
            self.err("CFG_WHILE_FAILED", name)
            return False
        if state[name] != "disabled":
            self.err("CFG_WHILE_ACTIVE", f"{name}={state[name]}")
            return False
        if new == cfg[name]:
            self.err("CFG_NOOP", name)
            return False
        defect = self._cfg_defect(name, p, new)
        if defect:
            self.err(defect, name)
            return False
        rate = rate_of(new, p["frac_bits"])
        err_ppm = abs(rate - op["target_hz"]) * 1_000_000 / op["target_hz"]
        if err_ppm > op["tolerance_ppm"]:
            self.err("TARGET_TOLERANCE",
                     f"{name} rate={rate_str(rate)} alvo={op['target_hz']}")
            return False
        cfg[name] = new
        return True

    def _consumer_op(self, op, state, cfg, locked_at, active):
        b = self.b
        name = op["consumer"]
        if name not in b["consumers"]:
            self.err("UNKNOWN_CONSUMER", str(name))
            return False
        cons = b["consumers"][name]
        pll = cons["pll"]
        if op["op"] == "consumer_stop":
            if name not in active:
                self.err("CONSUMER_STOP_UNDERFLOW", name)
                return False
            active.discard(name)
            return True
        if name in active:
            self.err("CONSUMER_ALREADY_ACTIVE", name)
            return False
        if state[pll] != "locked":
            self.err("CONSUMER_NOT_LOCKED", f"{name} pll={state[pll]}")
            return False
        stable_t = locked_at[pll] + b["plls"][pll]["stable_us"]
        if op["t_us"] < stable_t:
            self.err("LOCK_NOT_STABLE", f"{name} t={op['t_us']} < {stable_t}")
            return False
        p = b["plls"][pll]
        _, hi = ssc_bounds(rate_of(cfg[pll], p["frac_bits"]),
                           cfg[pll]["ssc_ppm"])
        if hi > cons["max_hz"]:
            self.err("SSC_EXCEEDS_CONSUMER",
                     f"{name} hi={rate_str(hi)} max={cons['max_hz']}")
            return False
        active.add(name)
        return True


def check(bundle):
    return Checker(bundle).run()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fixture")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--expect-head")
    args = ap.parse_args(argv)
    try:
        bundle = json.loads(Path(args.fixture).read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL SCHEMA {exc}")
        return 1
    if args.expect_head:
        bundle = {**bundle, "expect_head": args.expect_head}
    result = check(bundle)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        codes = ",".join(e["code"] for e in result["errors"]) or "-"
        print(f"{result['verdict']} head={result['chain_head']} "
              f"pinned={result['head_pinned']} errors={codes}")
    return 0 if result["verdict"] == "OFFLINE_PASS_GATE_OPEN" else 1


if __name__ == "__main__":
    sys.exit(main())
