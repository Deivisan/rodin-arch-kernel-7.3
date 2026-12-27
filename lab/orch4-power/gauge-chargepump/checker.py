#!/usr/bin/env python3
"""Fail-closed checker: BQ28Z610 gauge + BQ25985/SC858x charge pumps (rodin 7.3).

Read-only. Parses driver-data.json + DTS fragment + i2c fragment + config
fragment + defconfig as TEXT. Never touches hardware, never writes.
Anything unknown, extra, enabled or actuating => FAIL (exit 1).
"""
import argparse, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
WT = HERE.parents[2]  # raiz do repo
DEF = {
    "data": HERE / "driver-data.json",
    "dts": WT / "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "i2c": WT / "arch/arm64/boot/dts/mediatek/mt6899-i2c-spi.dtsi",
    "config": WT / "arch/arm64/configs/rodin-73-charger-battery.config",
    "defconfig": WT / "arch/arm64/configs/rodin_defconfig",
}
TOP_KEYS = {"lane","kernel","device","soc","rotulo","authorizes","executar",
            "prova_hw","veredito","worktree_base","devices",
            "buses_required_disabled","forbidden_props_anywhere",
            "forbidden_config_enabled","allowed_config","proibidos"}
DEV_KEYS = {"id","role","bus","bus_reg","addr","node_73","compatible_73",
            "compatible_vendor","node_vendor","required_status","actuation",
            "allowed_props"}

def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)

def node_body(text, node):
    """Body of `label: node { ... };` or `node { ... };` (no nested nodes)."""
    m = re.search(r"(?:\w+\s*:\s*)?" + re.escape(node) + r"\s*\{([^{}]*)\}\s*;",
                  text)
    return m.group(1) if m else None

def props(body):
    out = {}
    for stmt in body.split(";"):
        stmt = stmt.strip()
        if not stmt:
            continue
        if "=" in stmt:
            k, v = stmt.split("=", 1)
            out[k.strip()] = v.strip()
        else:
            out[stmt] = None  # boolean property
    return out

def parse_config(text):
    cfg = {}
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"(CONFIG_[A-Za-z0-9_]+)=([ymn])$", line) or \
            re.match(r"#\s+(CONFIG_[A-Za-z0-9_]+) is not set$", line)
        if m:
            # Duplicado em qualquer ordem = DUP (not-set depois =y
            # mascarava forbidden: fail-open).
            cfg[m.group(1)] = "DUP" if m.group(1) in cfg else \
                (m.group(2) if m.lastindex > 1 else "n")
    return cfg

