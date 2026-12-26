#!/usr/bin/env python3
"""Gera os JSON w17-73-lock17 a partir do modelo (--check confere).

NAO-FLASHABLE/NO_GO_LOCK17, prova_hw=0, authorizes=false.
Presenca null e metricas de lock null em todos os docs.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lock17_modelo import (ACOES_PROIBIDAS, CAMPOS_NULL, EIXOS, KERNEL,
                           LANE, MATRIZ, PROIBIDAS, REGRAS, ROTULO, SOC,
                           VEREDITO)

FILES = {"matriz": "matriz.json", "desenho": "desenho.json",
         "proibicoes": "proibicoes.json"}


def _base(notas):
    return {"lane": LANE, "kernel": KERNEL, "soc": SOC, "rotulo": ROTULO,
            "veredito": VEREDITO, "prova_hw": 0, "flashable": False,
            "authorizes": False, "authorizes_flash": False,
            "authorizes_probe": False, "authorizes_write": False,
            "presenca_alegada": False, "lock_alegado": False,
            "notas": notas}


def build_bundle():
    matriz = _base("matriz de desenho file lock: presenca e lock null")
    matriz["eixos"] = list(EIXOS)
    matriz["matriz"] = [dict(r, presente_rodin=None, metrica=None,
                             resultado_hw=None, provado_rodin=False)
                        for r in MATRIZ]
    desenho = _base("desenho file lock sem presenca nem lock alegados")
    desenho.update({c: None for c in CAMPOS_NULL})
    desenho["lock_executado_hw"] = False
    desenho["regras"] = list(REGRAS)
    proib = _base("proibicoes file lock intactas, desenho nao autoriza nada")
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
        print("PASS gen --check (NO_GO_LOCK17, presenca/lock null)")
        return 0
    for k, fn in FILES.items():
        (HERE / fn).write_text(json.dumps(bundle[k], indent=1,
                                          ensure_ascii=False) + "\n")
    print("gerados:", ", ".join(FILES.values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
