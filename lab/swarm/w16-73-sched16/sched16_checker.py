#!/usr/bin/env python3
"""Checker fail-closed w16-73-sched16 (offline, stdlib, multi-doc).

Scheduler core desenho: presenca no rodin e null (nem presente nem
ausente) e nenhuma latencia e alegada (metricas sempre null).
PASS = docs coerentes e ainda NO_GO_SCHED16/NAO-FLASHABLE,
prova_hw=0, authorizes*=false, placar 54/190 delta 0. Vazio,
"false" (string), bool-como-int, negativo, presenca afirmada,
latencia numerica, contrabando em notas e proibicao removida
reprovam. Uso: sched16_checker.py [--fixture fixtures/x.json]
(0 PASS, 1 FAIL, 2 erro de uso via excecao).
"""
import copy, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sched16_gen import FILES, build_bundle
from sched16_modelo import (ACOES_PROIBIDAS, ALVOS, CAMPOS_NULL,
                            EIXOS, KERNEL, LANE, MATRIZ, PLACAR,
                            PROIBIDAS, PROIBIDO_NOTAS, REGRAS,
                            ROTULO, SOC, VEREDITO,
                            alegacao_permitida, metrica_valida,
                            presenca_valida)

BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "placar", "placar_delta", "flashable", "authorizes",
        "authorizes_flash", "authorizes_probe", "authorizes_write",
        "presenca_alegada", "latencia_alegada", "notas"}