def check(paths):
    v = []  # violations
    try:
        data = json.loads(pathlib.Path(paths["data"]).read_text())
    except Exception as e:
        return [f"driver-data unreadable: {e}"]
    if not isinstance(data, dict) or set(data) != TOP_KEYS:
        v.append(f"driver-data top keys != contract: {sorted(data) if isinstance(data,dict) else type(data)}")
        return v
    if data["rotulo"] != "NAO-FLASHABLE": v.append("rotulo != NAO-FLASHABLE")
    if data["authorizes"] is not False: v.append("authorizes is not exactly false")
    if data["executar"] is not False: v.append("executar is not exactly false")
    if type(data["prova_hw"]) is not int or data["prova_hw"] != 0:
        v.append("prova_hw is not exactly int 0")
    if data["kernel"] != "7.3" or data["device"] != "rodin" or data["soc"] != "MT6899":
        v.append("kernel/device/soc mismatch")
    if data["veredito"] != "NO_GO_ACTUATION": v.append("veredito != NO_GO_ACTUATION")
    for p in ("flash","reboot","ufs-write","carga","gauge-mac-write"):
        if p not in data["proibidos"]: v.append(f"proibidos missing {p}")

    texts = {}
    for k in ("dts","i2c","config","defconfig"):
        try:
            texts[k] = pathlib.Path(paths[k]).read_text()
        except Exception as e:
            v.append(f"{k} unreadable: {e}")
    if v and len(texts) < 4:
        return v
    dts = strip_comments(texts["dts"]); i2c = strip_comments(texts["i2c"])

    # --- devices: exact node, compatible, reg, disabled, prop allowlist ---
    seen_addr = set()
    for dev in data["devices"]:
        if not isinstance(dev, dict) or set(dev) != DEV_KEYS:
            v.append(f"device keys != contract: {dev.get('id') if isinstance(dev,dict) else dev}")
            continue
        if type(dev["addr"]) is not int or not (0x08 <= dev["addr"] <= 0x77):
            v.append(f"{dev['id']}: addr not int in 0x08..0x77")
        if dev["addr"] in seen_addr: v.append(f"{dev['id']}: duplicate addr")
        seen_addr.add(dev["addr"])
        if dev["required_status"] != "disabled":
            v.append(f"{dev['id']}: required_status != disabled")
        body = node_body(dts, dev["node_73"])
        if body is None:
            v.append(f"{dev['id']}: node {dev['node_73']} absent in DTS")
            continue
        p = props(body)
        if set(p) != set(dev["allowed_props"]):
            v.append(f"{dev['id']}: props {sorted(p)} != allowlist {sorted(dev['allowed_props'])}")
        if p.get("compatible") != f'"{dev["compatible_73"]}"':
            v.append(f"{dev['id']}: compatible {p.get('compatible')} != {dev['compatible_73']}")
        if p.get("reg") != f"<{hex(dev['addr'])}>":
            v.append(f"{dev['id']}: reg {p.get('reg')} != <{hex(dev['addr'])}>")
        if p.get("status") != '"disabled"':
            v.append(f"{dev['id']}: status {p.get('status')} != disabled (FAIL-CLOSED)")
    if seen_addr != {0x55, 0x6E, 0x6F}:
        v.append(f"addr set {sorted(hex(a) for a in seen_addr)} != 0x55/0x6e/0x6f")

    # --- forbidden props anywhere in charger DTS (outside comments) ---
    for fp in data["forbidden_props_anywhere"]:
        if re.search(r"(?<![\w-])" + re.escape(fp) + r"(?![\w-])", dts):
            v.append(f"forbidden prop present in DTS: {fp}")
    if '"okay"' in dts:
        v.append('status = "okay" present in charger DTS (FAIL-CLOSED)')

    # --- parent buses disabled in i2c fragment ---
    for bus, reg in (("i2c5","11f01000"), ("i2c10","11280000")):
        m = re.search(bus + r":\s*i2c@" + reg + r"\s*\{([^{}]*)\}", i2c)
        if not m:
            v.append(f"bus {bus}@{reg} absent in i2c fragment")
        elif 'status = "disabled"' not in m.group(1):
            v.append(f"bus {bus} not disabled (FAIL-CLOSED)")

    # --- config fragment: allowlist only, exact values ---
    frag = parse_config(texts["config"])
    for sym, val in sorted(frag.items()):
        if sym in data["forbidden_config_enabled"] and val in "ym":
            v.append(f"config fragment enables actuation driver {sym}={val}")
        if sym not in data["allowed_config"]:
            v.append(f"config fragment symbol outside allowlist: {sym}={val}")
        elif val not in data["allowed_config"][sym]:
            v.append(f"config fragment {sym}={val} not in {data['allowed_config'][sym]}")
    for sym in data["allowed_config"]:
        if sym not in frag: v.append(f"config fragment missing {sym}")

    # --- defconfig: actuation symbols are a hard FAIL, not a warning.
    # CONFIG_CHARGER_BQ25980 is treated as BQ25985-capable until its
    # of_match table is proven not to bind ti,bq25985 (fail-closed). ---
    defc = parse_config(texts["defconfig"])
    for sym in data["forbidden_config_enabled"]:
        if defc.get(sym) in ("y","m","DUP"):
            v.append(f"defconfig enables actuation-capable {sym}={defc[sym]} "
                     f"(nodes disabled today; one status flip from probe)")
    # gauge driver divergence fragment(m) vs defconfig
    if defc.get("CONFIG_MFD_MT6375_RODIN") not in (None, "m"):
        v.append("defconfig MFD_MT6375_RODIN so pode ser =m (esqueleto "
                 "fail-closed); =y/DUP e fail-open")
    if defc.get("CONFIG_BATTERY_BQ27XXX") not in (None, "m"):
        v.append(f"defconfig CONFIG_BATTERY_BQ27XXX={defc.get('CONFIG_BATTERY_BQ27XXX')} "
                 f"diverges from fragment =m (merge-order dependent)")
    if "CONFIG_BATTERY_BQ27XXX_I2C" not in defc:
        v.append("defconfig lacks CONFIG_BATTERY_BQ27XXX_I2C (fragment adds =m; "
                 "built-in core without i2c glue until merged)")
    return v

def main(argv=None):
    ap = argparse.ArgumentParser()
    for k, d in DEF.items():
        ap.add_argument(f"--{k}", default=str(d))
    a = ap.parse_args(argv)
    paths = {k: getattr(a, k) for k in DEF}
    viol = check(paths)
    if viol:
        print("FAIL gauge-chargepump (NO_GO_ACTUATION, NAO-FLASHABLE, HW=0)")
        for x in viol: print(f"  - {x}")
        return 1
    print("PASS gauge-chargepump contract (still NAO-FLASHABLE, HW=0, "
          "authorizes=false; PASS never authorizes enable/probe/carga)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
