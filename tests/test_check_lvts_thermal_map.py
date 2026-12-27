#!/usr/bin/env python3
"""Mutantes do check-lvts-thermal-map: cada um tem que reprovar."""
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).resolve().parent.parent / "scripts" / \
    "check-lvts-thermal-map.py"

BASE = """
/ {
    cpu0: cpu@0 { #cooling-cells = <2>; status = "disabled"; };
    thermal-zones {
        soc-max {
            status = "disabled";
            thermal-sensors = <&lvts 0>;
            trips {
                soc_trip: soc-max-trip {
                    temperature = <119000>;
                    hysteresis = <2000>;
                    type = "critical";
                };
            };
        };
        cpu-little {
            status = "disabled";
            thermal-sensors = <&lvts 1>;
            trips {
                cpu_trip: cpu-trip {
                    temperature = <90000>;
                    hysteresis = <2000>;
                    type = "passive";
                };
                cpu_crit: cpu-crit {
                    temperature = <119000>;
                    hysteresis = <2000>;
                    type = "critical";
                };
            };
            cooling-maps {
                map0 {
                    trip = <&cpu_trip>;
                    cooling-device = <&cpu0 0 1>;
                    contribution = <100>;
                    cooling-min-level = <0>;
                    cooling-max-level = <1>;
                };
            };
        };
    };
};
"""

MUTANTS = {
    # referencia de trip pendurada (label inexistente)
    "trip_pendurada": BASE.replace("trip = <&cpu_trip>",
                                   "trip = <&nao_existe>"),
    # trip de outra zona
    "trip_outra_zona": BASE.replace("trip = <&cpu_trip>",
                                    "trip = <&soc_trip>"),
    # cooling-device pendurado
    "device_pendurado": BASE.replace("cooling-device = <&cpu0 0 1>",
                                     "cooling-device = <&fantasma 0 1>"),
    # contribution fora de 0..100
    "contribution_101": BASE.replace("contribution = <100>",
                                     "contribution = <101>"),
    # niveis invertidos
    "level_invertido": BASE.replace("cooling-min-level = <0>",
                                    "cooling-min-level = <2>"),
    # trips nao monotonicos (critical antes do passive, menor depois)
    "trip_invertido": BASE.replace("temperature = <90000>",
                                   "temperature = <125000>"),
    # histerese >= temperatura
    "histerese_maior": BASE.replace(
        "temperature = <90000>;\n                    hysteresis = <2000>",
        "temperature = <90000>;\n                    hysteresis = <90000>"),
    # canal LVTS duplicado entre zonas
    "canal_duplicado": BASE.replace("thermal-sensors = <&lvts 1>",
                                    "thermal-sensors = <&lvts 0>"),
    # zona sem trip (contagem global esconderia: outra zona tem 2)
    "zona_sem_trip": BASE.replace(
        """            trips {
                soc_trip: soc-max-trip {
                    temperature = <119000>;
                    hysteresis = <2000>;
                    type = "critical";
                };
            };
""", "            trips { };\n"),
}


def run(dts):
    p = subprocess.run([sys.executable, str(CHECKER), "--dts", "-"],
                       input=dts, capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def main():
    rc, out = run(BASE)
    assert rc == 0, f"base deveria passar: {out}"
    print(f"base PASS {out}")
    for name, dts in MUTANTS.items():
        assert dts != BASE, f"mutante {name} nao alterou a base"
        rc, out = run(dts)
        assert rc != 0, f"mutante {name} passou: {out}"
        print(f"mutante {name} FAIL-ok {out}")
    print("TEST_LVTS_THERMAL_MAP_OK")


if __name__ == "__main__":
    main()
