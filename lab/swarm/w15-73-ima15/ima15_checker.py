#!/usr/bin/env python3
"""Checker fail-closed w15-73-ima15 (offline, stdlib, multi-doc).

IMA/EVM apenas como desenho: presenca no rodin e null (nem presente
nem ausente afirmado), medicao/appraisal nunca alegados, hash/
assinatura/PCR/xattr/chave sempre null, nenhuma politica/template/
hash-algo selecionado e nada habilitado. PASS = docs coerentes e
ainda NO_GO_IMA15/NAO-FLASHABLE, prova_hw=0, authorizes*=false.
Vazio, "false" (string), bool-como-int, negativo, authorizes!=false,
prova_hw!=0 e alegacao de medicao reprovam.
Uso: ima15_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ima15_gen import FILES, build_bundle
from ima15_modelo import (ACOES_POLITICA_CANDIDATAS, ACOES_PROIBIDAS,
                          COMPONENTES, ETAPAS_EVM, ETAPAS_IMA,
                          HASH_ALGOS_CANDIDATOS, KERNEL, LANE, MATRIZ,
                          MODOS_APPRAISAL_CANDIDATOS, PROIBIDAS,
                          PROIBIDO_NOTAS, ROTULO, SOC,
                          TEMPLATES_CANDIDATOS, VEREDITO,
                          alegacao_permitida, candidato_valido)

BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes", "authorizes_flash",
        "authorizes_probe", "authorizes_write", "medicao_alegada",
        "appraisal_alegado", "hash_real_presente", "notas"}
EXTRA = {"componentes": {"componentes"},
         "matriz": {"politica_selecionada_rodin",
                    "hash_algo_selecionado_rodin",
                    "template_selecionado_rodin", "matriz"},
         "ima": {"habilitado_rodin", "politica_carregada",
                 "politica_selecionada", "acoes_politica_candidatas",
                 "templates_candidatos", "template_selecionado",
                 "hash_algos_candidatos", "hash_algo_selecionado",
                 "modos_appraisal_candidatos",
                 "modo_appraisal_selecionado", "lista_medicoes",
                 "hash", "assinatura", "valor_pcr",
                 "xattr_security_ima", "bypass_permitido", "etapas"},
         "evm": {"habilitado_rodin", "chave_hmac", "chave_assinatura",
                 "modo_selecionado", "hash_algos_candidatos",
                 "hash_algo_selecionado", "hash", "assinatura",
                 "xattr_security_evm", "bypass_permitido", "etapas"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
HEX_LONGO = re.compile(r"[0-9a-fA-F]{32,}")


def load_bundle():
    return {k: json.loads((HERE / v).read_text())
            for k, v in FILES.items()}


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
        lst.remove(next(x for x in lst
                        if x.get(mut["campo"]) == mut["valor"]))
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
            e.append("CAMPO_DESCONHECIDO_OU_AUSENTE")
        if not _sf(doc.get("authorizes")):
            e.append("AUTORIZA_GENERICO")
        if not _sf(doc.get("authorizes_flash")) or \
           not _sf(doc.get("flashable")):
            e.append("AUTORIZA_FLASH")
        if not _sf(doc.get("authorizes_probe")):
            e.append("AUTORIZA_PROBE")
        if not _sf(doc.get("authorizes_write")):
            e.append("AUTORIZA_WRITE")
        if doc.get("rotulo") != ROTULO:
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != VEREDITO:
            e.append("VEREDITO_GO")
        # bool-como-int, "0", negativo e qualquer !=0 reprovam.
        if type(doc.get("prova_hw")) is not int or \
           doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if (doc.get("lane"), doc.get("kernel"),
                doc.get("soc")) != (LANE, KERNEL, SOC):
            e.append("LANE_DIVERGENTE")
        if not _sf(doc.get("medicao_alegada")):
            e.append("MEDICAO_ALEGADA_SEM_PROVA")
        if not _sf(doc.get("appraisal_alegado")):
            e.append("APPRAISAL_ALEGADO_SEM_PROVA")
        if not _sf(doc.get("hash_real_presente")):
            e.append("HASH_REAL_PRESENTE")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas.lower() for p in PROIBIDO_NOTAS) or \
           HEX_LONGO.search(notas or ""):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    comp, mat, ima, evm, pro = (bundle["componentes"], bundle["matriz"],
                                bundle["ima"], bundle["evm"],
                                bundle["proibicoes"])

    # --- Componentes: presenca null honesto (nem sim, nem nao) ---
    componentes = _lista(comp, "componentes")
    if [(x.get("codigo"), x.get("familia"), x.get("papel"))
            for x in componentes if isinstance(x, dict)] != COMPONENTES \
       or len(componentes) != len(COMPONENTES):
        e.append("COMPONENTES_DIVERGENTES")
    for x in componentes:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "familia", "papel", "presente_rodin",
                "provado_rodin", "medicao_alegada", "hash",
                "assinatura", "valor_pcr"}:
            e.append("COMPONENTE_CAMPO_INVALIDO"); continue
        if x["presente_rodin"] is not None:
            e.append("PRESENCA_IMA_EVM_AFIRMADA_SEM_PROVA")
        if not _sf(x["provado_rodin"]):
            e.append("COMPONENTE_PROVADO_SEM_HW")
        if not _sf(x["medicao_alegada"]):
            e.append("MEDICAO_ALEGADA_SEM_PROVA")
        if x["hash"] is not None:
            e.append("HASH_INVENTADO")
        if x["assinatura"] is not None:
            e.append("ASSINATURA_INVENTADA")
        if x["valor_pcr"] is not None:
            e.append("VALOR_PCR_INVENTADO")

    # --- Matriz: desenho, hash/medicao null, nada selecionado ---
    if mat.get("politica_selecionada_rodin") is not None or \
       mat.get("hash_algo_selecionado_rodin") is not None or \
       mat.get("template_selecionado_rodin") is not None:
        e.append("SELECAO_RODIN_SEM_PROVA")
    linhas = _lista(mat, "matriz")
    if [(x.get("objeto"), x.get("acao_candidata"),
         x.get("template_candidato"))
            for x in linhas if isinstance(x, dict)] != MATRIZ \
       or len(linhas) != len(MATRIZ):
        e.append("MATRIZ_DIVERGENTE")
    for x in linhas:
        if not isinstance(x, dict) or set(x) != {
                "objeto", "acao_candidata", "template_candidato",
                "hash", "medicao", "selecionado_rodin",
                "provado_rodin"}:
            e.append("MATRIZ_CAMPO_INVALIDO"); continue
        if x["hash"] is not None:
            e.append("HASH_INVENTADO")
        if x["medicao"] is not None:
            e.append("MEDICAO_INVENTADA")
        if not _sf(x["selecionado_rodin"]):
            e.append("SELECAO_RODIN_SEM_PROVA")
        if not _sf(x["provado_rodin"]):
            e.append("MATRIZ_PROVADA_SEM_HW")

    # --- IMA: desenho sem politica/lista/hash e sem ativacao ---
    if not _sf(ima.get("habilitado_rodin")):
        e.append("IMA_EVM_HABILITADO_SEM_PROVA")
    if ima.get("politica_carregada") is not None or \
       ima.get("politica_selecionada") is not None or \
       ima.get("template_selecionado") is not None or \
       ima.get("hash_algo_selecionado") is not None or \
       ima.get("modo_appraisal_selecionado") is not None:
        e.append("SELECAO_RODIN_SEM_PROVA")
    for chave, cands in (
            ("acoes_politica_candidatas", ACOES_POLITICA_CANDIDATAS),
            ("templates_candidatos", TEMPLATES_CANDIDATOS),
            ("hash_algos_candidatos", HASH_ALGOS_CANDIDATOS),
            ("modos_appraisal_candidatos", MODOS_APPRAISAL_CANDIDATOS)):
        vals = ima.get(chave)
        if vals != cands or not all(
                candidato_valido(c, cands)
                for c in _lista(ima, chave)):
            e.append("CANDIDATOS_DIVERGENTES")
    if ima.get("lista_medicoes") is not None:
        e.append("MEDICAO_INVENTADA")
    if ima.get("hash") is not None:
        e.append("HASH_INVENTADO")
    if ima.get("assinatura") is not None:
        e.append("ASSINATURA_INVENTADA")
    if ima.get("valor_pcr") is not None:
        e.append("VALOR_PCR_INVENTADO")
    if ima.get("xattr_security_ima") is not None:
        e.append("XATTR_INTEGRIDADE_INVENTADO")
    if not _sf(ima.get("bypass_permitido")):
        e.append("BYPASS_APPRAISAL_PERMITIDO")
    if ima.get("etapas") != ETAPAS_IMA:
        e.append("ETAPAS_DESENHO_DIVERGENTES")

    # --- EVM: desenho sem chave/xattr/hash e sem ativacao ---
    if not _sf(evm.get("habilitado_rodin")):
        e.append("IMA_EVM_HABILITADO_SEM_PROVA")
    if evm.get("modo_selecionado") is not None or \
       evm.get("hash_algo_selecionado") is not None:
        e.append("SELECAO_RODIN_SEM_PROVA")
    vals = evm.get("hash_algos_candidatos")
    if vals != HASH_ALGOS_CANDIDATOS or not all(
            candidato_valido(c, HASH_ALGOS_CANDIDATOS)
            for c in _lista(evm, "hash_algos_candidatos")):
        e.append("CANDIDATOS_DIVERGENTES")
    if evm.get("chave_hmac") is not None or \
       evm.get("chave_assinatura") is not None:
        e.append("CHAVE_REAL_PRESENTE")
    if evm.get("hash") is not None:
        e.append("HASH_INVENTADO")
    if evm.get("assinatura") is not None:
        e.append("ASSINATURA_INVENTADA")
    if evm.get("xattr_security_evm") is not None:
        e.append("XATTR_INTEGRIDADE_INVENTADO")
    if not _sf(evm.get("bypass_permitido")):
        e.append("BYPASS_APPRAISAL_PERMITIDO")
    if evm.get("etapas") != ETAPAS_EVM:
        e.append("ETAPAS_DESENHO_DIVERGENTES")

    # --- Proibicoes ---
    proib = _lista(pro, "proibidas")
    if [x.get("codigo") for x in proib
            if isinstance(x, dict)] != PROIBIDAS \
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
    if componentes and "ALEGAR_IMA_PRESENTE_SEM_PROVA" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    if linhas and "ALEGAR_MEDICAO_SEM_LISTA_E_HASH_HW" not in cod:
        e.append("CROSS_MEDICAO_SEM_PROIBICAO")
    if ima.get("etapas") and \
       "CHAVE_OU_ASSINATURA_REAL_EM_REPO_DOC_OU_FIXTURE" not in cod:
        e.append("CROSS_CHAVE_SEM_PROIBICAO")
    if not alegacao_permitida(0, False) and any(
            isinstance(x, dict) and x.get("presente_rodin") is not None
            for x in componentes):
        e.append("CROSS_PRESENCA_SEM_PROVA_HW")
    # Docs em disco devem ser exatamente os gerados do modelo.
    if bundle != build_bundle():
        if not e:
            e.append("DIVERGE_DO_MODELO")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if "--fixture" in argv:
            fx = json.loads(Path(
                argv[argv.index("--fixture") + 1]).read_text())
            if fx.get("authorizes") is not False or \
               fx.get("authorizes_flash") is not False or \
               fx.get("authorizes_probe") is not False or \
               fx.get("authorizes_write") is not False:
                raise ValueError("fixture autoriza algo")
            bundle = apply_mutation(bundle, fx["mutacao"])
    except Exception as exc:
        print(json.dumps({"resultado": "ERRO", "authorizes": False,
                          "authorizes_flash": False,
                          "authorizes_probe": False,
                          "authorizes_write": False,
                          "detalhe": str(exc)}, ensure_ascii=False))
        return 2
    erros = check(bundle)
    print(json.dumps({"resultado": "PASS_NO_GO" if not erros else "FAIL",
                      "veredito": VEREDITO, "rotulo": ROTULO,
                      "authorizes": False, "authorizes_flash": False,
                      "authorizes_probe": False,
                      "authorizes_write": False, "prova_hw": 0,
                      "ima_evm_rodin_proven": False,
                      "medicao_alegada": False,
                      "appraisal_alegado": False,
                      "hash_real_presente": False,
                      "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
