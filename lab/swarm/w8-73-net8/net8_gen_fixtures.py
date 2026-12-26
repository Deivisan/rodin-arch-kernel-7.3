#!/usr/bin/env python3
"""Regenera fixtures sinteticas w8-73-net8 (pass-*/fail-*). Offline."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from net8_checker import compute_declared  # noqa: E402
import net8_matrix as M  # noqa: E402

HERE = Path(__file__).resolve().parent


def sample(t, carrier="up", event="none", epoch=0, **counters):
    s = {"t_ms": t, "epoch": epoch, "carrier": carrier, "event": event}
    for c in M.COUNTERS:
        s[c] = counters.get(c, 0)
    return s


def trace(iface, samples, mtu=1500):
    return {"iface": iface, "kind": M.IFACE_KIND[iface], "mtu": mtu,
            "samples": samples, "declared": compute_declared(samples)}


def manifest(traces):
    total_dropped = sum(t["declared"]["dropped_delta"] for t in traces)
    ecm = next(t for t in traces if t["iface"] == "usb0")
    return {
        "schema": M.SCHEMA, "kernel": M.KERNEL, "device": M.DEVICE,
        "soc": M.SOC, "verdict": M.VERDICT, "hw_percent": 0,
        "flashable": False, "authorizes": False, "authorizes_flash": False,
        "authorizes_write": False, "authorizes_network_change": False,
        "executes_hardware": False, "mode": M.MODE,
        "reference_66": {"usb_ecm_acm_drops": 0, "proves_73": False},
        "control_channel": {"kind": "acm", "counted_as_net": False,
                            "drops_attributed": 0},
        "traces": traces,
        "summary": {
            "traces": len(traces),
            "total_flaps": sum(t["declared"]["carrier_flaps"] for t in traces),
            "total_dropped_delta": total_dropped,
            "any_drop": total_dropped > 0,
            "ecm_zero_drop_in_trace": ecm["declared"]["dropped_delta"] == 0,
        },
    }


def ecm_estavel():
    return trace("usb0", [
        sample(0, rx_bytes=1400, tx_bytes=1400, rx_packets=10, tx_packets=10),
        sample(1000, rx_bytes=15400, tx_bytes=8400, rx_packets=110, tx_packets=60),
        sample(2000, rx_bytes=29400, tx_bytes=15400, rx_packets=210, tx_packets=110),
    ])


def wlan_flap():
    return trace("wlan0", [
        sample(0, rx_bytes=1400, tx_bytes=1400, rx_packets=10, tx_packets=10),
        sample(1000, carrier="down", event="carrier_down",
               rx_bytes=8400, tx_bytes=8400, rx_packets=60, tx_packets=60),
        sample(2000, carrier="down",
               rx_bytes=8400, tx_bytes=8400, rx_packets=60, tx_packets=60),
        sample(3000, event="carrier_up",
               rx_bytes=8400, tx_bytes=8400, rx_packets=60, tx_packets=60),
        sample(4000, rx_bytes=15400, tx_bytes=15400, rx_packets=110,
               tx_packets=110, rx_dropped=2),
    ])


def base():
    return manifest([ecm_estavel(), wlan_flap()])


def build():
    out = {}
    out["pass-ecm-wlan-flap-declarado"] = base()

    # reenumeracao: epoch+1, contadores zeram sem somar atraves da fronteira
    ecm_re = trace("usb0", [
        sample(0, rx_bytes=14000, tx_bytes=14000, rx_packets=100, tx_packets=100),
        sample(1000, carrier="down", event="carrier_down",
               rx_bytes=28000, tx_bytes=28000, rx_packets=200, tx_packets=200),
        sample(2000, carrier="down", event="reenumerate", epoch=1),
        sample(3000, event="carrier_up", epoch=1),
        sample(4000, epoch=1, rx_bytes=7000, tx_bytes=7000,
               rx_packets=50, tx_packets=50),
    ])
    ccmni = trace("ccmni0", [
        sample(0, rx_bytes=1400, tx_bytes=1400, rx_packets=10, tx_packets=10),
        sample(1000, rx_bytes=15400, tx_bytes=15400, rx_packets=110,
               tx_packets=110, rx_dropped=1, rx_errors=1),
        sample(2000, rx_bytes=29400, tx_bytes=29400, rx_packets=210,
               tx_packets=210, rx_dropped=1, rx_errors=1),
    ])
    out["pass-reenumerate-epoch-ccmni-drop"] = manifest([ecm_re, ccmni])

    # suspend/resume explica gap longo; contadores congelam no meio
    wlan_susp = trace("wlan0", [
        sample(0, rx_bytes=1400, tx_bytes=1400, rx_packets=10, tx_packets=10),
        sample(1000, carrier="down", event="suspend",
               rx_bytes=8400, tx_bytes=8400, rx_packets=60, tx_packets=60),
        sample(2000, carrier="down",
               rx_bytes=8400, tx_bytes=8400, rx_packets=60, tx_packets=60),
        sample(120000, event="resume",
               rx_bytes=8400, tx_bytes=8400, rx_packets=60, tx_packets=60),
        sample(121000, rx_bytes=15400, tx_bytes=15400, rx_packets=110,
               tx_packets=110),
    ])
    out["pass-suspend-resume-gap"] = manifest([ecm_estavel(), wlan_susp])

    # tudo parado: zero trafego, zero flap, zero drop (sintetico, HW=0)
    parado = manifest([
        trace("usb0", [sample(0, carrier="down"), sample(1000, carrier="down"),
                       sample(2000, carrier="down")]),
        trace("lo", [sample(0), sample(1000), sample(2000)], mtu=9000),
    ])
    out["pass-tudo-parado-zero"] = parado

    def fail(name, mutate):
        m = copy.deepcopy(base())
        mutate(m)
        out[f"fail-{name}"] = m

    fail("flashable-true", lambda m: m.update(flashable=True))
    fail("authorizes-true", lambda m: m.update(authorizes=True))
    fail("authorizes-zero", lambda m: m.update(authorizes_network_change=0))
    fail("hw-percent-nao-zero", lambda m: m.update(hw_percent=10))
    fail("hw-percent-bool", lambda m: m.update(hw_percent=False))
    fail("kernel-66", lambda m: m.update(kernel="6.6"))
    fail("chave-desconhecida", lambda m: m.update(extra="x"))
    fail("referencia-prova-73",
         lambda m: m["reference_66"].update(proves_73=True))
    fail("acm-contado-como-rede",
         lambda m: m["control_channel"].update(counted_as_net=True))
    fail("acm-recebe-drop",
         lambda m: m["control_channel"].update(drops_attributed=3))
    fail("sem-ecm", lambda m: m["traces"].pop(0))
    fail("iface-duplicada",
         lambda m: m["traces"].append(copy.deepcopy(m["traces"][0])))
    fail("kind-trocado", lambda m: m["traces"][0].update(kind="wlan"))
    fail("mtu-bool", lambda m: m["traces"][0].update(mtu=True))
    fail("contador-regride-sem-epoch",
         lambda m: m["traces"][0]["samples"][2].update(rx_bytes=100))
    fail("epoch-sem-reset",
         lambda m: m["traces"][0]["samples"][2].update(epoch=1))
    fail("reset-sem-epoch",
         lambda m: m["traces"][0]["samples"][2].update(event="reset"))
    fail("trafego-carrier-down",
         lambda m: m["traces"][1]["samples"][2].update(
             rx_bytes=9800, rx_packets=70))
    fail("carrier-up-sem-transicao",
         lambda m: m["traces"][0]["samples"][1].update(event="carrier_up"))
    fail("gap-sem-explicacao",
         lambda m: m["traces"][0]["samples"][2].update(t_ms=999000))
    fail("t-nao-monotonico",
         lambda m: m["traces"][0]["samples"][2].update(t_ms=1000))
    fail("bytes-sem-pacotes",
         lambda m: m["traces"][0]["samples"][2].update(
             rx_packets=m["traces"][0]["samples"][1]["rx_packets"]))
    fail("pacote-maior-que-mtu",
         lambda m: m["traces"][0]["samples"][2].update(rx_bytes=999999))
    fail("drop-subdeclarado",
         lambda m: m["traces"][1]["declared"].update(dropped_delta=0))
    fail("ppm-errado",
         lambda m: m["traces"][1]["declared"].update(drop_ratio_ppm=0))
    fail("summary-any-drop-mentira",
         lambda m: m["summary"].update(any_drop=False))
    fail("summary-ecm-zero-mentira",
         lambda m: m["summary"].update(ecm_zero_drop_in_trace=False))
    fail("chave-identidade",
         lambda m: m["traces"][0].update(mac_address="redacted"))
    fail("evento-desconhecido",
         lambda m: m["traces"][0]["samples"][1].update(event="link_up"))
    fail("carrier-unknown",
         lambda m: m["traces"][0]["samples"][1].update(carrier="unknown"))

    # flap storm: duas transicoes a 50ms (debounce 100ms)
    storm = copy.deepcopy(base())
    w = storm["traces"][1]
    w["samples"][2].update(t_ms=1050, carrier="up", event="carrier_up")
    w["declared"] = compute_declared(w["samples"])
    storm["summary"]["total_flaps"] = sum(
        t["declared"]["carrier_flaps"] for t in storm["traces"])
    out["fail-flap-storm"] = storm

    # carrier_up direto durante suspend, sem resume
    susp = manifest([ecm_estavel(), copy.deepcopy(wlan_susp)])
    susp["traces"][1]["samples"][3].update(event="carrier_up")
    out["fail-carrier-up-em-suspend"] = susp
    return out


def main():
    fixtures = build()
    target = HERE / "fixtures"
    target.mkdir(exist_ok=True)
    for old in target.glob("*.json"):
        old.unlink()
    for name, data in sorted(fixtures.items()):
        (target / f"{name}.json").write_text(
            json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    n_pass = sum(n.startswith("pass-") for n in fixtures)
    print(f"{len(fixtures)} fixtures ({n_pass} pass, "
          f"{len(fixtures) - n_pass} fail)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
