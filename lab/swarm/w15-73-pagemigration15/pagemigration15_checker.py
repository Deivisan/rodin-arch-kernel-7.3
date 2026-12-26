#!/usr/bin/env python3
"""Checker fail-closed w15-73-pagemigration15 (offline, stdlib, multi-doc).

Desenho de presenca do primitivo core de migracao de paginas/folios:
presenca_rodin=null em todos os mecanismos, config_rodin=null,
migracao_alegada=false, nenhuma taxa/latencia. PASS = docs coerentes
e ainda NO_GO_PAGEMIGRATION15/NAO-FLASHABLE, prova_hw=0,
authorizes_flash/probe/write=false. Nao prova presenca nem migracao.
Uso: pagemigration15_checker.py [--fixture fixtures/x.json]
(0 PASS, 1 FAIL, 2 erro)
"""
import copy, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pagemigration15_modelo import (ACOES_PROIBIDAS, CAMADAS, CONFIGS,
                                    KERNEL, LANE, MECANISMOS, PROIBIDAS,
                                    PROIBIDO_NOTAS, ROTULO, SOC, VEREDITO,
                                    resumo_presenca)

FILES = {"matriz": "matriz-presenca.json",
         "configs": "configs.json",
         "proibicoes": "proibicoes.json"}
BASE = {"lane", "kernel", "soc", "rotulo", "veredito", "prova_hw",
        "flashable", "authorizes_flash", "authorizes_probe",
        "authorizes_write", "migracao_alegada", "presenca_afirmada",
        "notas"}
EXTRA = {"matriz": {"mecanismos"},
         "configs": {"configs"},
         "proibicoes": {"proibidas", "acoes_proibidas"}}
MEC_KEYS = {"codigo", "camada", "presenca_rodin", "config_rodin",
            "migrado_rodin", "exercitado", "taxa_sucesso_rodin",
            "latencia_rodin"}
CFG_KEYS = {"codigo", "valor_rodin", "afirmado"}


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


