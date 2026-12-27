#!/usr/bin/env python3
"""Mutantes do check-rodin-lvts-trips: banda de histerese x gap."""
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).resolve().parent.parent / "scripts" / \
    "check-rodin-lvts-trips.py"

BASE = """
/ {
    thermal-zones {
        cpu {
            status = "disabled";
            thermal-sensors = <&lvts 1>;
            trips {
                cpu-passive {
                    temperature = <90000>;
                    hysteresis = <2000>;
                    type = "passive";
                };
                cpu-critical {
                    temperature = <119000>;
                    hysteresis = <2000>;
                    type = "critical";
                };
            };
        };
    };
};
"""

# gap 1000 < hysteresis 2000: limpeza 117000 cruza o passive 118000.
# check-lvts-thermal-map aceita este mutante (medido em 134af0a).
MUTANTS = {
    "histerese_cruza_anterior": BASE.replace("<90000>", "<118000>"),
    # gap == hysteresis: limpeza == trip anterior, tambem cruza.
    "histerese_igual_gap": BASE.replace("<90000>", "<117000>"),
    "trip_nao_cresce": BASE.replace("<90000>", "<125000>"),
    "type_invalido": BASE.replace('"critical"', '"fatal"'),
}

# gap 2001 > hysteresis 2000: limite valido, tem que passar.
OK_LIMITE = BASE.replace("<90000>", "<116999>")


def run(dts):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--dts", "-"],
        input=dts, capture_output=True, text=True)


def main():
    failures = []
    if run(BASE).returncode != 0:
        failures.append("base deveria passar")
    if run(OK_LIMITE).returncode != 0:
        failures.append("ok_limite deveria passar")
    for name, dts in MUTANTS.items():
        if run(dts).returncode == 0:
            failures.append(f"{name} deveria reprovar")
    if failures:
        print("FAIL", failures)
        return 1
    print(f"OK base+limite passam, {len(MUTANTS)} mutantes reprovam")
    return 0


if __name__ == "__main__":
    sys.exit(main())
