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
    # --- vigia-1913: fail-open do original (todos passavam) ---
    # flip contrabandeado: status nao era lido
    "status_okay": BASE.replace(
        'status = "disabled";\n            thermal-sensors = <&lvts 0>',
        'status = "okay";\n            thermal-sensors = <&lvts 0>'),
    # segunda status contrabandeada apos a disabled
    "status_duplicado_okay": BASE.replace(
        'status = "disabled";\n            thermal-sensors = <&lvts 0>',
        'status = "disabled"; status = "okay";\n'
        '            thermal-sensors = <&lvts 0>'),
    # segunda thermal-zones ignorada (so a primeira era lida)
    "segunda_thermal_zones": BASE +
        '\nthermal-zones { evil { status = "okay"; }; };\n',
    # filho desconhecido pulado em silencio, conteudo nao validado
    "filho_desconhecido": BASE.replace(
        "            cooling-maps {",
        "            cooling-map { map0 { trip = <&fantasma>; }; };\n"
        "            cooling-maps {"),
    # chave extra em zona/trip/map
    "chave_extra_zona": BASE.replace(
        "thermal-sensors = <&lvts 0>;",
        "thermal-sensors = <&lvts 0>; foo-bar = <1>;"),
    "chave_extra_trip": BASE.replace(
        'type = "passive";', 'type = "passive"; foo = <1>;'),
    "chave_extra_map": BASE.replace(
        "contribution = <100>;", "contribution = <100>; foo = <1>;"),
    # contrabando apos virgula: segunda referencia nao era lida
    "sensor_contrabando": BASE.replace(
        "thermal-sensors = <&lvts 1>;",
        "thermal-sensors = <&lvts 1>, <&fantasma 0>;"),
    "trip_contrabando": BASE.replace(
        "trip = <&cpu_trip>;", "trip = <&cpu_trip>, <&soc_trip>;"),
    "device_contrabando": BASE.replace(
        "cooling-device = <&cpu0 0 1>;",
        "cooling-device = <&cpu0 0 1>, <&fantasma 0 1>;"),
    # canal LVTS fora da faixa real 0..28
    "canal_fora_da_faixa": BASE.replace(
        "thermal-sensors = <&lvts 1>;", "thermal-sensors = <&lvts 29>;"),
    # delegacao morta: alvo sem #cooling-cells
    "device_sem_cooling_cells": BASE.replace(
        "#cooling-cells = <2>; ", ""),
    # celulas divergentes do #cooling-cells declarado
    "device_celulas_erradas": BASE.replace(
        "cooling-device = <&cpu0 0 1>;", "cooling-device = <&cpu0 0>;"),
    # label de trip duplicado (dict sobrescrevia em silencio)
    "trip_label_duplicado": BASE.replace("cpu_crit:", "cpu_trip:"),
    # cooling-maps vazio / map duplicado
    "cooling_maps_vazio": BASE.replace(
        "        };\n        cpu-little {",
        "            cooling-maps { };\n        };\n        cpu-little {"),
    "map_duplicado": BASE.replace(
        """                    cooling-max-level = <1>;
                };
            };""",
        """                    cooling-max-level = <1>;
                };
                map0 {
                    trip = <&cpu_trip>;
                    cooling-device = <&cpu0 0 1>;
                    contribution = <100>;
                    cooling-min-level = <0>;
                    cooling-max-level = <1>;
                };
            };"""),
    # override &label reescrevendo trip fora da zona
    "override_trip": BASE.replace(
        "\n};\n", "\n    &cpu_trip { temperature = <1>; };\n};\n"),
    # --- thermal-2310: override fora da zona em forma equivalente
    # (todos passavam em 2abcc0a; so &label { era barrado) ---
    # path-ref flipando zona disabled -> okay na fusao do dtc
    "path_ref_flip": BASE +
        '\n&{/thermal-zones/cpu-little} { status = "okay"; };\n',
    # path-ref contrabandeando zona nova dentro de thermal-zones
    "path_ref_new_zone": BASE +
        '\n&{/thermal-zones} { evil { status = "okay"; }; };\n',
    # delete fora da zona apagando trip/zona conferidos
    "delete_node_trip": BASE + "\n/delete-node/ &cpu_trip;\n",
    "delete_node_path": BASE +
        "\n/delete-node/ &{/thermal-zones/cpu-little};\n",
    # overlay mirando trip por target e zona por target-path
    "overlay_target_trip": BASE +
        "\n/ { fragment@0 { target = <&cpu_trip>; "
        "__overlay__ { temperature = <1>; }; }; };\n",
    "overlay_target_path": BASE +
        '\n/ { fragment@0 { '
        'target-path = "/thermal-zones/cpu-little"; '
        '__overlay__ { status = "okay"; }; }; };\n',
    # override do cooling-device mudando #cooling-cells validado
    "cooling_override_cells": BASE +
        "\n&cpu0 { #cooling-cells = <0>; };\n",
    # comentario-fake em string escondendo 2a thermal-zones do
    # checker (strip nao string-aware); dtc funde as duas
    "fake_block_comment_str":
        '/ { a = "/*"; };\n'
        'thermal-zones { evil { status = "okay"; '
        'thermal-sensors = <&lvts 2>; trips { e_trip: e-trip { '
        'temperature = <50000>; hysteresis = <1000>; '
        'type = "passive"; }; }; }; };\n'
        '/ { b = "*/"; };\n' + BASE,
    "fake_line_comment_str":
        '/ { a = "//"; }; '
        'thermal-zones { evil { status = "okay"; }; };\n' + BASE,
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
