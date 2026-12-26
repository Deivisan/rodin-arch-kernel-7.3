import copy
import json
import pathlib

H = "a" * 64
PASS = {"base": "c05b172", "soc": "mt6899", "flashable": False,
        "authorizes_hw": False, "authorizes_write": False,
        "authorizes_rf": False,
        "operations": [
            {"op": "inspect", "node": "/dev/stpwmt"},
            {"op": "probe_state", "node": "/dev/stpgps", "state": "off"},
            {"op": "hash_double_read", "node": "/dev/wmtWifi",
             "sha256_a": H, "sha256_b": H},
            {"op": "nmea_parse_offline"},
            {"op": "list_owners"}],
        "owners": {"connsys_core": "connsys", "stp_channel": "connsys",
                   "clock_26m": "connsys", "firmware_combo": "connsys",
                   "nvram_wifi": "wifi", "nvram_bt": "bt",
                   "nvram_gps": "gps", "antenna_wifi_bt": "connsys",
                   "antenna_gps": "gps", "wmt_cmd_channel": "connsys"}}

def mut(fn):
    m = copy.deepcopy(PASS)
    fn(m)
    return m

FIXTURES = {
    "pass-base": PASS,
    "pass-gps-absent": mut(lambda m: m["operations"].__setitem__(
        1, {"op": "probe_state", "node": "/dev/stpgps", "state": "absent"})),
    "fail-base-errada": mut(lambda m: m.__setitem__("base", "deadbee")),
    "fail-flashable": mut(lambda m: m.__setitem__("flashable", True)),
    "fail-power-on": mut(lambda m: m["operations"].append(
        {"op": "power_on", "node": "/dev/stpwmt"})),
    "fail-wmt-aninhado": mut(lambda m: m["operations"].append(
        {"op": "inspect", "node": "/dev/stpwmt", "state": "wmt_command"})),
    "fail-firmware-load": mut(lambda m: m["operations"].append(
        {"op": "firmware_load"})),
    "fail-dupla-posse-core": mut(lambda m: m["owners"].__setitem__(
        "connsys_core", ["wifi", "bt"])),
    "fail-dupla-posse-antena": mut(lambda m: m["owners"].__setitem__(
        "antenna_wifi_bt", ["wifi", "gps"])),
    "fail-gps-dono-wifi": mut(lambda m: m["owners"].__setitem__(
        "nvram_wifi", "gps")),
    "fail-wifi-dono-gps": mut(lambda m: m["owners"].__setitem__(
        "antenna_gps", "wifi")),
    "fail-sem-dono": mut(lambda m: m["owners"].pop("clock_26m")),
    "fail-hash-divergente": mut(lambda m: m["operations"][2].__setitem__(
        "sha256_b", "b" * 64)),
    "fail-nmea-com-device": mut(lambda m: m["operations"].__setitem__(
        3, {"op": "nmea_parse_offline", "node": "/dev/stpgps"})),
    "fail-estado-on": mut(lambda m: m["operations"][1].__setitem__(
        "state", "on")),
    "fail-node-fora": mut(lambda m: m["operations"][0].__setitem__(
        "node", "/dev/ttyS0")),
}

if __name__ == "__main__":
    d = pathlib.Path(__file__).parent / "fixtures"
    d.mkdir(exist_ok=True)
    for k, v in FIXTURES.items():
        (d / (k + ".json")).write_text(json.dumps(v, indent=1) + "\n")
    print(len(FIXTURES), "fixtures")
