#!/usr/bin/env python3
"""Checker fail-closed w15-73-audit15 (offline, stdlib, multi-doc).

Auditoria de desenho: presenca no rodin e null (nem presente nem
ausente afirmado) e nenhum log e alegado/citado/resumido como
evidencia. PASS = docs coerentes e ainda NO_GO_AUDIT15/
NAO-FLASHABLE, prova_hw=0, authorizes*=false. Vazio, "false"
(string), bool-como-int, negativo, presenca afirmada, log alegado,
contrabando em notas e proibicao removida reprovam.
Uso: audit15_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit15_gen import FILES, build_bundle
from audit15_modelo import (ACOES_PROIBIDAS, ALVOS, EIXOS, KERNEL,
                            LANE, MATRIZ, PROIBIDAS, PROIBIDO_NOTAS,
                            REGRAS, ROTULO, SOC, VEREDITO,
                            alegacao_permitida, log_valido,
                            presenca_valida)

BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes", "authorizes_flash",
        "authorizes_probe", "authorizes_write", "presenca_alegada",
        "log_alegado", "notas"}
EXTRA = {"matriz": {"eixos", "matriz"},
         "desenho": {"presente_rodin", "log", "fonte_log",
                     "trecho_log", "timestamp_log",
                     "auditoria_executada_hw", "regras"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
# Timestamp/marcador estilo dmesg colado em texto livre.
MARCADOR_LOG = re.compile(r"\[\s*\d+\.\d{6}\]")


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
        if not alegacao_permitida(doc.get("presenca_alegada")):
            e.append("PRESENCA_ALEGADA_SEM_PROVA")
        if not alegacao_permitida(doc.get("log_alegado")):
            e.append("LOG_ALEGADO_SEM_LOG")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip():
            e.append("NOTAS_VAZIAS")
        else:
            baixo = notas.lower()
            if any(p in baixo for p in PROIBIDO_NOTAS) or \
               MARCADOR_LOG.search(notas):
                e.append("CONTRABANDO_EM_NOTAS")
    # Matriz: eixos exatos, linhas desenhadas exatas, null em tudo.
    mat = bundle["matriz"]
    if mat.get("eixos") != EIXOS:
        e.append("EIXOS_DIVERGENTES")
    linhas = _lista(mat, "matriz")
    esperado = [(m["eixo"], m["alvo"]) for m in MATRIZ]
    obtido = [(l.get("eixo"), l.get("alvo")) if isinstance(l, dict)
              else (None, None) for l in linhas]
    if obtido != esperado:
        e.append("MATRIZ_DIVERGENTE")
    for linha in linhas:
        if not isinstance(linha, dict) or set(linha) != {
                "eixo", "alvo", "presente_rodin", "log",
                "resultado_hw", "provado_rodin"}:
            e.append("LINHA_MATRIZ_INVALIDA")
            continue
        if linha["eixo"] not in EIXOS or linha["alvo"] not in ALVOS:
            e.append("EIXO_OU_ALVO_DESCONHECIDO")
        if not presenca_valida(linha["presente_rodin"]):
            e.append("PRESENCA_AFIRMADA_SEM_PROVA")
        if not log_valido(linha["log"]):
            e.append("LOG_ALEGADO_SEM_LOG")
        if linha["resultado_hw"] is not None or \
           not _sf(linha["provado_rodin"]):
            e.append("RESULTADO_HW_INVENTADO")
    # Desenho: presenca/log/fonte/trecho/timestamp sempre null.
    des = bundle["desenho"]
    if not presenca_valida(des.get("presente_rodin")):
        e.append("PRESENCA_AFIRMADA_SEM_PROVA")
    for campo in ("log", "fonte_log", "trecho_log", "timestamp_log"):
        if not log_valido(des.get(campo)):
            e.append("LOG_ALEGADO_SEM_LOG")
    if not _sf(des.get("auditoria_executada_hw")):
        e.append("AUDITORIA_HW_ALEGADA")
    if des.get("regras") != REGRAS:
        e.append("REGRAS_DIVERGENTES")
    # Proibicoes intactas, sem desbloqueio silencioso.
    pro = bundle["proibicoes"]
    if pro.get("proibidas") != PROIBIDAS or \
       pro.get("acoes_proibidas") != ACOES_PROIBIDAS:
        e.append("PROIBICAO_REMOVIDA_OU_DESBLOQUEADA")
    # Coerencia com o modelo: qualquer desvio nao coberto reprova.
    if not e and bundle != build_bundle():
        e.append("DIVERGE_DO_MODELO")
    return sorted(set(e))


def main(argv):
    if "--fixture" in argv:
        fx = json.loads(Path(argv[argv.index("--fixture") + 1])
                        .read_text())
        erros = check(apply_mutation(build_bundle(), fx["mutacao"]))
        esperado = fx["codigo_esperado"]
        ok = esperado in erros
        print(("PASS fixture reprova com " if ok else
               "FAIL fixture nao reprovou com ") + esperado +
              f" (erros={erros})")
        return 0 if ok else 1
    erros = check(load_bundle())
    print("FAIL " + ",".join(erros) if erros else
          "PASS desenho coerente, presenca null, sem log alegado; "
          "segue NO_GO_AUDIT15/NAO-FLASHABLE prova_hw=0")
    return 1 if erros else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (OSError, ValueError, KeyError, IndexError) as exc:
        print(f"ERRO {exc}")
        raise SystemExit(2)
