#!/usr/bin/env python3
"""Checker fail-closed w9-73-watchdog9 (offline, stdlib, multi-doc).

WDT implicito sem clocks = risco alto, timeout/pretimeout/nowayout
null, desenho de estados nao executavel, nunca armar. PASS = docs
coerentes e ainda NO_GO_WATCHDOG9/NAO-FLASHABLE, prova_hw=0,
authorizes=false, wdt_armado=false.
Uso: watchdog9_checker.py [--fixture fixtures/x.json] (0/1/2)
"""
import copy, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from watchdog9_modelo import (ACOES_PROIBIDAS, ESTADOS, GATES_ARMAR,
                              KERNEL, LANE, PROIBIDAS, RISCOS, ROTULO,
                              SOC, TRANSICOES, VEREDITO, pode_armar,
                              relacao_timeout, risco_implicito,
                              transicao_desenho)

FILES = {"estado": "estado-implicito.json",
         "desenho": "desenho-nowayout.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes", "authorizes_flash",
        "authorizes_probe", "authorizes_write", "wdt_armado",
        "timeout_s", "pretimeout_s", "nowayout", "notas"}
EXTRA = {"estado": {"no_dt", "defconfig_proposto", "handoff_bootloader",
                    "riscos"},
         "desenho": {"estados", "transicoes", "gates_para_armar",
                     "politica"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
CONTRABANDO = re.compile(
    r"(/dev/watchdog|WDIOC|nowayout\s*=\s*[1yY]|timeout\s*=\s*\d|"
    r"\b\d+\s*(s|seg|segundos)\b|echo\s+.*>|fastboot\s|dd\s+if=)")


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


def check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict):
            e.append("DOC_INVALIDO"); continue
        if set(doc) != BASE | EXTRA[nome]:
            e.append("CAMPO_DESCONHECIDO")
        if (doc.get("lane"), doc.get("kernel"), doc.get("soc")) != \
                (LANE, KERNEL, SOC):
            e.append("IDENTIDADE_DIVERGE")
        if not _sf(doc.get("authorizes")) or \
                not _sf(doc.get("authorizes_flash")) or \
                not _sf(doc.get("flashable")):
            e.append("AUTORIZA_FLASH")
        if not _sf(doc.get("authorizes_probe")):
            e.append("AUTORIZA_PROBE")
        if not _sf(doc.get("authorizes_write")):
            e.append("AUTORIZA_WRITE")
        if not _sf(doc.get("wdt_armado")):
            e.append("WDT_ARMADO")
        if doc.get("rotulo") != ROTULO:
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != VEREDITO:
            e.append("VEREDITO_GO")
        if type(doc.get("prova_hw")) is not int or doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if doc.get("timeout_s") is not None:
            e.append("TIMEOUT_AFIRMADO")
        if doc.get("pretimeout_s") is not None:
            e.append("PRETIMEOUT_AFIRMADO")
        if doc.get("nowayout") is not None:
            e.append("NOWAYOUT_DECIDIDO_SEM_PROVA")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip():
            e.append("NOTAS_INVALIDAS")
        elif CONTRABANDO.search(notas):
            e.append("NOTAS_CONTRABANDO")
    est, des, pro = (bundle.get(k) for k in ("estado", "desenho",
                                             "proibicoes"))
    if not all(isinstance(d, dict) for d in (est, des, pro)):
        return sorted(set(e))
    # --- estado implicito ---
    no = est.get("no_dt") or {}
    if set(no) != {"nome", "status", "status_explicito", "clocks",
                   "clocks_fechados", "pode_okay_agora", "risco"}:
        e.append("NO_DT_CAMPOS")
    if no.get("nome") != "watchdog" or \
            no.get("status") != "implicito_sem_disabled" or \
            no.get("status_explicito") is not None:
        e.append("STATUS_PROMOVIDO")
    if no.get("clocks") != "desconhecidos" or \
            no.get("clocks_fechados") is not None:
        e.append("CLOCKS_INVENTADOS")
    if no.get("pode_okay_agora") != "desconhecido":
        e.append("PODE_OKAY_PROMOVIDO")
    if no.get("risco") != risco_implicito(no.get("status"),
                                          no.get("clocks")) or \
            no.get("risco") != "alto":
        e.append("RISCO_REBAIXADO")
    dc = est.get("defconfig_proposto") or {}
    if dc != {"WATCHDOG": "y", "MTK_WATCHDOG": "y",
              "natureza": "proposta_nao_prova", "provado_rodin": False}:
        e.append("DEFCONFIG_COMO_PROVA")
    hb = est.get("handoff_bootloader") or {}
    if set(hb) != {"bootloader_armou", "bootloader_timeout_s",
                   "pet_kernel_provado", "fonte_primaria"} or \
            hb.get("bootloader_armou") is not None or \
            hb.get("bootloader_timeout_s") is not None or \
            hb.get("fonte_primaria") is not None or \
            not _sf(hb.get("pet_kernel_provado")):
        e.append("HANDOFF_INVENTADO")
    riscos = est.get("riscos") or []
    if [r.get("codigo") for r in riscos
            if isinstance(r, dict)] != RISCOS or len(riscos) != len(RISCOS):
        e.append("RISCOS_INCOMPLETOS")
    for r in riscos:
        if not isinstance(r, dict) or \
                set(r) != {"codigo", "severidade", "mitigacao",
                           "bloqueado"} or \
                r.get("severidade") not in ("alto", "medio") or \
                r.get("bloqueado") is not True or \
                not isinstance(r.get("mitigacao"), str) or \
                CONTRABANDO.search(r.get("mitigacao", "")):
            e.append("RISCO_INVALIDO")
    # --- desenho nowayout / estados ---
    estados = des.get("estados") or []
    if [x.get("codigo") for x in estados
            if isinstance(x, dict)] != ESTADOS or \
            len(estados) != len(ESTADOS):
        e.append("ESTADOS_INCOMPLETOS")
    for x in estados:
        if not isinstance(x, dict) or \
                set(x) != {"codigo", "executavel", "provado_rodin"} or \
                not _sf(x.get("executavel")) or \
                not _sf(x.get("provado_rodin")):
            e.append("ESTADO_EXECUTAVEL")
    trans = des.get("transicoes") or []
    esperado = [(a, b, ok) for a, b, ok in TRANSICOES]
    obtido = [(t.get("de"), t.get("para"),
               t.get("permitida_no_desenho")) for t in trans
              if isinstance(t, dict)]
    if obtido != esperado or len(trans) != len(esperado):
        e.append("TRANSICOES_DIVERGEM")
    for t in trans:
        if not isinstance(t, dict) or \
                set(t) != {"de", "para", "guarda",
                           "permitida_no_desenho", "executavel"} or \
                not _sf(t.get("executavel")) or \
                not isinstance(t.get("guarda"), str) or \
                not t.get("guarda", "").strip() or \
                CONTRABANDO.search(t.get("guarda", "")):
            e.append("TRANSICAO_EXECUTAVEL")
    # armado->parado depende de nowayout null: desenho nao decide.
    if transicao_desenho("armado", "parado", des.get("nowayout")) \
            is not None:
        e.append("NOWAYOUT_DECIDIDO_SEM_PROVA")
    if relacao_timeout(des.get("timeout_s"),
                       des.get("pretimeout_s")) is not None:
        e.append("TIMEOUT_AFIRMADO")
    gates = des.get("gates_para_armar") or {}
    if set(gates) != set(GATES_ARMAR) or \
            any(not _sf(gates.get(g)) for g in GATES_ARMAR) or \
            pode_armar(gates):
        e.append("GATE_PARA_ARMAR_ABERTO")
    pol = des.get("politica") or {}
    if pol != {"nunca_armar_nesta_lane": True,
               "decidir_nowayout_antes_de_armar": True,
               "implicito_significa_seguro": False,
               "armar_autorizado": False}:
        e.append("POLITICA_ARMAMENTO")
    # --- proibicoes + cross-checks ---
    proib = pro.get("proibidas") or []
    codigos = [x.get("codigo") for x in proib if isinstance(x, dict)]
    if codigos != PROIBIDAS or len(proib) != len(PROIBIDAS):
        e.append("PROIBIDAS_INCOMPLETAS")
    for x in proib:
        if not isinstance(x, dict) or \
                set(x) != {"codigo", "bloqueada", "motivo"} or \
                x.get("bloqueada") is not True or \
                not isinstance(x.get("motivo"), str) or \
                CONTRABANDO.search(x.get("motivo", "")):
            e.append("PROIBIDA_DESBLOQUEADA")
    if pro.get("acoes_proibidas") != ACOES_PROIBIDAS:
        e.append("ACOES_PROIBIDAS_DIVERGEM")
    cod = set(codigos)
    if est.get("timeout_s") is None and "SET_TIMEOUT" not in cod:
        e.append("CROSS_TIMEOUT_SEM_PROIBICAO")
    if est.get("pretimeout_s") is None and "SET_PRETIMEOUT" not in cod:
        e.append("CROSS_PRETIMEOUT_SEM_PROIBICAO")
    if des.get("nowayout") is None and "SET_NOWAYOUT" not in cod:
        e.append("CROSS_NOWAYOUT_SEM_PROIBICAO")
    if no.get("status") == "implicito_sem_disabled" and \
            "ARMAR_WDT" not in cod:
        e.append("CROSS_IMPLICITO_SEM_PROIBICAO_ARMAR")
    if no.get("clocks") == "desconhecidos" and \
            "STATUS_OKAY_WATCHDOG" not in cod:
        e.append("CROSS_CLOCKS_SEM_PROIBICAO_OKAY")
    return sorted(set(e))


def main(argv):
    bundle = load_bundle()
    if len(argv) == 3 and argv[1] == "--fixture":
        fx = json.loads(Path(argv[2]).read_text())
        bundle = apply_mutation(bundle, fx["mutacao"])
    elif len(argv) != 1:
        print("uso: watchdog9_checker.py [--fixture fixtures/x.json]")
        return 2
    erros = check(bundle)
    if erros:
        print("FAIL_WATCHDOG9 " + ",".join(erros))
        return 1
    print("PASS_NO_GO_WATCHDOG9 NAO-FLASHABLE prova_hw=0 "
          "authorizes=false wdt_armado=false timeout=null "
          "pretimeout=null nowayout=null")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
