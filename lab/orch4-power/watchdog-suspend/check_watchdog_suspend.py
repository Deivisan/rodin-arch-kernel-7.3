#!/usr/bin/env python3
"""Fail-closed audit: watchdog/RTC/suspend contract, rodin MT6899 7.3.
Offline, read-only. NEVER arms/pets watchdog, never rtcwake/suspend/hibernate,
never opens /dev/watchdog*, /dev/rtc*, /sys/power/*. PASS = still NO_GO.
Usage: check_watchdog_suspend.py [--root orch4-power] [--contract contract.json]
"""
import argparse, json, re, sys
from pathlib import Path

ERRS = []
def err(m): ERRS.append(m)
def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)
def block(text, pattern):
    """Return body of first `pattern { ... }` (brace-matched) or None; count matches."""
    ms = list(re.finditer(pattern + r"\s*\{", text))
    if len(ms) != 1:
        return None, len(ms)
    i = ms[0].end(); depth = 1; j = i
    while j < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[j], 0); j += 1
    return text[i:j-1], 1
def status_of(body):
    m = re.findall(r'status\s*=\s*"([^"]+)"\s*;', body or "")
    return m

def main():
    ap = argparse.ArgumentParser()
    here = Path(__file__).resolve().parent
    ap.add_argument("--root", default=str(here.parents[1] / "orch4-power"))
    ap.add_argument("--contract", default=str(here / "contract.json"))
    a = ap.parse_args(); root = Path(a.root)
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    dtsi_p, board_p = dts_dir / "mt6899.dtsi", dts_dir / "mt6899-rodin.dts"
    cfg_p = root / "arch/arm64/configs/rodin_defconfig"
    for p in (dtsi_p, board_p, cfg_p, Path(a.contract)):
        if not p.is_file(): err(f"missing {p}")
    if ERRS: return report()
    c = json.loads(Path(a.contract).read_text())
    # contract: exact fail-closed booleans (string "false"/0 must fail)
    for k in ("flashable","authorizes_watchdog_arm","authorizes_watchdog_pet",
              "authorizes_rtc_write","authorizes_rtcwake","authorizes_suspend",
              "authorizes_hibernate","authorizes_flash_reboot_ufs"):
        if c.get(k) is not False: err(f"contract {k} != false")
    if c.get("hw_proof") != 0 or isinstance(c.get("hw_proof"), bool): err("hw_proof != 0")
    if c["watchdog"]["pet_path_proven"] is not False: err("pet claimed proven")
    if c["suspend"]["s2idle_proven"] is not False or c["suspend"]["deep_proven"] is not False:
        err("suspend claimed proven")
    if c["rtc_chain"]["wakeup_source"] is not False: err("rtc wakeup-source claimed")

    dtsi = strip_comments(dtsi_p.read_text()); board = strip_comments(board_p.read_text())
    # 1) SoC nodes: exactly one each, disabled, exact identity, no arming props
    nodes = {
        "watchdog": r"watchdog:\s*watchdog@1c00b000",
        "spmi": r"spmi:\s*spmi@1cc04000",
        "mt6685_mfd": r"mt6685_mfd:\s*mt6685@9",
        "mt6685_rtc": r"mt6685_rtc:\s*mt6685_rtc",
    }
    bodies = {}
    for label, pat in nodes.items():
        body, n = block(dtsi, pat); bodies[label] = body
        if n != 1: err(f"dtsi {label}: {n} definitions (want 1)"); continue
        # direct status only: first status in body belongs to node for wdt/spmi/mfd;
        # rtc body has no child status, spmi body contains children -> check head segment
        head = body.split("{")[0]
        if status_of(head) != ["disabled"] and label != "mt6685_rtc":
            # spmi/mfd: status may sit after props but before first child
            if "disabled" not in status_of(head): err(f"dtsi {label} not disabled in head: {status_of(head)}")
        if label == "mt6685_rtc" and status_of(head) != ["disabled"]:
            err(f"dtsi rtc not disabled: {status_of(head)}")
        if '"okay"' in head: err(f"dtsi {label} head has okay")
    w = bodies.get("watchdog") or ""
    for s in ('"mediatek,mt6899-wdt"', '"mediatek,mt6589-wdt"', '"syscon"', '"simple-mfd"',
              "reg = <0 0x1c00b000 0 0x100>"):
        if s not in w: err(f"watchdog missing {s}")
    for bad in ("timeout-sec", "nowayout", "wakeup-source", "clocks", "interrupts",
                "reboot-mode", "syscon-reboot-mode"):
        if bad in w: err(f"watchdog has unproven prop {bad}")
    r = bodies.get("mt6685_rtc") or ""
    for s in ('"mediatek,mt6685-rtc"', "interrupts = <0x9 0>", "base = <0x580>",
              'interrupt-names = "rtc"'):
        if s not in r: err(f"rtc missing {s}")
    if "wakeup-source" in r: err("rtc wakeup-source present (wake chain unproven)")
    # 2) board overrides: redundant disabled layer must exist for all four
    for label in nodes:
        body, n = block(board, r"&" + label)
        if n != 1: err(f"board &{label}: {n} overrides (want 1)"); continue
        if status_of(body) != ["disabled"]: err(f"board &{label} status {status_of(body)}")
    # 3) whole mediatek dir (comments stripped): only uart0 okay; no wakeup/timeout anywhere
    okay = []
    for p in sorted(dts_dir.glob("*.dts*")):
        t = strip_comments(p.read_text())
        for m in re.finditer(r'([&\w@.\- ]{0,40})\{\s*status\s*=\s*"okay"', t):
            okay.append((p.name, m.group(1).strip()))
        for bad in ("wakeup-source", "timeout-sec"):
            if bad in t: err(f"{p.name}: {bad} present")
        for label in nodes:
            for m in re.finditer(r"&" + label + r"\s*\{([^}]*)\}", t):
                if '"okay"' in m.group(1): err(f"{p.name}: &{label} okay")
    if okay != [("mt6899-rodin.dts", "&uart0")]:
        err(f"status=okay set != [uart0 only]: {okay}")
    if "NAO-FLASHABLE" not in board_p.read_text(): err("board lost NAO-FLASHABLE")
    # 4) cpu-idle s2idle: present, referenced by 8 cpus, min-residency guard intact
    body, n = block(dtsi, r"s2idle:\s*s2idle")
    if n != 1: err(f"s2idle idle-state count {n}")
    else:
        for s in ("arm,psci-suspend-param = <0x020180ff>",
                  "min-residency-us = <4294967295>"):
            if s not in body: err(f"s2idle missing {s}")
    refs = len(re.findall(r"cpu-idle-states\s*=[^;]*&s2idle", dtsi))
    if refs != 8: err(f"s2idle cpu-idle refs {refs} != 8")
    if not re.search(r'psci\s*\{\s*compatible\s*=\s*"arm,psci-1\.0";\s*method\s*=\s*"smc";', dtsi):
        err("psci node diverged")
    # 5) defconfig: risky builtins recorded exactly; absence in savedefconfig != off
    cfg = {}
    for line in cfg_p.read_text().splitlines():
        m = re.match(r"(CONFIG_\w+)=(.*)", line)
        if m:
            if m.group(1) in cfg: err(f"defconfig dup {m.group(1)}")
            cfg[m.group(1)] = m.group(2)
    for k, v in c["defconfig_risky_builtin_recorded_not_authorized"].items():
        if cfg.get(k) != v: err(f"defconfig {k}={cfg.get(k)} != recorded {v} (re-audit)")
    if "nao-flashable" not in cfg.get("CONFIG_LOCALVERSION", ""):
        err("LOCALVERSION lost nao-flashable")
    # MT6397 RTC driver built-in but no mt6397 DT node: mismatch must stay recorded
    if cfg.get("CONFIG_RTC_DRV_MT6397") == "y" and "mt6397" in dtsi.lower():
        err("mt6397 appeared in DT (re-audit RTC identity)")
    return report()

def report():
    if ERRS:
        print("FAIL watchdog-suspend (fail-closed)"); [print(" -", e) for e in ERRS]; return 1
    print("PASS watchdog-suspend: NO_GO mantido (wdt/rtc disabled 2 camadas, "
          "uart0 unico okay, suspend nao provado, HW=0, nada armado)")
    return 0
if __name__ == "__main__":
    sys.exit(main())
