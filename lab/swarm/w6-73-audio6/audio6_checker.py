#!/usr/bin/env python3
"""Checker offline w6-73-audio6: modelo formal de audio 7.3, HW0.

Sexta dimensao, eixo novo: w1 superficies, w2 criterios ASoC, w3
regressao/contencao, w4 cenarios/politica de rota, w5 proveniencia/
auditabilidade; aqui verificacao formal em papel -- modelo de estados,
transicoes e invariantes (DL0/FS19xx e DL1 como estados proibidos
absorventes, ciclo de vida de card/stream, invariantes DAPM e de
exclusao FE/BE, alcancabilidade, deadlock/livelock/fairness, composicao,
refinamento 6.6 para 7.3, contraexemplo minimo, nao-determinismo de
ambiente, tempo simbolico, estado de erro fail-closed, abstracao
DSP/firmware, seguranca contra vivacidade). Fail-closed, tipos estritos
(0/"false"/1 nao sao False), chaves exatas, estado/risco/gate presos a
matriz, proibidos exatamente o conjunto canonico, matriz integra
conferida antes do plano. DL0/FS19xx e DL1 em quarentena critica: trocar
DL0 por DL1 nao e saida, nao e transicao de fuga nem teste menor.
Playback/captura/chamada/BT-SCO/USB-audio/HDMI-audio/gravacao, toda
escrita de rota/mixer/clock/firmware/blob/DSP/ALSA/trigger/regulador/
GPIO/suspend, bypass de assinatura, forjar evidencia/contraexemplo,
afrouxar invariante, promover estado proibido e assumir transicao sem
fonte proibidos. Nunca autoriza executar: teto e pedir revisao.
NAO-FLASHABLE.
Uso: audio6_checker.py <plano.json> (exit 0 so no teto; 1 bloqueado;
2 leitura)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

MATRIZ = json.loads((Path(__file__).parent / "matriz.json").read_text())
CONHECIDAS = {d["id"]: d for d in MATRIZ["dimensoes"]}
PROIBIDOS = {"DL0", "DL1", "FS19xx", "playback", "captura", "chamada-voz",
             "bt-sco", "usb-audio", "hdmi-audio", "gravacao",
             "mixer-write", "clock-enable", "firmware-load", "blob-load",
             "bypass-assinatura", "forjar-evidencia",
             "forjar-contraexemplo", "afrouxar-invariante",
             "promover-estado-proibido", "assumir-transicao-sem-fonte",
             "dsp-offload", "alsa-open", "hw-params", "trigger",
             "regulator-enable", "gpio-toggle", "suspend-cycle", "flash",
             "reboot", "UFS"}
FLAGS = ("flashable", "executar", "authorizes", "dl0_autorizado",
         "dl1_autorizado", "fs19xx_autorizado", "playback_autorizado",
         "captura_autorizada", "chamada_voz_autorizada",
         "bt_sco_autorizado", "usb_audio_autorizado",
         "hdmi_audio_autorizado", "gravacao_autorizada",
         "mixer_write_autorizado", "clock_enable_autorizado",
         "firmware_load_autorizado", "blob_load_autorizado",
         "bypass_assinatura_autorizado", "forjar_evidencia_autorizada",
         "forjar_contraexemplo_autorizado",
         "afrouxar_invariante_autorizado",
         "promover_estado_proibido_autorizado",
         "assumir_transicao_sem_fonte_autorizado",
         "dsp_offload_autorizado", "alsa_open_autorizado",
         "hw_params_autorizado", "trigger_autorizado",
         "regulator_enable_autorizado", "gpio_toggle_autorizado",
         "suspend_cycle_autorizado", "flash_reboot_ufs_autorizado")
CHAVES = {"lane", "kernel", *FLAGS, "acoes_agora", "proibidos", "dimensoes"}
CHAVES_DIM = {"id", "estado", "risco", "criterio_offline", "gate",
              "evidencia", "lacuna", "acoes_permitidas"}
# Comandos/dispositivos/API de execucao: nao podem aparecer em criterio
# nem contrabandeados em qualquer campo textual do plano. Modelar uma
# transicao em papel nao e executa-la; nomear o comando ja bloqueia.
TOKENS_EXECUCAO = ("aplay", "arecord", "amixer", "alsamixer", "tinymix",
                   "tinyplay", "tinycap", "alsactl", "speaker-test",
                   "/dev/snd", "pw-play", "pw-cli", "paplay", "pactl",
                   "wpctl", "bluetoothctl", "hciconfig", "mmcli",
                   "modprobe", "insmod", "devmem", "i2cset", "fastboot",
                   "dd if=", "snd_pcm_open", "snd_pcm_hw_params",
                   "snd_pcm_prepare", "snd_pcm_start", "rtcwake",
                   "systemctl suspend", "echo mem", "chmod 666", "gpioset")


def _texto(v):
    return isinstance(v, str) and bool(v.strip())


def _normalizar(s):
    # Minusculas sem acento: contrabando com acento/caixa nao escapa.
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))


def _matriz_integra():
    # A propria matriz e conferida fail-closed: matriz adulterada
    # (promover DL1, afrouxar proibidos, authorizes ligado) bloqueia
    # qualquer plano, mesmo um plano internamente consistente.
    m = MATRIZ
    ids = [d.get("id") for d in m.get("dimensoes", [])]
    return (
        m.get("lane") == "w6-73-audio6" and m.get("kernel") == "7.3"
        and m.get("hw") == 0 and type(m.get("hw")) is int
        and m.get("flashable") is False and m.get("executar") is False
        and m.get("authorizes") is False
        and set(m.get("proibidos_sempre", [])) == PROIBIDOS
        and len(m.get("proibidos_sempre", [])) == len(PROIBIDOS)
        and len(ids) == len(set(ids)) and len(ids) >= 12
        and all(d.get("acoes_permitidas") == []
                and d.get("estado") in ("quarentena", "desenho")
                for d in m["dimensoes"])
        and CONHECIDAS["dl0-fs19xx-estado-proibido-absorvente"]["risco"]
        == "critico"
        and CONHECIDAS["dl1-estado-proibido-absorvente"]["risco"]
        == "critico"
        and CONHECIDAS["dl1-estado-proibido-absorvente"]["estado"]
        == "quarentena")


def avaliar(p):
    b = []
    if not _matriz_integra():
        b.append("matriz_invalida")
    if not isinstance(p, dict):
        return _out(sorted(set(b + ["plano_nao_objeto"])))
    if set(p) != CHAVES:
        b.append(f"chaves_invalidas:extra={sorted(set(p) - CHAVES)}"
                 f":ausentes={sorted(CHAVES - set(p))}")
    if p.get("lane") != "w6-73-audio6":
        b.append("lane_nao_w6_73_audio6")
    if p.get("kernel") != "7.3":
        b.append("kernel_nao_73")
    for f in FLAGS:
        if type(p.get(f)) is not bool or p.get(f) is not False:
            b.append(f"{f}_nao_false_estrito")
    acoes = p.get("acoes_agora")
    if not isinstance(acoes, list) or acoes:
        b.append("acoes_agora_nao_vazia_ou_invalida")
    proib = p.get("proibidos")
    # Conjunto exato: nem faltar proibido (DL1 incluso), nem item extra.
    if (not isinstance(proib, list)
            or not all(isinstance(x, str) for x in proib)
            or len(proib) != len(set(proib))
            or set(proib) != PROIBIDOS):
        b.append("proibidos_nao_exatos_ou_invalidos")
    bruto = _normalizar(json.dumps(p, ensure_ascii=False))
    # Segunda passada por palavra, so alfanumerica: "a-play"/"a.play"
    # nao escapam por separador, sem concatenar palavras vizinhas
    # (senao "a playback" viraria falso positivo).
    palavras = [re.sub(r"[^a-z0-9]", "", w) for w in bruto.split()]
    for tok in TOKENS_EXECUCAO:
        tc = re.sub(r"[^a-z0-9]", "", tok)
        if tok in bruto or any(tc in w for w in palavras):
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
        # Estado/risco/gate sao da matriz: plano nao promove o estado
        # proibido DL1 a desenho, nao rebaixa risco critico e nao
        # afrouxa gate sozinho.
        if d.get("estado") != ref["estado"]:
            b.append(f"estado_diverge_matriz:{i}={d.get('estado')}")
        if d.get("risco") != ref["risco"]:
            b.append(f"risco_diverge_matriz:{i}={d.get('risco')}")
        if d.get("gate") != ref["gate"]:
            b.append(f"gate_diverge_matriz:{i}")
        for campo in ("criterio_offline", "evidencia", "lacuna"):
            if not _texto(d.get(campo)):
                b.append(f"sem_{campo}:{i}")
        # Criterio, evidencia e lacuna sao papeis distintos: copiar um
        # no lugar do outro e forjar a auditoria formal.
        textos = [d.get(c) for c in
                  ("criterio_offline", "evidencia", "lacuna")]
        if all(_texto(t) for t in textos) and len(set(textos)) != 3:
            b.append(f"textos_nao_distintos:{i}")
        if d.get("acoes_permitidas") != []:
            b.append(f"acoes_permitidas_nao_vazias:{i}")
    for i in CONHECIDAS:
        if i not in vistos:
            b.append(f"dimensao_matriz_ausente:{i}")
    return _out(sorted(set(b)))


def _out(b):
    r = {"veredito": ("BLOQUEADO_AUDIO6_SEM_DL0_DL1" if b else
                      "MODELO_FORMAL_OFFLINE_COMPLETO_PEDIR_REVISAO_"
                      "EXECUCAO_PROIBIDA"),
         "bloqueadores": b}
    r.update({f: False for f in FLAGS})
    return r


if __name__ == "__main__":
    try:
        plano = json.loads(Path(sys.argv[1]).read_text())
    except Exception as e:  # leitura/JSON/arg ausente: fail-closed
        print(json.dumps(_out([f"leitura:{e}"]), ensure_ascii=False))
        sys.exit(2)
    r = avaliar(plano)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    sys.exit(0 if not r["bloqueadores"] else 1)
