#!/usr/bin/env python3
"""Gerador deterministico dos docs crypto14 a partir do modelo.

Uso: crypto14_gen.py [--check]  (sem flag: escreve os JSON ao lado;
--check: 0 se os arquivos em disco == gerados, 1 se divergem).
Offline, stdlib. Nao gera chave alguma: chave e sempre null.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from crypto14_modelo import (ACOES_PROIBIDAS, CHAVE_BITS_CANDIDATOS,
                             ETAPAS_DMCRYPT, ETAPAS_FSCRYPT, EXTENSOES,
                             KERNEL, LANE, MATRIZ, PROIBIDAS, PROVA_HW,
                             ROTULO, SOC, VEREDITO)

FILES = {"extensoes": "extensoes.json", "matriz": "matriz.json",
         "dmcrypt": "desenho-dmcrypt.json",
         "fscrypt": "desenho-fscrypt.json",
         "proibicoes": "proibicoes.json"}


def _base(notas):
    return {"lane": LANE, "kernel": KERNEL, "soc": SOC, "rotulo": ROTULO,
            "veredito": VEREDITO, "prova_hw": PROVA_HW,
            "flashable": False, "authorizes": False,
            "authorizes_flash": False, "authorizes_probe": False,
            "authorizes_write": False, "aceleracao_alegada": False,
            "benchmark_alegado": False, "chave_real_presente": False,
            "notas": notas}


def build_bundle():
    ext = _base("Taxonomia generica CE/SVE; presenca no aparelho "
                "desconhecida (null), sem alegacao de desempenho.")
    ext["extensoes"] = [
        {"codigo": c, "familia": f, "papel": p, "presente_rodin": None,
         "provado_rodin": False, "aceleracao_alegada": False,
         "benchmark": None, "throughput": None}
        for c, f, p in EXTENSOES]
    mat = _base("Matriz algoritmo x caminho apenas como desenho; "
                "desempenho null e nenhum caminho selecionado.")
    mat["algoritmo_selecionado_rodin"] = None
    mat["caminho_selecionado_rodin"] = None
    mat["matriz"] = [
        {"algoritmo": a, "caminho": c, "uso_candidato": u,
         "desempenho": None, "selecionado_rodin": False,
         "provado_rodin": False}
        for a, c, u in MATRIZ]
    dm = _base("Desenho dm-crypt sem chave, sem dispositivo e sem "
               "ativacao afirmada no aparelho.")
    dm.update({"habilitado_rodin": False, "chave": None,
               "dispositivo_rodin": None,
               "chave_bits_candidatos": list(CHAVE_BITS_CANDIDATOS),
               "chave_bits_selecionado": None,
               "fallback_plaintext_permitido": False,
               "etapas": list(ETAPAS_DMCRYPT)})
    fs = _base("Desenho fscrypt sem chave mestra, sem diretorio e sem "
               "ativacao afirmada no aparelho.")
    fs.update({"habilitado_rodin": False, "chave_mestra": None,
               "diretorio_rodin": None,
               "chave_bits_candidatos": list(CHAVE_BITS_CANDIDATOS),
               "chave_bits_selecionado": None,
               "fallback_plaintext_permitido": False,
               "etapas": list(ETAPAS_FSCRYPT)})
    pro = _base("Proibicoes fail-closed da lane crypto14.")
    pro["proibidas"] = [{"codigo": c, "bloqueada": True} for c in PROIBIDAS]
    pro["acoes_proibidas"] = list(ACOES_PROIBIDAS)
    return {"extensoes": ext, "matriz": mat, "dmcrypt": dm,
            "fscrypt": fs, "proibicoes": pro}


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
