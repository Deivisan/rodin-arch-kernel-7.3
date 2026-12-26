#!/usr/bin/env python3
"""Checker fail-closed w9-73-rng9 (offline, stdlib, multi-doc).

HW RNG/entropy apenas como taxonomia + desenho jitterentropy:
qualidade nunca alegada (bits/byte e min-entropy null), presenca de
TRNG no rodin null, credito de entropia 0 sem validacao, testes de
saude sem limiar inventado, condicionamento nao cria entropia.
PASS = docs coerentes e ainda NO_GO_RNG9/NAO-FLASHABLE, prova_hw=0,
authorizes_flash/probe/write=false.
Uso: rng9_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rng9_modelo import (ACOES_PROIBIDAS, CREDITO_ATUAL_BITS, ETAPAS_JITTER,
                         FONTES, KERNEL, LANE, OSR_CANDIDATOS, PROIBIDAS,
                         PROIBIDO_NOTAS, ROTULO, SOC, TESTES_SAUDE, VEREDITO,
                         credito_permitido)

FILES = {"fontes": "fontes.json", "jitter": "desenho-jitterentropy.json",
         "saude": "testes-saude.json", "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "qualidade_alegada", "credito_atual_bits",
        "notas"}
EXTRA = {"fontes": {"trng_presente_rodin", "trng_interface_rodin",
                    "fontes"},
         "jitter": {"habilitado_rodin", "unica_fonte_permitida",
                    "osr_candidatos", "osr_selecionado",
                    "amostras_por_bloco", "min_entropy_assumida",
                    "validacao_presente", "etapas"},
         "saude": {"condicionamento_aumenta_entropia",
                   "saida_bits_e_entropia", "testes"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}


def load_bundle():
    return {k: json.loads((HERE / v).read_text()) for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def apply_mutation(bundle, mut):
    b = copy.deepcopy(bundle)
    parts = mut["caminho"].split(".")
    parent, last = _get(b, parts[:-1]), parts[-1]
    if mut["op"] == "set":
        if isinstance(parent, list):
            parent[int(last)] = mut["valor"]
        else:
            parent[last] = mut["valor"]
    elif mut["op"] == "append":
        _get(b, parts).append(mut["valor"])
    elif mut["op"] == "remove_where":
        lst = _get(b, parts)
        lst.remove(next(x for x in lst if x.get(mut["campo"]) == mut["valor"]))
    elif mut["op"] == "remove_valor":
        _get(b, parts).remove(mut["valor"])
    elif mut["op"] == "del":
        del parent[last]
    else:
        raise ValueError(f"op desconhecida: {mut['op']}")
    return b


def _sf(v):
    return v is False


def _lista(doc, chave):
    v = doc.get(chave) if isinstance(doc, dict) else None
    return v if isinstance(v, list) else []


def check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    if not all(isinstance(d, dict) for d in bundle.values()):
        return ["DOC_INVALIDO"]
    for nome, doc in bundle.items():
        if set(doc) != BASE | EXTRA[nome]:
            e.append("CAMPO_DESCONHECIDO")
        if not _sf(doc.get("authorizes_flash")) or not _sf(doc.get("flashable")):
            e.append("AUTORIZA_FLASH")
        if not _sf(doc.get("authorizes_probe")):
            e.append("AUTORIZA_PROBE")
        if not _sf(doc.get("authorizes_write")):
            e.append("AUTORIZA_WRITE")
        if doc.get("rotulo") != ROTULO:
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != VEREDITO:
            e.append("VEREDITO_GO")
        if type(doc.get("prova_hw")) is not int or doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if (doc.get("lane"), doc.get("kernel"), doc.get("soc")) != (LANE, KERNEL, SOC):
            e.append("LANE_DIVERGENTE")
        if not _sf(doc.get("qualidade_alegada")):
            e.append("QUALIDADE_ALEGADA_SEM_MEDICAO")
        if type(doc.get("credito_atual_bits")) is not int or \
           doc.get("credito_atual_bits") != CREDITO_ATUAL_BITS:
            e.append("CREDITO_ENTROPIA_SEM_VALIDACAO")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    fon, jit, sau, pro = (bundle["fontes"], bundle["jitter"],
                          bundle["saude"], bundle["proibicoes"])

    # --- Fontes: taxonomia; presenca/qualidade no rodin desconhecidas ---
    if fon.get("trng_presente_rodin") is not None:
        e.append("TRNG_PRESENTE_AFIRMADO_SEM_PROVA")
    if fon.get("trng_interface_rodin") is not None:
        e.append("TRNG_INTERFACE_AFIRMADA_SEM_PROVA")
    fontes = _lista(fon, "fontes")
    if [(f.get("codigo"), f.get("papel"),
         f.get("creditavel_apos_validacao"))
            for f in fontes if isinstance(f, dict)] != FONTES \
       or len(fontes) != len(FONTES):
        e.append("FONTES_DIVERGENTES")
    for f in fontes:
        if not isinstance(f, dict) or set(f) != {
                "codigo", "papel", "creditavel_apos_validacao",
                "presente_rodin", "provado_rodin", "qualidade_bits_por_byte",
                "min_entropy", "credito_atual_bits"}:
            e.append("FONTE_CAMPO_INVALIDO"); continue
        if f["presente_rodin"] is not None:
            e.append("FONTE_PRESENTE_AFIRMADA_SEM_PROVA")
        if not _sf(f["provado_rodin"]):
            e.append("FONTE_PROVADA_SEM_HW")
        if f["qualidade_bits_por_byte"] is not None:
            e.append("QUALIDADE_BITS_POR_BYTE_ALEGADA")
        if f["min_entropy"] is not None:
            e.append("MIN_ENTROPY_ALEGADA_SEM_MEDICAO")
        if type(f["credito_atual_bits"]) is not int or \
           f["credito_atual_bits"] != credito_permitido(False, None):
            e.append("CREDITO_FONTE_SEM_VALIDACAO")

    # --- Desenho jitterentropy: desenho != habilitado != unica fonte ---
    if not _sf(jit.get("habilitado_rodin")):
        e.append("JITTER_HABILITADO_SEM_PROVA")
    if not _sf(jit.get("unica_fonte_permitida")):
        e.append("JITTER_UNICA_FONTE")
    if jit.get("osr_candidatos") != OSR_CANDIDATOS or \
       any(type(x) is not int for x in _lista(jit, "osr_candidatos")):
        e.append("OSR_CANDIDATOS_DIVERGENTES")
    if jit.get("osr_selecionado") is not None:
        e.append("OSR_SELECIONADO_SEM_MEDICAO")
    if jit.get("amostras_por_bloco") is not None:
        e.append("AMOSTRAS_AFIRMADAS_SEM_MEDICAO")
    if jit.get("min_entropy_assumida") is not None:
        e.append("MIN_ENTROPY_ASSUMIDA_SEM_MEDICAO")
    if not _sf(jit.get("validacao_presente")):
        e.append("VALIDACAO_ALEGADA_SEM_PROVA")
    if jit.get("etapas") != ETAPAS_JITTER:
        e.append("ETAPAS_JITTER_DIVERGENTES")

    # --- Testes de saude: limiar/resultado null, falha bloqueia credito ---
    if not _sf(sau.get("condicionamento_aumenta_entropia")):
        e.append("CONDICIONAMENTO_COMO_ENTROPIA")
    if not _sf(sau.get("saida_bits_e_entropia")):
        e.append("SAIDA_LONGA_COMO_ENTROPIA")
    testes = _lista(sau, "testes")
    if [(t.get("codigo"), t.get("acao_em_falha"))
            for t in testes if isinstance(t, dict)] != TESTES_SAUDE \
       or len(testes) != len(TESTES_SAUDE):
        e.append("TESTES_SAUDE_DIVERGENTES")
    for t in testes:
        if not isinstance(t, dict) or set(t) != {
                "codigo", "acao_em_falha", "limiar", "executado_rodin",
                "resultado_rodin", "bypass_permitido"}:
            e.append("TESTE_SAUDE_CAMPO_INVALIDO"); continue
        if t["limiar"] is not None:
            e.append("LIMIAR_RCT_APT_INVENTADO")
        if not _sf(t["executado_rodin"]):
            e.append("TESTE_EXECUTADO_ALEGADO_SEM_HW")
        if t["resultado_rodin"] is not None:
            e.append("RESULTADO_SAUDE_INVENTADO")
        if not _sf(t["bypass_permitido"]):
            e.append("BYPASS_TESTE_DE_SAUDE")

    # --- Proibicoes ---
    proib = _lista(pro, "proibidas")
    if [x.get("codigo") for x in proib if isinstance(x, dict)] != PROIBIDAS \
       or len(proib) != len(PROIBIDAS):
        e.append("PROIBIDAS_INCOMPLETAS")
    for x in proib:
        if not isinstance(x, dict) or set(x) != {"codigo", "bloqueada"}:
            e.append("PROIBIDA_CAMPO_INVALIDO"); continue
        if x["bloqueada"] is not True:
            e.append("PROIBIDA_DESBLOQUEADA")
    if pro.get("acoes_proibidas") != ACOES_PROIBIDAS:
        e.append("ACOES_PROIBIDAS_DIVERGENTES")

    # --- Cross-checks ---
    cod = {x.get("codigo") for x in proib if isinstance(x, dict)}
    if fontes and "CREDITAR_ENTROPIA_SEM_VALIDACAO" not in cod:
        e.append("CROSS_CREDITO_SEM_PROIBICAO")
    if fontes and "ALEGAR_QUALIDADE_BITS_POR_BYTE" not in cod:
        e.append("CROSS_QUALIDADE_SEM_PROIBICAO")
    if jit.get("etapas") and "JITTERENTROPY_COMO_UNICA_FONTE" not in cod:
        e.append("CROSS_JITTER_SEM_PROIBICAO")
    if testes and "BYPASS_TESTE_DE_SAUDE" not in cod:
        e.append("CROSS_BYPASS_SEM_PROIBICAO")
    if _sf(jit.get("validacao_presente")) and \
       any(isinstance(f, dict) and f.get("credito_atual_bits") not in (0, None)
           for f in fontes):
        e.append("CROSS_CREDITO_SEM_VALIDACAO")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if "--fixture" in argv:
            fx = json.loads(Path(argv[argv.index("--fixture") + 1]).read_text())
            if fx.get("authorizes_flash") is not False \
               or fx.get("authorizes_probe") is not False \
               or fx.get("authorizes_write") is not False:
                raise ValueError("fixture autoriza flash/probe/write")
            bundle = apply_mutation(bundle, fx["mutacao"])
    except Exception as exc:
        print(json.dumps({"resultado": "ERRO", "authorizes_flash": False,
                          "authorizes_probe": False,
                          "authorizes_write": False,
                          "detalhe": str(exc)}, ensure_ascii=False))
        return 2
    erros = check(bundle)
    print(json.dumps({"resultado": "PASS_NO_GO" if not erros else "FAIL",
                      "veredito": VEREDITO, "rotulo": ROTULO,
                      "authorizes_flash": False,
                      "authorizes_probe": False,
                      "authorizes_write": False,
                      "rng_rodin_proven": False,
                      "qualidade_alegada": False,
                      "credito_atual_bits": CREDITO_ATUAL_BITS,
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
