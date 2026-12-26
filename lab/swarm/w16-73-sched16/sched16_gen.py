#!/usr/bin/env python3
"""Gera os JSON w16-73-sched16 a partir do modelo (--check confere).

NAO-FLASHABLE/NO_GO_SCHED16, prova_hw=0, authorizes=false,
placar 54/190 delta 0. Presenca null e latencia/metrica null.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sched16_modelo import (ACOES_PROIBIDAS, CAMPOS_NULL, EIXOS,
                            KERNEL, LANE, MATRIZ, PLACAR, PROIBIDAS,
                            REGRAS, ROTULO, SOC, VEREDITO)

FILES = {"matriz": "matriz.json", "desenho": "desenho.json",
         "proibicoes": "proibicoes.json"}


def _base(notas):
    return {"lane": LANE, "kernel": KERNEL, "soc": SOC,
            "rotulo": ROTULO, "veredito": VEREDITO, "prova_hw": 0,
            "placar": PLACAR, "placar_delta": 0,
            "flashable": False, "authorizes": False,
            "authorizes_flash": False, "authorizes_probe": False,
            "authorizes_write": False, "presenca_alegada": False,
            "latencia_alegada": False, "notas": notas}


def build_bundle():
    matriz = _base("matriz de desenho scheduler core: presenca e "
                   "latencia null")
    matriz["eixos"] = list(EIXOS)
    matriz["matriz"] = [dict(r, presente_rodin=None, metrica=None,
                             resultado_hw=None, provado_rodin=False)
                        for r in MATRIZ]
    desenho = _base("desenho scheduler core sem presenca nem "
                    "latencia alegadas")
    desenho.update({c: None for c in CAMPOS_NULL})
    desenho["latencia_executada_hw"] = False
    desenho["regras"] = list(REGRAS)
    proib = _base("proibicoes scheduler core intactas, desenho nao "
                  "autoriza nada")
    proib["proibidas"] = list(PROIBIDAS)
    proib["acoes_proibidas"] = list(ACOES_PROIBIDAS)
    return {"matriz": matriz, "desenho": desenho, "proibicoes": proib}


def main(argv):
    bundle = build_bundle()
    if "--check" in argv:
        for k, fn in FILES.items():
            atual = json.loads((HERE / fn).read_text())
            if atual != bundle[k]:
                print(f"FAIL drift {fn}")
                return 1
        print("PASS gen --check (NO_GO_SCHED16, presenca/latencia "
              "null)")
        return 0
    for k, fn in FILES.items():
        (HERE / fn).write_text(json.dumps(bundle[k], indent=1,
                                          ensure_ascii=False) + "\n")
    print("gerados:", ", ".join(FILES.values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