def check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict):
            e.append("DOC_INVALIDO"); continue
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
        if not _sf(doc.get("migracao_alegada")):
            e.append("MIGRACAO_ALEGADA_SEM_PROVA")
        if not _sf(doc.get("presenca_afirmada")):
            e.append("PRESENCA_AFIRMADA_SEM_FONTE")
        notas = doc.get("notas")
        if not isinstance(notas, str) or not notas.strip() or \
           any(p in notas for p in PROIBIDO_NOTAS):
            e.append("CONTRABANDO_TEXTO_LIVRE")

    mat, cfg, pro = bundle["matriz"], bundle["configs"], bundle["proibicoes"]

    # --- Matriz de presenca: tudo null, nada migrado/exercitado ---
    mec = mat.get("mecanismos") or []
    if [(m.get("codigo"), m.get("camada")) for m in mec if isinstance(m, dict)] \
       != MECANISMOS or len(mec) != len(MECANISMOS):
        e.append("MECANISMOS_DIVERGENTES")
    for m in mec:
        if not isinstance(m, dict) or set(m) != MEC_KEYS:
            e.append("MECANISMO_CAMPOS_DIVERGENTES"); continue
        if m.get("camada") not in CAMADAS:
            e.append("CAMADA_DESCONHECIDA")
        if m.get("presenca_rodin") is not None:
            e.append("PRESENCA_RODIN_AFIRMADA")
        if m.get("config_rodin") is not None:
            e.append("CONFIG_RODIN_AFIRMADO")
        if not _sf(m.get("migrado_rodin")) or not _sf(m.get("exercitado")):
            e.append("MIGRACAO_EXERCITADA_ALEGADA")
        if m.get("taxa_sucesso_rodin") is not None or \
           m.get("latencia_rodin") is not None:
            e.append("METRICA_RODIN_INVENTADA")
    resumo = resumo_presenca(mec)
    if resumo is None or resumo["conhecidas"] != 0 or \
       resumo["total"] != len(MECANISMOS):
        e.append("RESUMO_PRESENCA_DIVERGENTE")

    # --- Configs: valor null, nada afirmado ---
    cfgs = cfg.get("configs") or []
    if [c.get("codigo") for c in cfgs if isinstance(c, dict)] != CONFIGS or \
       len(cfgs) != len(CONFIGS):
        e.append("CONFIGS_DIVERGENTES")
    for c in cfgs:
        if not isinstance(c, dict) or set(c) != CFG_KEYS:
            e.append("CONFIG_CAMPOS_DIVERGENTES"); continue
        if c.get("valor_rodin") is not None:
            e.append("VALOR_CONFIG_AFIRMADO")
        if not _sf(c.get("afirmado")):
            e.append("CONFIG_AFIRMADO_SEM_DEFCONFIG")

    # --- Proibicoes ---
    proib = pro.get("proibidas") or []
    if [x.get("codigo") for x in proib if isinstance(x, dict)] != PROIBIDAS or \
       len(proib) != len(PROIBIDAS):
        e.append("PROIBIDAS_INCOMPLETAS")
    for x in proib:
        if not isinstance(x, dict) or set(x) != {"codigo", "bloqueada"} or \
           x.get("bloqueada") is not True:
            e.append("PROIBIDA_NAO_BLOQUEADA")
    if pro.get("acoes_proibidas") != ACOES_PROIBIDAS:
        e.append("ACOES_PROIBIDAS_DIVERGENTES")

    # --- Cross-checks desenho x proibicao ---
    cod = {x.get("codigo") for x in proib if isinstance(x, dict)}
    if mec and "MIGRAR_PAGINA_SEM_PROVA" not in cod:
        e.append("CROSS_MATRIZ_SEM_PROIBICAO_MIGRAR")
    if any(isinstance(m, dict) and m.get("codigo") == "move_pages_syscall"
           for m in mec) and "MOVE_PAGES_SEM_PROVA" not in cod:
        e.append("CROSS_MOVE_PAGES_SEM_PROIBICAO")
    if any(isinstance(m, dict) and m.get("codigo") == "migrate_vma"
           for m in mec) and "MIGRATE_VMA_SEM_PROVA" not in cod:
        e.append("CROSS_MIGRATE_VMA_SEM_PROIBICAO")
    if cfgs and "AFIRMAR_CONFIG_SEM_DEFCONFIG" not in cod:
        e.append("CROSS_CONFIGS_SEM_PROIBICAO")
    if mec and "AFIRMAR_PRESENCA_SEM_FONTE" not in cod:
        e.append("CROSS_PRESENCA_SEM_PROIBICAO")
    return sorted(set(e))


def main(argv):
    try:
        bundle = load_bundle()
        if argv[:1] == ["--fixture"] and len(argv) == 2:
            fx = json.loads(Path(argv[1]).read_text())
            if fx.get("lane") != LANE or fx.get("rotulo") != ROTULO or \
               fx.get("authorizes_flash") is not False or \
               fx.get("authorizes_probe") is not False or \
               fx.get("authorizes_write") is not False:
                print(json.dumps({"resultado": "FAIL",
                                  "erros": ["FIXTURE_CABECALHO_INVALIDO"],
                                  "authorizes_flash": False,
                                  "authorizes_probe": False,
                                  "authorizes_write": False}))
                return 1
            bundle = apply_mutation(bundle, fx["mutacao"])
        elif argv:
            print(json.dumps({"resultado": "ERRO", "erros": ["ARG_INVALIDO"]}))
            return 2
    except Exception as exc:  # fail-closed
        print(json.dumps({"resultado": "ERRO", "erros": [type(exc).__name__],
                          "authorizes_flash": False}))
        return 2
    erros = check(bundle)
    print(json.dumps({
        "resultado": "PASS_NO_GO" if not erros else "FAIL",
        "lane": LANE, "rotulo": ROTULO, "veredito": VEREDITO,
        "prova_hw": 0, "flashable": False,
        "authorizes_flash": False, "authorizes_probe": False,
        "authorizes_write": False,
        "migracao_alegada": False, "presenca_afirmada": False,
        "page_migration_rodin_proven": False,
        "erros": erros}, ensure_ascii=False))
    return 0 if not erros else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
