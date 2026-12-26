#!/usr/bin/env python3
"""Checker fail-closed w9-73-alsaucm9: UCM verb/use-case, rotas null.

Teto: DESENHO_UCM_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA.
Exit 0 so no teto, 1 bloqueado, 2 erro de leitura. NAO-FLASHABLE,
prova_hw=0, authorizes=false sao invariantes, nao opcoes.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alsaucm9_modelo import (DISPOSITIVOS, LANE_DIR, MODIFICADORES,
                             ROTAS_QUARENTENA, VERBOS,
                             alsaucm9_load_contrato,
                             alsaucm9_rota_em_quarentena, alsaucm9_tokens)

TETO = "DESENHO_UCM_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_ALSAUCM9_SEM_DL0_DL1"

CHAVES_TOPO = {"lane", "kernel", "rotulo", "prova_hw", "flashable",
               "authorizes", "executar", "acoes_agora", "card",
               "proibidos", "verbos", "dispositivos", "modificadores",
               "rotas_quarentena"}
CHAVES_CARD = {"nome_73", "nome_66_snapshot", "status", "conf_dir_ucm",
               "arquivo_conf"}
CHAVES_VERBO = {"id", "estado", "risco", "gate", "dispositivos", "rota",
                "pcm", "enable_sequence", "disable_sequence", "criterio",
                "evidencia", "lacuna"}
CHAVES_DISPOSITIVO = {"id", "estado", "risco", "gate", "rota", "pcm",
                      "controles_mixer", "criterio", "evidencia", "lacuna"}
CHAVES_MODIFICADOR = {"id", "estado", "risco", "gate", "rota",
                      "enable_sequence", "disable_sequence", "criterio",
                      "evidencia", "lacuna"}
CHAVES_QUARENTENA = {"id", "estado", "risco", "gate", "rota", "criterio",
                     "evidencia", "lacuna"}

PROIBIDOS_EXATOS = ["DL0", "DL1", "FS19xx", "playback", "captura",
                    "chamada-voz", "bt-sco", "usb-audio", "hdmi-audio",
                    "gravacao", "mixer-write", "ucm-aplicar",
                    "ucm-enable-sequence", "clock-enable", "firmware-load",
                    "blob-load", "bypass-assinatura", "forjar-evidencia",
                    "dsp-offload", "alsa-open", "hw-params", "trigger",
                    "regulator-enable", "gpio-toggle", "suspend-cycle",
                    "flash", "reboot", "UFS"]

# Estado/risco esperados: plano nao promove quarentena nem rebaixa risco.
ESPERADO = {
    "verbos": {"HiFi": ("desenho", "alto"),
               "VoiceCall": ("quarentena", "critico"),
               "VoiceCallIP": ("quarentena", "alto"),
               "Record": ("desenho", "medio")},
    "dispositivos": {"Speaker": ("quarentena", "critico"),
                     "Earpiece": ("quarentena", "alto"),
                     "Headphones": ("desenho", "alto"),
                     "MainMic": ("desenho", "medio"),
                     "HeadsetMic": ("desenho", "medio"),
                     "Bluetooth": ("quarentena", "alto")},
    "modificadores": {"PlayMusic": ("quarentena", "critico"),
                      "CaptureVoice": ("desenho", "medio")},
    "rotas_quarentena": {"dl0-fs19xx": ("quarentena", "critico"),
                         "dl1": ("quarentena", "critico")},
}
IDS_ESPERADOS = {"verbos": VERBOS, "dispositivos": DISPOSITIVOS,
                 "modificadores": MODIFICADORES,
                 "rotas_quarentena": ROTAS_QUARENTENA}
CHAVES_ITEM = {"verbos": CHAVES_VERBO, "dispositivos": CHAVES_DISPOSITIVO,
               "modificadores": CHAVES_MODIFICADOR,
               "rotas_quarentena": CHAVES_QUARENTENA}

# Tokens de execucao contrabandeados em qualquer string bloqueiam.
TOKENS_EXECUCAO = frozenset({
    "alsaucm", "amixer", "aplay", "arecord", "speaker", "test",
    "cset", "cverb", "cdev", "snd", "open", "hw", "params",
    "dev", "fastboot", "modprobe", "devmem", "i2cset", "gpioset",
    "bluetoothctl", "pactl", "pw", "play", "record",
})


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _texto_ok(valor):
    return isinstance(valor, str) and len(valor.strip()) >= 20


def alsaucm9_check(c):
    """Lista de bloqueadores; [] = teto offline (nunca autoriza executar)."""
    b = []
    if not isinstance(c, dict):
        return ["contrato nao e objeto"]
    if set(c) != CHAVES_TOPO:
        b.append(f"chaves topo divergem: {sorted(set(c) ^ CHAVES_TOPO)}")
    if c.get("lane") != "w9-73-alsaucm9":
        b.append("lane divergente")
    if c.get("kernel") != "7.3":
        b.append("kernel divergente (6.6 nao transfere prova)")
    if c.get("rotulo") != "NAO-FLASHABLE":
        b.append("rotulo divergente de NAO-FLASHABLE")
    if c.get("prova_hw") != 0 or isinstance(c.get("prova_hw"), bool):
        b.append("prova_hw divergente de 0")
    for flag in ("flashable", "authorizes", "executar"):
        if c.get(flag) is not False:
            b.append(f"{flag} nao e False estrito")
    if c.get("acoes_agora") != []:
        b.append("acoes_agora nao vazia")
    if c.get("proibidos") != PROIBIDOS_EXATOS:
        b.append("proibidos divergem do conjunto exato (DL0/DL1/FS19xx...)")

    card = c.get("card")
    if not isinstance(card, dict) or set(card) != CHAVES_CARD:
        b.append("card com chaves divergentes")
    else:
        for k in ("nome_73", "conf_dir_ucm", "arquivo_conf"):
            if card.get(k) is not None:
                b.append(f"card.{k} nao e null honesto")
        if card.get("status") != "desconhecido_null_honesto":
            b.append("card.status divergente")

    for secao, ids in IDS_ESPERADOS.items():
        itens = c.get(secao)
        if not isinstance(itens, list):
            b.append(f"{secao} nao e lista")
            continue
        vistos = [i.get("id") if isinstance(i, dict) else None
                  for i in itens]
        if sorted(map(str, vistos)) != sorted(ids) or len(vistos) != len(ids):
            b.append(f"{secao}: ids ausentes/duplicados/desconhecidos {vistos}")
        for item in itens:
            if not isinstance(item, dict):
                b.append(f"{secao}: item nao-objeto")
                continue
            rotulo = f"{secao}.{item.get('id')}"
            if set(item) != CHAVES_ITEM[secao]:
                b.append(f"{rotulo}: chaves divergentes "
                         f"{sorted(set(item) ^ CHAVES_ITEM[secao])}")
            esperado = ESPERADO[secao].get(item.get("id"))
            if esperado and (item.get("estado"), item.get("risco")) != esperado:
                b.append(f"{rotulo}: estado/risco promovidos ou rebaixados")
            if not _texto_ok(item.get("gate")):
                b.append(f"{rotulo}: gate vazio/curto")
            textos = [item.get(k) for k in ("criterio", "evidencia", "lacuna")]
            if not all(_texto_ok(t) for t in textos):
                b.append(f"{rotulo}: criterio/evidencia/lacuna vazio/curto")
            elif len(set(textos)) != 3:
                b.append(f"{rotulo}: criterio/evidencia/lacuna nao distintos")
            # Rota null honesta em tudo: nada resolve para DL0/DL1 nem p/ fora.
            if "rota" in item and item["rota"] is not None:
                b.append(f"{rotulo}: rota nao-null {item['rota']!r}")
            if "pcm" in item and item["pcm"] is not None:
                b.append(f"{rotulo}: pcm nao-null {item['pcm']!r}")
            for seq in ("enable_sequence", "disable_sequence",
                        "controles_mixer"):
                if seq in item and item[seq] != []:
                    b.append(f"{rotulo}: {seq} nao vazia")
            if secao == "verbos":
                disp = item.get("dispositivos")
                if (not isinstance(disp, list) or not disp
                        or len(set(disp)) != len(disp)
                        or not set(disp) <= set(DISPOSITIVOS)):
                    b.append(f"{rotulo}: dispositivos invalidos {disp!r}")

    # Varredura de contrabando: token de execucao ou rota quarentenada
    # citada como destino em qualquer string (exceto proibidos/ids/gates
    # que nomeiam a proibicao sem virar destino).
    for s in _strings({k: v for k, v in c.items()
                       if k not in ("proibidos",)}):
        toks = set(alsaucm9_tokens(s))
        achados = toks & TOKENS_EXECUCAO
        # 'speaker'/'record' sao ids legitimos de dispositivo/verbo.
        achados -= {"speaker", "record"}
        if achados:
            b.append(f"token de execucao contrabandeado: {sorted(achados)} "
                     f"em {s[:60]!r}")
    return b


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fixture", help="JSON alternativo (relativo a lane)")
    args = ap.parse_args(argv)
    try:
        if args.fixture:
            c = alsaucm9_load_contrato(LANE_DIR / args.fixture)
        else:
            c = alsaucm9_load_contrato()
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERRO_LEITURA {e}")
        return 2
    bloqueadores = alsaucm9_check(c)
    if bloqueadores:
        print(f"FAIL {BLOQUEADO} NAO-FLASHABLE prova_hw=0 authorizes=false")
        for x in bloqueadores:
            print(f"  bloqueador: {x}")
        return 1
    print(f"PASS {TETO} NAO-FLASHABLE prova_hw=0 authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
