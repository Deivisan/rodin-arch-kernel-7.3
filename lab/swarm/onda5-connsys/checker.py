"""Checker Onda5 wifi-bt+gps connsys 7.3 base c05b172.
Fail-closed: sem WMT, sem firmware load, sem power-on, sem RF.
Dupla posse: cada recurso tem exatamente UM dono; wifi/bt so
compartilham via connsys_core (dono unico), gps nao reivindica
recursos wifi/bt e vice-versa. PASS nao autoriza HW (HW0)."""
import json
import re
import sys

BASE = "c05b172"
SOC = "mt6899"
OPS = {"inspect", "stat", "hash_double_read", "probe_state",
       "nmea_parse_offline", "list_owners"}
NODES = {"/dev/stpwmt", "/dev/wmtWifi", "/dev/stpbt", "/dev/stpgps"}
OWNER = {"connsys_core": "connsys", "stp_channel": "connsys",
         "clock_26m": "connsys", "firmware_combo": "connsys",
         "nvram_wifi": "wifi", "nvram_bt": "bt", "nvram_gps": "gps",
         "antenna_wifi_bt": "connsys", "antenna_gps": "gps",
         "wmt_cmd_channel": "connsys"}
FORBIDDEN = {"power_on", "power_off", "wmt_command", "wmt",
             "firmware_load", "firmware_download", "rf_test", "rf_tx",
             "set_mac", "efuse_write", "gnss_start", "inject_location",
             "ioctl", "write", "erase", "flash", "reboot", "exec", "shell"}
TOP = {"base", "soc", "flashable", "authorizes_hw", "authorizes_write",
       "authorizes_rf", "operations", "owners"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")

def _scan(x, path=""):
    errs = []
    if isinstance(x, dict):
        for k, v in x.items():
            if str(k).lower() in FORBIDDEN:
                errs.append("proibido %s/%s" % (path, k))
            errs += _scan(v, "%s/%s" % (path, k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            errs += _scan(v, "%s[%d]" % (path, i))
    elif isinstance(x, str) and x.lower() in FORBIDDEN:
        errs.append("proibido valor %s=%s" % (path, x))
    return errs

def check(m):
    e = []
    if not isinstance(m, dict):
        return ["manifesto nao-objeto"]
    if set(m) != TOP:
        e.append("chaves topo %s" % sorted(set(m) ^ TOP))
    if m.get("base") != BASE:
        e.append("base != c05b172")
    if m.get("soc") != SOC:
        e.append("soc != mt6899")
    for k in ("flashable", "authorizes_hw", "authorizes_write", "authorizes_rf"):
        if m.get(k) is not False:
            e.append(k + " deve ser false exato")
    e += _scan(m.get("operations"), "operations")
    ops = m.get("operations")
    if not isinstance(ops, list) or not ops:
        e.append("operations vazio")
    else:
        for i, op in enumerate(ops):
            if not isinstance(op, dict) or set(op) - {"op", "node", "sha256_a", "sha256_b", "state"}:
                e.append("op[%d] chaves" % i)
                continue
            if op.get("op") not in OPS:
                e.append("op[%d] nao permitida %r" % (i, op.get("op")))
            if op.get("node") is not None and op.get("node") not in NODES:
                e.append("op[%d] node fora allowlist" % i)
            if op.get("op") == "hash_double_read":
                a, b = op.get("sha256_a"), op.get("sha256_b")
                if not (isinstance(a, str) and HEX64.match(a) and a == b):
                    e.append("op[%d] hash dupla leitura divergente/invalido" % i)
            if op.get("op") == "probe_state" and op.get("state") not in ("off", "absent", "unknown_proved"):
                e.append("op[%d] estado nao provado off/absent" % i)
            if op.get("op") == "nmea_parse_offline" and op.get("node") is not None:
                e.append("op[%d] NMEA offline nao pode ter node/device" % i)
    owners = m.get("owners")
    if not isinstance(owners, dict):
        e.append("owners nao-objeto")
    else:
        for res, expected in OWNER.items():
            if res not in owners:
                e.append("recurso sem dono " + res)
                continue
            v = owners[res]
            if isinstance(v, list):
                e.append("dupla posse %s: %s" % (res, v))
                continue
            if v != expected:
                e.append("dono errado %s: %r != %r" % (res, v, expected))
        for res in owners:
            if res not in OWNER:
                e.append("recurso desconhecido " + res)
    return e

def main(argv):
    if len(argv) != 2:
        print("uso: checker.py manifesto.json")
        return 2
    try:
        with open(argv[1]) as fh:
            m = json.load(fh)
    except Exception as ex:
        print("FAIL json: %s" % ex)
        return 1
    errs = check(m)
    if errs:
        print("FAIL")
        for x in errs:
            print(" -", x)
        return 1
    print("PASS (offline, HW0, nao autoriza execucao)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
