#!/usr/bin/env python3
"""Gerador deterministico dos docs keyring15 a partir do modelo.

Uso: keyring15_gen.py [--check]  (sem flag: escreve os JSON ao lado;
--check: 0 se os arquivos em disco == gerados, 1 se divergem).
Offline, stdlib. Nao gera chave/cert algum: material e sempre null.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from keyring15_modelo import (ACOES_PROIBIDAS, ETAPAS_CICLO,
                              ETAPAS_CONFIANCA, KERNEL, LANE, MATRIZ,
                              PROIBIDAS, PROVA_HW, QUOTA_CANDIDATOS,
                              ROTULO, SOC, TIPOS, VEREDITO)

FILES = {"tipos": "tipos.json", "matriz": "matriz.json",
         "ciclo": "desenho-ciclo.json",
         "confianca": "desenho-confianca.json",
         "proibicoes": "proibicoes.json"}


def _base(notas):
    return {"lane": LANE, "kernel": KERNEL, "soc": SOC, "rotulo": ROTULO,
            "veredito": VEREDITO, "prova_hw": PROVA_HW,
            "flashable": False, "authorizes": False,
            "authorizes_flash": False, "authorizes_probe": False,
            "authorizes_write": False, "chave_real_presente": False,
            "certificado_presente": False, "notas": notas}


def build_bundle():
    tipos = _base("Taxonomia generica de tipos/keyrings; presenca e "
                  "config no aparelho desconhecidas (null).")
    tipos["tipos"] = [
        {"codigo": c, "familia": f, "papel": p, "config_candidata": cfg,
         "presente_rodin": None, "config_valor_rodin": None,
         "provado_rodin": False, "material": None, "serial_rodin": None}
        for c, f, p, cfg in TIPOS]
    mat = _base("Matriz tipo x keyring apenas como desenho; material "
                "null e nenhum tipo/keyring selecionado.")
    mat["tipo_selecionado_rodin"] = None
    mat["keyring_selecionado_rodin"] = None
    mat["matriz"] = [
        {"tipo": t, "keyring_candidato": k, "uso_candidato": u,
         "material": None, "serial_rodin": None,
         "selecionado_rodin": False, "provado_rodin": False}
        for t, k, u in MATRIZ]
    ciclo = _base("Desenho de ciclo de vida sem chave, sem serial e "
                  "sem ativacao afirmada no aparelho.")
    ciclo.update({"habilitado_rodin": False, "chave": None,
                  "serial_rodin": None,
                  "quota_candidatos": list(QUOTA_CANDIDATOS),
                  "quota_selecionada": None,
                  "expiracao_selecionada": None,
                  "acesso_sem_permissao_permitido": False,
                  "etapas": list(ETAPAS_CICLO)})
    conf = _base("Desenho de confianca sem certificado, sem cadeia e "
                 "sem assinatura afirmada no aparelho.")
    conf.update({"habilitado_rodin": False, "certificado": None,
                 "chave_confiavel": None, "keyring_confianca_rodin": None,
                 "assinatura_modulo_alegada": False,
                 "quota_candidatos": list(QUOTA_CANDIDATOS),
                 "quota_selecionada": None,
                 "acesso_sem_permissao_permitido": False,
                 "etapas": list(ETAPAS_CONFIANCA)})
    pro = _base("Proibicoes fail-closed da lane keyring15.")
    pro["proibidas"] = [{"codigo": c, "bloqueada": True} for c in PROIBIDAS]
    pro["acoes_proibidas"] = list(ACOES_PROIBIDAS)
    return {"tipos": tipos, "matriz": mat, "ciclo": ciclo,
            "confianca": conf, "proibicoes": pro}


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
