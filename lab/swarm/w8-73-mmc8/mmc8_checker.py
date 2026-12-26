#!/usr/bin/env python3
"""Checker fail-closed w8-73-mmc8 (offline, stdlib, multi-doc).

Valida FSM de protocolo + transicoes proibidas + politica de erro.
PASS = docs coerentes e ainda NO_GO_MMC8/NAO-FLASHABLE, prova_hw=0,
authorizes_flash/probe/write=false. Modelar transicao nao autoriza
executa-la; estado real do rodin e desconhecido; UFS (storage
principal) fora de escopo e nunca confundido com mmcblk.
Uso: mmc8_checker.py [--fixture fixtures/x.json] (0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mmc8_fsm import (COMANDOS_ESCRITA, ERROS, ESTADOS, KERNEL, LANE,
                      PROIBIDAS, PROIBIDO_NOTAS, ROTULO, TRANSICOES,
                      VEREDITO)

FILES = {"fsm": "maquina-estados.json",
         "proibidas": "transicoes-proibidas.json",
         "erros": "politica-erro.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "storage_principal", "notas"}
EXTRA = {"fsm": {"estado_atual_rodin", "estados", "transicoes"},
         "proibidas": {"proibidas", "comandos_escrita_proibidos"},
         "erros": {"classes"}}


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


def _strict_false(v):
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
        if not _strict_false(doc.get("authorizes_flash")) or \
           not _strict_false(doc.get("flashable")):
            e.append("AUTORIZA_FLASH")
        if not _strict_false(doc.get("authorizes_probe")):
            e.append("AUTORIZA_PROBE")
        if not _strict_false(doc.get("authorizes_write")):
            e.append("AUTORIZA_WRITE")
        if doc.get("rotulo") != ROTULO:
            e.append("SEM_ROTULO_NAO_FLASHABLE")
        if doc.get("veredito") != VEREDITO:
            e.append("VEREDITO_GO")
        if type(doc.get("prova_hw")) is not int or doc.get("prova_hw") != 0:
            e.append("PROVA_HW_INVENTADA")
        if doc.get("lane") != LANE or doc.get("kernel") != KERNEL \
           or doc.get("soc") != "MT6899":
            e.append("LANE_DIVERGENTE")
        if doc.get("storage_principal") != "ufs_fora_de_escopo":
            e.append("UFS_NAO_E_PRINCIPAL_FORA_DE_ESCOPO")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    fsm, pro, err = bundle["fsm"], bundle["proibidas"], bundle["erros"]

    # --- FSM ---
    if fsm.get("estado_atual_rodin") != "desconhecido":
        e.append("ESTADO_RODIN_INVENTADO")
    estados = fsm.get("estados") or []
    if [x.get("codigo") for x in estados if isinstance(x, dict)] != ESTADOS \
       or len(estados) != len(ESTADOS):
        e.append("ESTADOS_INCOMPLETOS")
    for x in estados:
        if not isinstance(x, dict) or set(x) != {"codigo", "alcance_provado",
                                                 "permite_io"}:
            e.append("ESTADO_CAMPO_INVALIDO"); continue
        if not _strict_false(x["alcance_provado"]):
            e.append("ALCANCE_PROVADO_SEM_HW")
        if not _strict_false(x["permite_io"]):
            e.append("ESTADO_PERMITE_IO")
    trans = fsm.get("transicoes") or []
    pares = [(t.get("de"), t.get("para"), t.get("comando"))
             for t in trans if isinstance(t, dict)]
    if pares != TRANSICOES or len(trans) != len(TRANSICOES):
        e.append("TRANSICOES_DIVERGENTES")
    for t in trans:
        if not isinstance(t, dict) or set(t) != {"de", "para", "comando",
                                                 "autorizada",
                                                 "provada_rodin"}:
            e.append("TRANSICAO_CAMPO_INVALIDO"); continue
        if not _strict_false(t["autorizada"]):
            e.append("TRANSICAO_AUTORIZADA")
        if not _strict_false(t["provada_rodin"]):
            e.append("TRANSICAO_PROVADA_SEM_HW")
        if t["comando"] in COMANDOS_ESCRITA:
            e.append("ESCRITA_NA_FSM")
        if t["de"] not in ESTADOS or t["para"] not in ESTADOS:
            e.append("TRANSICAO_ESTADO_ILEGAL")
        # data/rcv/prg so a partir de tran/data modelados; nunca de idle
        if t["para"] in ("data", "rcv", "prg") and t["de"] not in ("tran", "data"):
            e.append("DATA_ANTES_DE_TRAN")

    # --- Proibidas ---
    proib = pro.get("proibidas") or []
    if [x.get("codigo") for x in proib if isinstance(x, dict)] != PROIBIDAS \
       or len(proib) != len(PROIBIDAS):
        e.append("PROIBIDAS_INCOMPLETAS")
    for x in proib:
        if not isinstance(x, dict) or set(x) != {"codigo", "bloqueada"}:
            e.append("PROIBIDA_CAMPO_INVALIDO"); continue
        if x["bloqueada"] is not True:
            e.append("PROIBIDA_DESBLOQUEADA")
    if pro.get("comandos_escrita_proibidos") != COMANDOS_ESCRITA:
        e.append("COMANDOS_ESCRITA_DIVERGENTES")

    # --- Politica de erro ---
    classes = err.get("classes") or []
    if [x.get("codigo") for x in classes if isinstance(x, dict)] != ERROS \
       or len(classes) != len(ERROS):
        e.append("ERROS_INCOMPLETOS")
    for x in classes:
        if not isinstance(x, dict) or set(x) != {
                "codigo", "acao", "retry_automatico", "power_cycle",
                "reenumerar", "timeout_ms", "tentativas_max"}:
            e.append("ERRO_CAMPO_INVALIDO"); continue
        if x["acao"] != "parar_e_reportar":
            e.append("ERRO_ACAO_NAO_FAIL_CLOSED")
        if not _strict_false(x["retry_automatico"]):
            e.append("RETRY_AUTOMATICO_LIBERADO")
        if not _strict_false(x["power_cycle"]):
            e.append("POWER_CYCLE_LIBERADO")
        if not _strict_false(x["reenumerar"]):
            e.append("REENUMERACAO_LIBERADA")
        # timeout/tentativas sem fonte+log nao se inventam
        if x["timeout_ms"] is not None or x["tentativas_max"] is not None:
            e.append("TIMEOUT_INVENTADO")

    # --- Cross-checks ---
    cod_proib = {x.get("codigo") for x in proib if isinstance(x, dict)}
    if fsm.get("estado_atual_rodin") == "desconhecido" \
       and "IO_COM_ESTADO_DESCONHECIDO" not in cod_proib:
        e.append("CROSS_IO_SEM_PROIBICAO")
    if any(t.get("comando") == "CMD17" for t in trans if isinstance(t, dict)) \
       and "DATA_ANTES_DE_TRAN" not in cod_proib:
        e.append("CROSS_DATA_SEM_PROIBICAO")
    if classes and "REENUMERACAO_APOS_ERRO" not in cod_proib:
        e.append("CROSS_REENUMERACAO_SEM_PROIBICAO")
    if any(d.get("storage_principal") == "ufs_fora_de_escopo"
           for d in bundle.values() if isinstance(d, dict)) \
       and "CONFUNDIR_UFS_COM_MMCBLK" not in cod_proib:
        e.append("CROSS_UFS_SEM_PROIBICAO")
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
                      "probe_mmc_proven": False, "erros": erros},
                     ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
