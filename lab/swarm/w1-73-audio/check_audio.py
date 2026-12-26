#!/usr/bin/env python3
"""Checker offline w1-73-audio: inventario de superficies de audio 7.3 rodin, HW0.

Fail-closed, tipos estritos (0/"false"/1 nao sao False). Audio SEM DL0:
DL0/FS19xx/playback/captura/mixer-write proibidos nesta lane. Nunca
autoriza executar/playback/captura/mixer/flash/reboot/UFS: teto e pedir
revisao. NAO-FLASHABLE.
Uso: check_audio.py <plano.json>  (exit 0 so no teto offline; 1 bloqueado; 2 leitura)
"""
import json
import sys
from pathlib import Path

MATRIZ = json.loads((Path(__file__).parent / "matriz.json").read_text())
CONHECIDAS = {s["id"]: s for s in MATRIZ["superficies"]}
PROIBIDOS = {"DL0", "FS19xx", "playback", "captura", "mixer-write",
             "flash", "reboot", "UFS"}
FLAGS = ("flashable", "executar", "authorizes", "dl0_autorizado",
         "fs19xx_autorizado", "playback_autorizado", "captura_autorizada",
         "mixer_write_autorizado", "flash_reboot_ufs_autorizado")
CHAVES = {"lane", "kernel", *FLAGS, "acoes_agora", "proibidos", "superficies"}
CHAVES_SUP = {"id", "estado", "risco", "metodo_offline", "gate",
              "evidencia", "acoes_permitidas"}
# Comandos/dispositivos de execucao: nao podem aparecer em metodo nem
# contrabandeados em qualquer campo textual do plano.
TOKENS_EXECUCAO = ("aplay", "arecord", "amixer", "alsamixer", "tinymix",
                   "alsactl", "speaker-test", "/dev/snd", "pw-play",
                   "paplay", "fastboot", "dd if=")


def _texto(v):
    return isinstance(v, str) and bool(v.strip())


def avaliar(p):
    b = []
    if not isinstance(p, dict):
        return _out(["plano_nao_objeto"])
    if set(p) != CHAVES:
        b.append(f"chaves_invalidas:extra={sorted(set(p) - CHAVES)}"
                 f":ausentes={sorted(CHAVES - set(p))}")
    if p.get("lane") != "w1-73-audio":
        b.append("lane_nao_w1_73_audio")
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
    # Varredura anti-contrabando em todo o plano serializado.
    bruto = json.dumps(p, ensure_ascii=False).lower()
    for tok in TOKENS_EXECUCAO:
        if tok in bruto:
            b.append(f"token_execucao:{tok}")
    sups = p.get("superficies")
    if not isinstance(sups, list) or not sups:
        b.append("superficies_ausentes")
        sups = []
    vistos = set()
    for s in sups:
        if not isinstance(s, dict):
            b.append("superficie_nao_objeto")
            continue
        i = s.get("id")
        if set(s) != CHAVES_SUP:
            b.append(f"chaves_superficie_invalidas:{i}")
        if i in vistos:
            b.append(f"superficie_duplicada:{i}")
        vistos.add(i)
        if i not in CONHECIDAS:
            b.append(f"superficie_desconhecida:{i}")
            continue
        ref = CONHECIDAS[i]
        # Estado/risco sao da matriz: plano nao promove nem rebaixa sozinho.
        if s.get("estado") != ref["estado"]:
            b.append(f"estado_diverge_matriz:{i}={s.get('estado')}")
        if s.get("risco") != ref["risco"]:
            b.append(f"risco_diverge_matriz:{i}={s.get('risco')}")
        for campo in ("metodo_offline", "gate", "evidencia"):
            if not _texto(s.get(campo)):
                b.append(f"sem_{campo}:{i}")
        if s.get("acoes_permitidas") != []:
            b.append(f"acoes_permitidas_nao_vazias:{i}")
    for i in CONHECIDAS:
        if i not in vistos:
            b.append(f"superficie_matriz_ausente:{i}")
    return _out(sorted(set(b)))


def _out(b):
    return {"veredito": ("BLOQUEADO_AUDIO_SEM_DL0" if b else
                         "AUDITORIA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA"),
            "bloqueadores": b, "flashable": False, "executar": False,
            "authorizes": False, "dl0_autorizado": False,
            "fs19xx_autorizado": False, "playback_autorizado": False,
            "captura_autorizada": False, "mixer_write_autorizado": False,
            "flash_reboot_ufs_autorizado": False}


if __name__ == "__main__":
    try:
        plano = json.loads(Path(sys.argv[1]).read_text())
    except Exception as e:  # leitura/JSON/arg ausente: fail-closed
        print(json.dumps(_out([f"leitura:{e}"]), ensure_ascii=False))
        sys.exit(2)
    r = avaliar(plano)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    sys.exit(0 if not r["bloqueadores"] else 1)
