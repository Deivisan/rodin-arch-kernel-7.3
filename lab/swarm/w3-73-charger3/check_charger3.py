#!/usr/bin/env python3
"""Checker offline w3-73-charger3: transicoes de carga 7.3 rodin, HW0.

Terceira dimensao sobre w1-73-charger (gates/estados/limites): as
transicoes entre estados, pre-condicoes, latch de fault e recovery.
Fail-closed, tipos estritos (0/"false"/1 nao sao False). Carga,
pd-request, pps, ilim/ichg-write, jeita-bypass, fault-clear e
offmode proibidos nesta lane. Origem/destino/estado/risco sao da
matriz: plano nao inventa transicao, nao promove quarentena nem
rebaixa risco. Nunca autoriza carga: teto e pedir revisao.
NAO-FLASHABLE.
Uso: check_charger3.py <plano.json> (exit 0 so no teto; 1 bloqueado; 2 leitura)
"""
import json
import sys
import unicodedata
from pathlib import Path

MATRIZ = json.loads((Path(__file__).parent / "matriz.json").read_text())
CONHECIDAS = {d["id"]: d for d in MATRIZ["transicoes"]}
PROIBIDOS = {"carga", "pd-request", "pps", "ilim-write", "ichg-write",
             "jeita-bypass", "fault-clear", "offmode",
             "flash", "reboot", "UFS"}
FLAGS = ("flashable", "executar", "authorizes", "carga_autorizada",
         "pd_request_autorizado", "pps_autorizado",
         "ilim_write_autorizado", "ichg_write_autorizado",
         "jeita_bypass_autorizado", "fault_clear_autorizado",
         "offmode_autorizado", "flash_reboot_ufs_autorizado")
CHAVES = {"lane", "kernel", *FLAGS, "acoes_agora", "proibidos", "transicoes"}
CHAVES_TR = {"id", "de", "para", "estado", "risco", "precondicao",
             "criterio_offline", "gate", "evidencia", "lacuna",
             "acoes_permitidas"}
# Comandos/dispositivos de execucao: nao podem aparecer em criterio nem
# contrabandeados em qualquer campo textual do plano.
TOKENS_EXECUCAO = ("i2cset", "i2cget", "devmem", "modprobe", "insmod",
                   "fastboot", "dd if=", "/sys/class/power_supply",
                   "constant_charge_current", "input_current_limit",
                   "charge_control_limit")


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
    if p.get("lane") != "w3-73-charger3":
        b.append("lane_nao_w3_73_charger3")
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
    trs = p.get("transicoes")
    if not isinstance(trs, list) or not trs:
        b.append("transicoes_ausentes")
        trs = []
    vistos = set()
    for d in trs:
        if not isinstance(d, dict):
            b.append("transicao_nao_objeto")
            continue
        i = d.get("id")
        if set(d) != CHAVES_TR:
            b.append(f"chaves_transicao_invalidas:{i}")
        if i in vistos:
            b.append(f"transicao_duplicada:{i}")
        vistos.add(i)
        if i not in CONHECIDAS:
            b.append(f"transicao_desconhecida:{i}")
            continue
        ref = CONHECIDAS[i]
        # Origem/destino/estado/risco sao da matriz: plano nao inventa
        # atalho (ex.: fault_latch -> cc_cv), nao promove nem rebaixa.
        for campo in ("de", "para", "estado", "risco"):
            if d.get(campo) != ref[campo]:
                b.append(f"{campo}_diverge_matriz:{i}={d.get(campo)}")
        for campo in ("precondicao", "criterio_offline", "gate",
                      "evidencia", "lacuna"):
            if not _texto(d.get(campo)):
                b.append(f"sem_{campo}:{i}")
        if d.get("acoes_permitidas") != []:
            b.append(f"acoes_permitidas_nao_vazias:{i}")
    for i in CONHECIDAS:
        if i not in vistos:
            b.append(f"transicao_matriz_ausente:{i}")
    return _out(sorted(set(b)))


def _out(b):
    return {"veredito": ("BLOQUEADO_CHARGER3_SEM_CARGA" if b else
                         "TRANSICOES_OFFLINE_COMPLETAS_PEDIR_REVISAO_CARGA_PROIBIDA"),
            "bloqueadores": b, "flashable": False, "executar": False,
            "authorizes": False, "carga_autorizada": False,
            "pd_request_autorizado": False, "pps_autorizado": False,
            "ilim_write_autorizado": False, "ichg_write_autorizado": False,
            "jeita_bypass_autorizado": False,
            "fault_clear_autorizado": False, "offmode_autorizado": False,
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
