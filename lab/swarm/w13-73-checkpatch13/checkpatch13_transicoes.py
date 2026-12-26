"""Grafo de transicoes do ratchet (desenho, nao vigente). Fail-closed."""
ESTADOS = ["AUSENTE", "COLETANDO", "EM_REVISAO", "VIGENTE",
           "CONGELADA", "REVERTIDA", "INVALIDADA"]
# Unico caminho para VIGENTE: EM_REVISAO com log + revisao independente.
PARA_VIGENTE_DE = "EM_REVISAO"


def validar_transicoes(doc):
    erros = []
    if doc.get("estados") != ESTADOS:
        erros.append("ESTADOS_DIVERGENTES")
    if doc.get("estado_atual") != "AUSENTE":
        erros.append("ESTADO_ATUAL_NAO_AUSENTE")
    if doc.get("alcancados") != ["AUSENTE"]:
        erros.append("ESTADO_ALCANCADO_INVENTADO")
    trans = doc.get("transicoes")
    if not isinstance(trans, list) or not trans:
        return erros + ["TRANSICOES_AUSENTES"]
    vistos = set()
    for t in trans:
        if not isinstance(t, dict):
            erros.append("TRANSICAO_INVALIDA"); continue
        de, para = t.get("de"), t.get("para")
        if de not in ESTADOS or para not in ESTADOS:
            erros.append("ESTADO_DESCONHECIDO"); continue
        if de == para:
            erros.append("AUTO_TRANSICAO")
        if (de, para) in vistos:
            erros.append("TRANSICAO_DUPLICADA")
        vistos.add((de, para))
        if not isinstance(t.get("guarda"), str) or not t["guarda"].strip():
            erros.append("GUARDA_VAZIA")
        if t.get("autoriza_flash") is not False:
            erros.append("TRANSICAO_AUTORIZA")
        if t.get("exige_log") is not True:
            erros.append("TRANSICAO_SEM_LOG")
        if para == "VIGENTE":
            if de != PARA_VIGENTE_DE:
                erros.append("PULO_DE_REVISAO")
            if t.get("exige_revisao_independente") is not True:
                erros.append("VIGENTE_SEM_REVISAO")
        if para in ("CONGELADA", "INVALIDADA") and \
                t.get("exige_revisao_independente") is not True:
            erros.append("SAIDA_VIGENTE_SEM_REVISAO")
    if ("EM_REVISAO", "VIGENTE") not in vistos:
        erros.append("CAMINHO_VIGENTE_AUSENTE")
    if ("AUSENTE", "COLETANDO") not in vistos:
        erros.append("CAMINHO_COLETA_AUSENTE")
    return erros
