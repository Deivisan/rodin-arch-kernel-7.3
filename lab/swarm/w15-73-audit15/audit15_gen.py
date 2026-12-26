#!/usr/bin/env python3
"""Gera os JSON w15-73-audit15 a partir do modelo (--check confere).

NAO-FLASHABLE/NO_GO_AUDIT15, prova_hw=0, authorizes=false.
Presenca null, log null e nao alegado em todos os docs.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit15_modelo import (ACOES_PROIBIDAS, EIXOS, KERNEL, LANE,
                            MATRIZ, PROIBIDAS, REGRAS, ROTULO, SOC,
                            VEREDITO)

FILES = {"matriz": "matriz.json", "desenho": "desenho.json",
         "proibicoes": "proibicoes.json"}


def _base(notas):
    return {"lane": LANE, "kernel": KERNEL, "soc": SOC,
            "rotulo": ROTULO, "veredito": VEREDITO, "prova_hw": 0,
            "flashable": False, "authorizes": False,
            "authorizes_flash": False, "authorizes_probe": False,
            "authorizes_write": False, "presenca_alegada": False,
            "log_alegado": False, "notas": notas}


def build_bundle():
    matriz = _base("Matriz eixo x alvo apenas como desenho de "
                   "auditoria; presenca e log null, nada conferido "
                   "em hardware.")
    matriz["eixos"] = list(EIXOS)
    matriz["matriz"] = [
        {**linha, "presente_rodin": None, "log": None,
         "resultado_hw": None, "provado_rodin": False}
        for linha in MATRIZ]
    desenho = _base("Desenho auditado: presenca null honesto e "
                    "nenhum log alegado, citado ou resumido.")
    desenho.update({
        "presente_rodin": None, "log": None, "fonte_log": None,
        "trecho_log": None, "timestamp_log": None,
        "auditoria_executada_hw": False, "regras": list(REGRAS)})
    proibicoes = _base("Proibicoes intactas: auditoria offline nao "
                       "promove veredito nem autoriza acao alguma.")
    proibicoes.update({"proibidas": list(PROIBIDAS),
                       "acoes_proibidas": list(ACOES_PROIBIDAS)})
    return {"matriz": matriz, "desenho": desenho,
            "proibicoes": proibicoes}


def render(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def main(argv):
    bundle = build_bundle()
    if "--check" in argv:
        bad = [n for k, n in FILES.items()
               if not (HERE / n).exists()
               or (HERE / n).read_text() != render(bundle[k])]
        print("FAIL gen divergente: " + ",".join(bad) if bad
              else "PASS gen == arquivos (NO_GO_AUDIT15)")
        return 1 if bad else 0
    for k, n in FILES.items():
        (HERE / n).write_text(render(bundle[k]))
    print("gerados:", ", ".join(FILES.values()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
