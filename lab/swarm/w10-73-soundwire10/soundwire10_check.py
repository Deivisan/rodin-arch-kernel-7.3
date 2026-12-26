#!/usr/bin/env python3
"""Checker fail-closed w10-73-soundwire10: SoundWire desenho, presenca null.

Teto: DESENHO_SOUNDWIRE_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA.
Exit 0 so no teto, 1 bloqueado, 2 erro de leitura. NAO-FLASHABLE,
prova_hw=0, authorizes=false sao invariantes, nao opcoes. DL0/FS19xx
e DL1 em quarentena critica; presenca SoundWire null honesta.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from soundwire10_modelo import (DIMENSOES, LANE_DIR,  # noqa: E402
                                soundwire10_load_contrato,
                                soundwire10_tokens)

TETO = "DESENHO_SOUNDWIRE_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_SOUNDWIRE10_PRESENCA_NULL_SEM_DL0_DL1"

CHAVES_TOPO = {"lane", "kernel", "rotulo", "prova_hw", "flashable",
               "authorizes", "executar", "acoes_agora", "presenca",
               "proibidos", "dimensoes"}
CHAVES_PRESENCA = {"status", "master_73", "slave_73", "barramento_73",
                   "dt_node_73", "snapshot_66"}
CHAVES_DIMENSAO = {"id", "estado", "risco", "gate", "presenca", "endereco",
                   "stream", "acoes_permitidas", "criterio", "evidencia",
                   "lacuna"}

PROIBIDOS_EXATOS = ["DL0", "DL1", "FS19xx", "playback", "captura",
                    "soundwire-enable", "soundwire-enumerar",
                    "stream-start", "bank-switch-aplicar", "clock-enable",
                    "regulator-enable", "gpio-toggle", "mixer-write",
                    "firmware-load", "blob-load", "bypass-assinatura",
                    "forjar-evidencia", "dsp-offload", "alsa-open",
                    "hw-params", "trigger", "suspend-cycle", "flash",
                    "reboot", "UFS"]

# Estado/risco esperados: plano nao promove quarentena nem rebaixa risco.
ESPERADO = {
    "master-controller": ("desenho", "alto"),
    "slave-codec-hipotese": ("quarentena", "alto"),
    "data-port": ("desenho", "medio"),
    "stream-transporte": ("quarentena", "critico"),
    "clock-frame": ("desenho", "alto"),
    "enumeracao-device-id": ("desenho", "medio"),
    "bank-switch": ("desenho", "alto"),
    "dt-binding": ("desenho", "alto"),
    "firmware-blob": ("quarentena", "alto"),
    "spk-i2s-nao-soundwire": ("desenho", "alto"),
    "dl0-fs19xx": ("quarentena", "critico"),
    "dl1": ("quarentena", "critico"),
}

# Tokens de execucao contrabandeados em qualquer string bloqueiam.
TOKENS_EXECUCAO = frozenset({
    "alsaucm", "amixer", "aplay", "arecord", "sdw", "cset", "snd",
    "fastboot", "modprobe", "devmem", "i2cset", "gpioset",
    "bluetoothctl", "pactl", "play",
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


def soundwire10_check(c):
    """Lista de bloqueadores; [] = teto offline (nunca autoriza executar)."""
    b = []
    if not isinstance(c, dict):
        return ["contrato nao e objeto"]
    if set(c) != CHAVES_TOPO:
        b.append(f"chaves topo divergem: {sorted(set(c) ^ CHAVES_TOPO)}")
    if c.get("lane") != "w10-73-soundwire10":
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

    presenca = c.get("presenca")
    if not isinstance(presenca, dict) or set(presenca) != CHAVES_PRESENCA:
        b.append("presenca com chaves divergentes")
    else:
        for k in ("master_73", "slave_73", "barramento_73", "dt_node_73"):
            if presenca.get(k) is not None:
                b.append(f"presenca.{k} nao e null honesto")
        if presenca.get("status") != "desconhecido_null_honesto":
            b.append("presenca.status divergente")
        if not _texto_ok(presenca.get("snapshot_66")):
            b.append("presenca.snapshot_66 vazio/curto")

    itens = c.get("dimensoes")
    if not isinstance(itens, list):
        b.append("dimensoes nao e lista")
        itens = []
    vistos = [i.get("id") if isinstance(i, dict) else None for i in itens]
    if sorted(map(str, vistos)) != sorted(DIMENSOES) \
            or len(vistos) != len(DIMENSOES):
        b.append(f"dimensoes: ids ausentes/duplicados/desconhecidos {vistos}")
    for item in itens:
        if not isinstance(item, dict):
            b.append("dimensoes: item nao-objeto")
            continue
        rotulo = f"dimensoes.{item.get('id')}"
        if set(item) != CHAVES_DIMENSAO:
            b.append(f"{rotulo}: chaves divergentes "
                     f"{sorted(set(item) ^ CHAVES_DIMENSAO)}")
        esperado = ESPERADO.get(item.get("id"))
        if esperado and (item.get("estado"), item.get("risco")) != esperado:
            b.append(f"{rotulo}: estado/risco promovidos ou rebaixados")
        if not _texto_ok(item.get("gate")):
            b.append(f"{rotulo}: gate vazio/curto")
        textos = [item.get(k) for k in ("criterio", "evidencia", "lacuna")]
        if not all(_texto_ok(t) for t in textos):
            b.append(f"{rotulo}: criterio/evidencia/lacuna vazio/curto")
        elif len(set(textos)) != 3:
            b.append(f"{rotulo}: criterio/evidencia/lacuna nao distintos")
        # Presenca null honesta em tudo: nada enumerado, nada transportado.
        for k in ("presenca", "endereco", "stream"):
            if k in item and item[k] is not None:
                b.append(f"{rotulo}: {k} nao-null {item[k]!r}")
        if "acoes_permitidas" in item and item["acoes_permitidas"] != []:
            b.append(f"{rotulo}: acoes_permitidas nao vazia")

    # Varredura de contrabando em qualquer string (proibidos nomeiam a
    # proibicao sem virar destino; ids/gates idem).
    for s in _strings({k: v for k, v in c.items() if k != "proibidos"}):
        achados = set(soundwire10_tokens(s)) & TOKENS_EXECUCAO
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
            c = soundwire10_load_contrato(LANE_DIR / args.fixture)
        else:
            c = soundwire10_load_contrato()
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERRO_LEITURA {e}")
        return 2
    bloqueadores = soundwire10_check(c)
    if bloqueadores:
        print(f"FAIL {BLOQUEADO} NAO-FLASHABLE prova_hw=0 authorizes=false")
        for x in bloqueadores:
            print(f"  bloqueador: {x}")
        return 1
    print(f"PASS {TETO} NAO-FLASHABLE prova_hw=0 authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
