#!/usr/bin/env python3
"""Gera os JSON w16-73-pagecache16 do modelo (--check confere).

NAO-FLASHABLE/NO_GO_PAGECACHE16, prova_hw=0, authorizes=false.
Presenca null e metricas de hit/writeback null em todos os docs.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pagecache16_modelo import (ACOES_PROIBIDAS, CAMPOS_NULL, EIXOS,
                                KERNEL, LANE, MATRIZ, PROIBIDAS,
                                REGRAS, ROTULO, SOC, VEREDITO)

FILES = {"matriz": "matriz.json", "desenho": "desenho.json",
         "proibicoes": "proibicoes.json"}


def _base(notas):
    return {"lane": LANE, "kernel": KERNEL, "soc": SOC,
            "rotulo": ROTULO, "veredito": VEREDITO, "prova_hw": 0,
            "flashable": False, "authorizes": False,
            "authorizes_flash": False, "authorizes_probe": False,
            "authorizes_write": False, "presenca_alegada": False,
            "hit_alegado": False, "writeback_alegado": False,
            "notas": notas}


def build_bundle():
    matriz = _base("matriz de desenho page cache: presenca null, "
                   "sem hit nem writeback alegados")
    matriz["eixos"] = list(EIXOS)
    matriz["matriz"] = [dict(r, presente_rodin=None, metrica=None,
                             resultado_hw=None, provado_rodin=False)
                        for r in MATRIZ]
    desenho = _base("desenho page cache sem presenca, hit ou "
                    "writeback alegados")
    desenho.update({c: None for c in CAMPOS_NULL})
    desenho["hit_executado_hw"] = False
    desenho["writeback_executado_hw"] = False
    desenho["regras"] = list(REGRAS)
    proib = _base("proibicoes page cache intactas, desenho nao "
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
        print("PASS gen --check (NO_GO_PAGECACHE16, presenca null, "
              "hit/writeback nao alegados)")
        return 0
    for k, fn in FILES.items():
        (HERE / fn).write_text(json.dumps(bundle[k], indent=1,
                                          ensure_ascii=False) + "\n")
    print("gerados:", ", ".join(FILES.values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
