#!/usr/bin/env python3
"""Checker offline w3-73-audio3: regressao/contencao audio 7.3 rodin, HW0.

Terceira dimensao: w1 superficies, w2 criterios ASoC; aqui concorrencia,
xrun, timestamp, mmap, hotplug, corrida PM, rollback de probe, permissao/
ABI, observabilidade, sequencia de energia, protecao termica, calibracao,
compress, binding DT e Kconfig. Fail-closed, tipos estritos (0/"false"/1
nao sao False). DL0/FS19xx/playback/captura/mixer-write/clock-enable/
firmware-load/dsp-offload/alsa-open/hw-params/trigger/regulator-enable/
gpio-toggle/suspend-cycle proibidos. Nunca autoriza executar: teto e
pedir revisao. NAO-FLASHABLE.
Uso: check_audio3.py <plano.json> (exit 0 so no teto; 1 bloqueado; 2 leitura)
"""
import json
import sys
import unicodedata
from pathlib import Path

MATRIZ = json.loads((Path(__file__).parent / "matriz.json").read_text())
CONHECIDAS = {d["id"]: d for d in MATRIZ["dimensoes"]}
PROIBIDOS = {"DL0", "FS19xx", "playback", "captura", "mixer-write",
             "clock-enable", "firmware-load", "dsp-offload", "alsa-open",
             "hw-params", "trigger", "regulator-enable", "gpio-toggle",
             "suspend-cycle", "flash", "reboot", "UFS"}
FLAGS = ("flashable", "executar", "authorizes", "dl0_autorizado",
         "fs19xx_autorizado", "playback_autorizado", "captura_autorizada",
         "mixer_write_autorizado", "clock_enable_autorizado",
         "firmware_load_autorizado", "dsp_offload_autorizado",
         "alsa_open_autorizado", "hw_params_autorizado",
         "trigger_autorizado", "regulator_enable_autorizado",
         "gpio_toggle_autorizado", "suspend_cycle_autorizado",
         "flash_reboot_ufs_autorizado")
CHAVES = {"lane", "kernel", *FLAGS, "acoes_agora", "proibidos", "dimensoes"}
CHAVES_DIM = {"id", "estado", "risco", "criterio_offline", "gate",
              "evidencia", "lacuna", "acoes_permitidas"}
# Comandos/dispositivos/API de execucao: nao podem aparecer em criterio nem
# contrabandeados em qualquer campo textual do plano.
TOKENS_EXECUCAO = ("aplay", "arecord", "amixer", "alsamixer", "tinymix",
                   "alsactl", "speaker-test", "/dev/snd", "pw-play",
                   "paplay", "pactl", "wpctl", "modprobe", "insmod",
                   "devmem", "i2cset", "fastboot", "dd if=",
                   "snd_pcm_open", "snd_pcm_hw_params", "snd_pcm_prepare",
                   "snd_pcm_start", "rtcwake", "systemctl suspend",
                   "echo mem", "chmod 666", "gpioset")


def _texto(v):
    return isinstance(v, str) and bool(v.strip())


def _normalizar(s):
    # Minusculas sem acento: contrabando com acento/caixa nao escapa.
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))


def avaliar(p):
    b = []
    if not isinstance(p, dict):
        return _out(["plano_nao_objeto"])
    if set(p) != CHAVES:
        b.append(f"chaves_invalidas:extra={sorted(set(p) - CHAVES)}"
                 f":ausentes={sorted(CHAVES - set(p))}")
    if p.get("lane") != "w3-73-audio3":
        b.append("lane_nao_w3_73_audio3")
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
    bruto = _normalizar(json.dumps(p, ensure_ascii=False))
    for tok in TOKENS_EXECUCAO:
        if tok in bruto:
            b.append(f"token_execucao:{tok}")
    dims = p.get("dimensoes")
    if not isinstance(dims, list) or not dims:
        b.append("dimensoes_ausentes")
        dims = []
    vistos = set()
    for d in dims:
        if not isinstance(d, dict):
            b.append("dimensao_nao_objeto")
            continue
        i = d.get("id")
        if set(d) != CHAVES_DIM:
            b.append(f"chaves_dimensao_invalidas:{i}")
        if i in vistos:
            b.append(f"dimensao_duplicada:{i}")
        vistos.add(i)
        if i not in CONHECIDAS:
            b.append(f"dimensao_desconhecida:{i}")
            continue
        ref = CONHECIDAS[i]
        # Estado/risco sao da matriz: plano nao promove nem rebaixa sozinho.
        if d.get("estado") != ref["estado"]:
            b.append(f"estado_diverge_matriz:{i}={d.get('estado')}")
        if d.get("risco") != ref["risco"]:
            b.append(f"risco_diverge_matriz:{i}={d.get('risco')}")
        for campo in ("criterio_offline", "gate", "evidencia", "lacuna"):
            if not _texto(d.get(campo)):
                b.append(f"sem_{campo}:{i}")
        if d.get("acoes_permitidas") != []:
            b.append(f"acoes_permitidas_nao_vazias:{i}")
    for i in CONHECIDAS:
        if i not in vistos:
            b.append(f"dimensao_matriz_ausente:{i}")
    return _out(sorted(set(b)))


def _out(b):
    return {"veredito": ("BLOQUEADO_AUDIO3_SEM_DL0" if b else
                         "REGRESSAO_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA"),
            "bloqueadores": b, "flashable": False, "executar": False,
            "authorizes": False, "dl0_autorizado": False,
            "fs19xx_autorizado": False, "playback_autorizado": False,
            "captura_autorizada": False, "mixer_write_autorizado": False,
            "clock_enable_autorizado": False,
            "firmware_load_autorizado": False,
            "dsp_offload_autorizado": False, "alsa_open_autorizado": False,
            "hw_params_autorizado": False, "trigger_autorizado": False,
            "regulator_enable_autorizado": False,
            "gpio_toggle_autorizado": False,
            "suspend_cycle_autorizado": False,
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