EXTRA = {"matriz": {"eixos", "matriz"},
         "desenho": set(CAMPOS_NULL) | {"latencia_executada_hw",
                                        "regras"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
# Numero colado em nota (latencia/contador disfarcado) reprova.
NUMERO_NOTA = re.compile(
    r"\d+\s*(%|us\b|µs\b|ms\b|ns\b|tarefas\b|migracoes\b|"
    r"trocas\b|hz\b)", re.I)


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


def _lista(doc, chave):
    v = doc.get(chave) if isinstance(doc, dict) else None
    return v if isinstance(v, list) else []


def check(bundle):
    erros = []
    if not isinstance(bundle, dict) or not bundle:
        return ["BUNDLE_VAZIO"]
    if set(bundle) != set(FILES):
        erros.append("DOCS_DIVERGEM")
    for nome in FILES:
        doc = bundle.get(nome)
        if not isinstance(doc, dict) or not doc:
            erros.append(f"DOC_VAZIO:{nome}")
            continue
        if set(doc) != BASE | EXTRA[nome]:
            erros.append(f"CAMPOS_DIVERGEM:{nome}")
        if doc.get("lane") != LANE or doc.get("kernel") != KERNEL \
                or doc.get("soc") != SOC:
            erros.append(f"IDENTIDADE_DIVERGE:{nome}")
        if doc.get("rotulo") != ROTULO:
            erros.append(f"ROTULO_DIVERGE:{nome}")
        if doc.get("veredito") != VEREDITO:
            erros.append(f"VEREDITO_PROMOVIDO:{nome}")
        if doc.get("placar") != PLACAR:
            erros.append(f"PLACAR_DIVERGE:{nome}")
        pd = doc.get("placar_delta")
        if type(pd) is not int or isinstance(pd, bool) or pd != 0:
            erros.append(f"PLACAR_DELTA_DIVERGE:{nome}")
        ph = doc.get("prova_hw")
        if type(ph) is not int or isinstance(ph, bool):
            erros.append(f"PROVA_HW_TIPO:{nome}")
        elif ph != 0:
            erros.append(f"PROVA_HW_NAO_ZERO:{nome}")
        for campo in ("flashable", "authorizes", "authorizes_flash",
                      "authorizes_probe", "authorizes_write"):
            if doc.get(campo) is not False:
                erros.append(f"AUTORIZACAO_NAO_FALSA:{nome}.{campo}")
        if not alegacao_permitida(doc.get("presenca_alegada")):
            erros.append(f"PRESENCA_ALEGADA:{nome}")
        if not alegacao_permitida(doc.get("latencia_alegada")):
            erros.append(f"LATENCIA_ALEGADA:{nome}")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip():
            erros.append(f"NOTAS_VAZIAS:{nome}")
        else:
            baixo = notas.lower()
            if any(p in baixo for p in PROIBIDO_NOTAS) \
                    or NUMERO_NOTA.search(notas):
                erros.append(f"CONTRABANDO_NOTAS:{nome}")
    d = bundle.get("desenho") or {}
    if isinstance(d, dict):
        for c in CAMPOS_NULL:
            v = d.get(c, "AUSENTE")
            if c == "presente_rodin":
                if not presenca_valida(v):
                    erros.append("PRESENCA_AFIRMADA_SEM_PROVA")
            elif not metrica_valida(v):
                erros.append(f"METRICA_OU_CONFIG_AFIRMADA:{c}")
        if d.get("latencia_executada_hw") is not False:
            erros.append("LATENCIA_HW_ALEGADA")
        if _lista(d, "regras") != REGRAS:
            erros.append("REGRAS_DIVERGEM")
    m = bundle.get("matriz") or {}
    if isinstance(m, dict):
        if _lista(m, "eixos") != EIXOS:
            erros.append("EIXOS_DIVERGEM")
        linhas = _lista(m, "matriz")
        esperado = [(r["eixo"], r["alvo"]) for r in MATRIZ]
        obtido = [(r.get("eixo"), r.get("alvo"))
                  if isinstance(r, dict) else None for r in linhas]
        if obtido != esperado:
            erros.append("MATRIZ_DIVERGE")
        for i, r in enumerate(linhas):
            if not isinstance(r, dict) or set(r) != {
                    "eixo", "alvo", "presente_rodin", "metrica",
                    "resultado_hw", "provado_rodin"}:
                erros.append(f"LINHA_CAMPOS:{i}")
                continue
            if r["eixo"] not in EIXOS or r["alvo"] not in ALVOS:
                erros.append(f"LINHA_FORA_DO_DESENHO:{i}")
            if not presenca_valida(r["presente_rodin"]):
                erros.append(f"PRESENCA_MATRIZ_AFIRMADA:{i}")
            if not metrica_valida(r["metrica"]):
                erros.append(f"METRICA_MATRIZ_AFIRMADA:{i}")
            if r["resultado_hw"] is not None:
                erros.append(f"RESULTADO_HW_INVENTADO:{i}")
            if r["provado_rodin"] is not False:
                erros.append(f"PROVADO_RODIN_ALEGADO:{i}")
    p = bundle.get("proibicoes") or {}
    if isinstance(p, dict):
        if _lista(p, "proibidas") != PROIBIDAS:
            erros.append("PROIBIDAS_DIVERGEM")
        if _lista(p, "acoes_proibidas") != ACOES_PROIBIDAS:
            erros.append("ACOES_PROIBIDAS_DIVERGEM")
    if not erros and bundle != build_bundle():
        erros.append("DRIFT_DO_MODELO")
    return erros


def main(argv):
    if "--fixture" in argv:
        fx = json.loads(
            Path(argv[argv.index("--fixture") + 1]).read_text())
        bundle = apply_mutation(load_bundle(), fx["mutacao"])
        erros = check(bundle)
        esperado = fx.get("codigo_esperado", "")
        ok = bool(erros) and any(e.startswith(esperado)
                                 for e in erros)
        print(("PASS" if ok else "FAIL"), "fixture", fx.get("lane"),
              "erros:", erros)
        return 0 if ok else 1
    erros = check(load_bundle())
    if erros:
        print("FAIL", erros)
        return 1
    print("PASS sched16 desenho coerente NO_GO_SCHED16 "
          "NAO-FLASHABLE prova_hw=0 presenca=null "
          "latencia nao alegada placar 54/190")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
