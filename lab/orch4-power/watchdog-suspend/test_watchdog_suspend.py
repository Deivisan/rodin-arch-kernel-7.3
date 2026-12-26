#!/usr/bin/env python3
"""Mutation tests: each tampering of a tmp copy must FAIL. Never touches HW."""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "orch4-power"
REL = ["arch/arm64/boot/dts/mediatek/mt6899.dtsi",
       "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
       "arch/arm64/configs/rodin_defconfig"]
def run(root, contract):
    return subprocess.run([sys.executable, str(HERE/"check_watchdog_suspend.py"),
                           "--root", str(root), "--contract", str(contract)],
                          capture_output=True, text=True, timeout=60).returncode
def main():
    cases = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        def fresh(name):
            root = td/name
            for rel in REL:
                (root/rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(SRC/rel, root/rel)
            # checker scans whole mediatek dir: copy it (small, text only)
            for p in (SRC/"arch/arm64/boot/dts/mediatek").glob("*.dts*"):
                shutil.copy(p, root/"arch/arm64/boot/dts/mediatek"/p.name)
            c = td/f"{name}.json"; shutil.copy(HERE/"contract.json", c)
            return root, c
        def mut(name, rel, old, new, want_fail=True):
            root, c = fresh(name); p = root/rel; t = p.read_text()
            assert old in t, (name, old); p.write_text(t.replace(old, new, 1))
            rc = run(root, c); cases.append((name, rc, want_fail))
        D, B, CFG = REL
        root, c = fresh("pristine"); cases.append(("pristine-pass", run(root, c), False))
        mut("wdt-okay-board", B, '&watchdog {\n\tstatus = "disabled";',
            '&watchdog {\n\tstatus = "okay";')
        mut("rtc-okay-board", B, '&mt6685_rtc {\n\tstatus = "disabled";',
            '&mt6685_rtc {\n\tstatus = "okay";')
        mut("spmi-okay-board", B, '&spmi {\n\tstatus = "disabled";',
            '&spmi {\n\tstatus = "okay";')
        mut("wdt-timeout", D, 'reg = <0 0x1c00b000 0 0x100>;',
            'reg = <0 0x1c00b000 0 0x100>;\n\t\t\ttimeout-sec = <30>;')
        mut("rtc-wakeup", D, 'base = <0x580>;', 'base = <0x580>;\n\t\t\t\t\twakeup-source;')
        mut("rtc-base", D, 'base = <0x580>;', 'base = <0x600>;')
        mut("rtc-irq", D, 'interrupts = <0x9 0>;', 'interrupts = <0x8 0>;')
        mut("wdt-reg", D, 'reg = <0 0x1c00b000 0 0x100>;', 'reg = <0 0x1c00b000 0 0x200>;')
        mut("s2idle-residency", D, 'min-residency-us = <4294967295>;',
            'min-residency-us = <1000>;')
        mut("localversion", CFG, 'nao-flashable', 'flashable')
        mut("wdt-config-flip", CFG, 'CONFIG_MEDIATEK_WATCHDOG=y',
            '# CONFIG_MEDIATEK_WATCHDOG is not set')
        mut("extra-okay", B, '&uart1 {\n\tstatus = "disabled";',
            '&uart1 {\n\tstatus = "okay";')
        # contract tampering
        for name, fn in [("contract-arm", lambda d: d.update(authorizes_watchdog_arm=True)),
                         ("contract-rtcwake-str", lambda d: d.update(authorizes_rtcwake="false")),
                         ("contract-suspend-proven", lambda d: d["suspend"].update(deep_proven=True)),
                         ("contract-hw", lambda d: d.update(hw_proof=1))]:
            root, c = fresh(name); d = json.loads(c.read_text()); fn(d)
            c.write_text(json.dumps(d)); cases.append((name, run(root, c), True))
    bad = [(n, rc) for n, rc, wf in cases if (rc == 0) == wf]
    for n, rc, wf in cases: print(f"{'ok' if (rc==0)!=wf else 'BAD'} {n} rc={rc} want_fail={wf}")
    print(f"{len(cases)-len(bad)}/{len(cases)} cases ok")
    return 1 if bad else 0
if __name__ == "__main__":
    sys.exit(main())
