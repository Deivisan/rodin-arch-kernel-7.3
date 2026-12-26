#!/usr/bin/env python3
"""Gerador deterministico dos docs ima15 a partir do modelo.

Uso: ima15_gen.py [--check]  (sem flag: escreve os JSON ao lado;
--check: 0 se os arquivos em disco == gerados, 1 se divergem).
Offline, stdlib. Nao gera medicao/hash/assinatura: todos null.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ima15_modelo import (ACOES_POLITICA_CANDIDATAS, ACOES_PROIBIDAS,
                          COMPONENTES, ETAPAS_EVM, ETAPAS_IMA,
                          HASH_ALGOS_CANDIDATOS, KERNEL, LANE, MATRIZ,
                          MODOS_APPRAISAL_CANDIDATOS, PROIBIDAS,
                          PROVA_HW, ROTULO, SOC,
                          TEMPLATES_CANDIDATOS, VEREDITO)

FILES = {"componentes": "componentes.json", "matriz": "matriz.json",
         "ima": "desenho-ima.json", "evm": "desenho-evm.json",
         "proibicoes": "proibicoes.json"}


def _base(notas):
    return {"lane": LANE, "kernel": KERNEL, "soc": SOC, "rotulo": ROTULO,
            "veredito": VEREDITO, "prova_hw": PROVA_HW,
            "flashable": False, "authorizes": False,
            "authorizes_flash": False, "authorizes_probe": False,
            "authorizes_write": False, "medicao_alegada": False,
            "appraisal_alegado": False, "hash_real_presente": False,
            "notas": notas}


def build_bundle():
    comp = _base("Taxonomia generica IMA/EVM; presenca no aparelho "
                 "desconhecida (null), sem medicao alegada.")
    comp["componentes"] = [
        {"codigo": c, "familia": f, "papel": p, "presente_rodin": None,
         "provado_rodin": False, "medicao_alegada": False,
         "hash": None, "assinatura": None, "valor_pcr": None}
        for c, f, p in COMPONENTES]
    mat = _base("Matriz objeto x acao apenas como desenho; hash null "
                "e nenhuma acao selecionada.")
    mat["politica_selecionada_rodin"] = None
    mat["hash_algo_selecionado_rodin"] = None
    mat["template_selecionado_rodin"] = None
    mat["matriz"] = [
        {"objeto": o, "acao_candidata": a, "template_candidato": t,
         "hash": None, "medicao": None, "selecionado_rodin": False,
         "provado_rodin": False}
        for o, a, t in MATRIZ]
    ima = _base("Desenho IMA sem politica carregada, sem lista de "
                "medicoes e sem ativacao afirmada no aparelho.")
    ima.update({"habilitado_rodin": False, "politica_carregada": None,
                "politica_selecionada": None,
                "acoes_politica_candidatas":
                    list(ACOES_POLITICA_CANDIDATAS),
                "templates_candidatos": list(TEMPLATES_CANDIDATOS),
                "template_selecionado": None,
                "hash_algos_candidatos": list(HASH_ALGOS_CANDIDATOS),
                "hash_algo_selecionado": None,
                "modos_appraisal_candidatos":
                    list(MODOS_APPRAISAL_CANDIDATOS),
                "modo_appraisal_selecionado": None,
                "lista_medicoes": None, "hash": None,
                "assinatura": None, "valor_pcr": None,
                "xattr_security_ima": None,
                "bypass_permitido": False,
                "etapas": list(ETAPAS_IMA)})
    evm = _base("Desenho EVM sem chave, sem xattr gravado e sem "
                "ativacao afirmada no aparelho.")
    evm.update({"habilitado_rodin": False, "chave_hmac": None,
                "chave_assinatura": None, "modo_selecionado": None,
                "hash_algos_candidatos": list(HASH_ALGOS_CANDIDATOS),
                "hash_algo_selecionado": None,
                "hash": None, "assinatura": None,
                "xattr_security_evm": None,
                "bypass_permitido": False,
                "etapas": list(ETAPAS_EVM)})
    pro = _base("Proibicoes fail-closed da lane ima15.")
    pro["proibidas"] = [{"codigo": c, "bloqueada": True} for c in PROIBIDAS]
    pro["acoes_proibidas"] = list(ACOES_PROIBIDAS)
    return {"componentes": comp, "matriz": mat, "ima": ima,
            "evm": evm, "proibicoes": pro}


def render(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def main(argv):
    bundle = build_bundle()
    if "--check" in argv:
        divergem = [FILES[k] for k, doc in bundle.items()
                    if not (HERE / FILES[k]).exists()
                    or (HERE / FILES[k]).read_text() != render(doc)]
        print(json.dumps({"resultado": "OK" if not divergem else "DIVERGE",
                          "authorizes": False, "divergem": divergem},
                         ensure_ascii=False))
        return 0 if not divergem else 1
    for k, doc in bundle.items():
        (HERE / FILES[k]).write_text(render(doc))
    print(json.dumps({"resultado": "GERADO", "authorizes": False,
                      "arquivos": sorted(FILES.values())},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
