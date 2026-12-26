#!/usr/bin/env python3
"""Checker offline w1-73-import: inventario/importacao dos staging 7.3, HW0.

Fail-closed, tipos estritos (0/"false"/1 nao sao False). Valida plano de
importacao contra inventario.json (snapshot com path/bytes/sha256 por
arquivo): totais e estado/contagem por lane presos ao snapshot, sem lane
ausente/duplicada/desconhecida, sem colisao de destino no inventario.
Nunca autoriza importar/push/merge/flash/reboot/UFS: teto e pedir revisao.
NAO-FLASHABLE. Uso: check_import.py <plano.json>
(exit 0 so no teto offline; 1 bloqueado; 2 leitura)
"""
import json
import sys
from pathlib import Path

INV = json.loads((Path(__file__).parent / "inventario.json").read_text())
CONHECIDAS = {l["id"]: l for l in INV["lanes"]}
PROIBIDOS = {"push", "merge", "flash", "reboot", "UFS", "delete-branch",
             "force-push", "importar-sem-revisao"}
FLAGS = ("flashable", "executar", "authorizes", "push_autorizado",
         "merge_autorizado", "importar_agora_autorizado",
         "flash_reboot_ufs_autorizado")
CHAVES = {"lane", "kernel", *FLAGS, "acoes_agora", "proibidos",
          "total_lanes", "total_arquivos", "lanes"}
CHAVES_LANE = {"id", "estado", "arquivos", "metodo_offline", "gate",
               "evidencia", "acoes_permitidas"}
TOKENS_EXECUCAO = ("git push", "git merge", "fastboot", "dd if=",
                   "rm -rf", "--force", "gh pr merge")


def _texto(v):
    return isinstance(v, str) and bool(v.strip())


def _integridade_inventario(b):
    for f in ("flashable", "executar", "authorizes"):
        if INV.get(f) is not False:
            b.append(f"inventario_{f}_nao_false")
    destinos = [f["path"] for l in INV["lanes"] for f in l["files"]]
    if len(destinos) != INV["total_arquivos"]:
        b.append("inventario_total_diverge_files")
    if len(set(destinos)) != len(destinos):
        b.append("inventario_colisao_destino")
    if INV["colisoes_destino"] != 0:
        b.append("inventario_colisoes_registradas")
    for l in INV["lanes"]:
        if l["arquivos"] != len(l["files"]):
            b.append(f"inventario_contagem_diverge:{l['id']}")
        for f in l["files"]:
            if (f["path"].startswith(("/", "../")) or "/../" in f["path"]
                    or len(f["sha256"]) != 64 or f["bytes"] < 0):
                b.append(f"inventario_file_invalido:{l['id']}:{f['path']}")


def avaliar(p):
    b = []
    _integridade_inventario(b)
    if not isinstance(p, dict):
        return _out(sorted(set(b + ["plano_nao_objeto"])))
    if set(p) != CHAVES:
        b.append(f"chaves_invalidas:extra={sorted(set(p) - CHAVES)}"
                 f":ausentes={sorted(CHAVES - set(p))}")
    if p.get("lane") != "w1-73-import":
        b.append("lane_nao_w1_73_import")
    if p.get("kernel") != "7.3":
        b.append("kernel_nao_73")
    for f in FLAGS:
        if type(p.get(f)) is not bool or p.get(f) is not False:
            b.append(f"{f}_nao_false_estrito")
    acoes = p.get("acoes_agora")
    if not isinstance(acoes, list) or acoes:
        b.append("acoes_agora_nao_vazia_ou_invalida")
    proib = p.get("proibidos")
    if (not isinstance(proib, list)
            or not all(isinstance(x, str) for x in proib)
            or len(proib) != len(set(proib))
            or not PROIBIDOS.issubset(set(proib))):
        b.append("proibidos_incompletos_ou_invalidos")
    # Totais presos ao snapshot: contagem velha (ex. 277 do dispatch) bloqueia.
    if type(p.get("total_arquivos")) is not int \
            or p.get("total_arquivos") != INV["total_arquivos"]:
        b.append(f"total_arquivos_diverge_snapshot:{p.get('total_arquivos')}"
                 f"!={INV['total_arquivos']}")
    if type(p.get("total_lanes")) is not int \
            or p.get("total_lanes") != INV["total_lanes"]:
        b.append("total_lanes_diverge_snapshot")
    bruto = json.dumps(p, ensure_ascii=False).lower()
    for tok in TOKENS_EXECUCAO:
        if tok in bruto:
            b.append(f"token_execucao:{tok}")
    lanes = p.get("lanes")
    if not isinstance(lanes, list) or not lanes:
        b.append("lanes_ausentes")
        lanes = []
    vistos, soma = set(), 0
    for l in lanes:
        if not isinstance(l, dict):
            b.append("lane_nao_objeto")
            continue
        i = l.get("id")
        if set(l) != CHAVES_LANE:
            b.append(f"chaves_lane_invalidas:{i}")
        if i in vistos:
            b.append(f"lane_duplicada:{i}")
        vistos.add(i)
        if i not in CONHECIDAS:
            b.append(f"lane_desconhecida:{i}")
            continue
        ref = CONHECIDAS[i]
        if l.get("estado") != ref["estado"]:
            b.append(f"estado_diverge_snapshot:{i}={l.get('estado')}")
        if type(l.get("arquivos")) is not int \
                or l.get("arquivos") != ref["arquivos"]:
            b.append(f"arquivos_diverge_snapshot:{i}")
        else:
            soma += l["arquivos"]
        for campo in ("metodo_offline", "gate", "evidencia"):
            if not _texto(l.get(campo)):
                b.append(f"sem_{campo}:{i}")
        if l.get("acoes_permitidas") != []:
            b.append(f"acoes_permitidas_nao_vazias:{i}")
    for i in CONHECIDAS:
        if i not in vistos:
            b.append(f"lane_snapshot_ausente:{i}")
    if lanes and soma != INV["total_arquivos"]:
        b.append(f"soma_lanes_diverge_snapshot:{soma}")
    return _out(sorted(set(b)))


def _out(b):
    return {"veredito": ("BLOQUEADO_IMPORT_SEM_REVISAO" if b else
                         "INVENTARIO_OFFLINE_COMPLETO_PEDIR_REVISAO_IMPORT_PROIBIDO"),
            "bloqueadores": b, "flashable": False, "executar": False,
            "authorizes": False, "push_autorizado": False,
            "merge_autorizado": False, "importar_agora_autorizado": False,
            "flash_reboot_ufs_autorizado": False,
            "total_arquivos_snapshot": INV["total_arquivos"],
            "total_lanes_snapshot": INV["total_lanes"]}


if __name__ == "__main__":
    try:
        plano = json.loads(Path(sys.argv[1]).read_text())
    except Exception as e:  # leitura/JSON/arg ausente: fail-closed
        print(json.dumps(_out([f"leitura:{e}"]), ensure_ascii=False))
        sys.exit(2)
    r = avaliar(plano)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    sys.exit(0 if not r["bloqueadores"] else 1)
