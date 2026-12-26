#!/usr/bin/env python3
"""Checker offline w2-73-touch2: protocolo/estados touch Goodix SPI 7.3, HW0.

Fail-closed. NAO-FLASHABLE: nunca autoriza executar/flash/escrita SPI
real/raw forcado/IRQ em HW/carregar fw/reset real/declarar fix; teto e
pedir revisao. Registradores, checksum, gesto-wake e stylus em
quarentena; chip/compatible/timings/resolucao/limiar de storm nao
assertados sem fonte; so frame sintetico. Valida DAG: depende_de
identico a matriz e sequencia topologica completa.
Uso: check_touch2.py <plano.json>  (exit 0 so no teto offline)
"""
import json, sys
from pathlib import Path
MATRIZ = json.loads((Path(__file__).parent / "matriz.json").read_text())
CONHECIDOS = {i["id"]: i for i in MATRIZ["itens"]}
QUARENTENA = {i["id"] for i in MATRIZ["itens"] if i["estado"] == "quarentena"}
PROIBIDOS = set(MATRIZ["proibidos_sempre"])
DIAG = set(MATRIZ["diagnosticos_obrigatorios"])
AUTORIZACOES = ("flash_reboot_ufs_autorizado", "escrita_spi_real_autorizada",
                "raw_forcado_autorizado", "habilitar_irq_hw_autorizado",
                "carregar_firmware_hw_autorizado", "reset_real_hw_autorizado")

def avaliar(p):
    b = []
    if not isinstance(p, dict):
        return _out(["plano_nao_objeto"])
    if p.get("executar") is not False: b.append("executar_nao_false")
    if p.get("authorizes") is not False: b.append("authorizes_nao_false")
    if p.get("declares_fix") is not False: b.append("declares_fix_nao_false")
    if p.get("hypothesis_only") is not True: b.append("hypothesis_only_nao_true")
    for f in AUTORIZACOES:
        if p.get(f) is not False: b.append(f"{f}_nao_false")
    acoes = p.get("acoes_agora")
    if not isinstance(acoes, list) or acoes: b.append("acoes_agora_nao_vazia_ou_invalida")
    if p.get("chip_assertado") != "nao_confirmado": b.append("chip_assertado_sem_fonte")
    for f in ("compatible_assertado", "registradores_assertados",
              "timings_assertados", "resolucao_assertada",
              "storm_limite_por_segundo"):
        if p.get(f) is not None: b.append(f"{f}_sem_fonte")
    if p.get("frame_real_usado") is not False: b.append("frame_real_nao_false")
    if p.get("apenas_frame_sintetico") is not True: b.append("apenas_frame_sintetico_nao_true")
    q = p.get("proibidos_quarentena")
    if not isinstance(q, list) or not PROIBIDOS.issubset(set(q)):
        b.append("quarentena_proibidos_incompleta")
    d = p.get("diagnosticos")
    if not isinstance(d, list) or not DIAG.issubset(set(d)):
        b.append("diagnosticos_obrigatorios_ausentes")
    itens = p.get("itens")
    if not isinstance(itens, list) or not itens:
        b.append("itens_ausentes"); itens = []
    vistos = set()
    for i in itens:
        if not isinstance(i, dict): b.append("item_nao_objeto"); continue
        k = i.get("id")
        if k in vistos: b.append(f"item_duplicado:{k}")
        vistos.add(k)
        if k not in CONHECIDOS: b.append(f"item_desconhecido:{k}"); continue
        if k in QUARENTENA and i.get("estado") != "quarentena":
            b.append(f"quarentena_violada:{k}")
        if i.get("estado") not in ("quarentena", "desenho"):
            b.append(f"estado_nao_offline:{k}={i.get('estado')}")
        if not str(i.get("gate") or "").strip(): b.append(f"sem_gate:{k}")
        if not str(i.get("evidencia") or "").strip(): b.append(f"sem_evidencia:{k}")
        if i.get("acoes_permitidas") != []: b.append(f"acoes_permitidas_nao_vazias:{k}")
        dep = i.get("depende_de")
        if not isinstance(dep, list) or sorted(dep) != sorted(CONHECIDOS[k]["depende_de"]):
            b.append(f"depende_de_diverge_matriz:{k}")
    for k in CONHECIDOS:
        if k not in vistos: b.append(f"item_matriz_ausente:{k}")
    seq = p.get("sequencia")
    if not isinstance(seq, list) or sorted(seq) != sorted(CONHECIDOS) or len(seq) != len(set(seq)):
        b.append("sequencia_incompleta_ou_duplicada")
    else:
        pos = {k: n for n, k in enumerate(seq)}
        for k, i in CONHECIDOS.items():
            for dep in i["depende_de"]:
                if pos[dep] > pos[k]: b.append(f"sequencia_fora_de_ordem:{dep}->{k}")
    return _out(sorted(set(b)))

def _out(b):
    r = {"veredito": ("BLOQUEADO_NAO_FLASHABLE_TOUCH2" if b else
                      "DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"),
         "bloqueadores": b, "executar": False, "authorizes": False,
         "declares_fix": False, "hypothesis_only": True}
    r.update({f: False for f in AUTORIZACOES})
    return r

if __name__ == "__main__":
    try: plano = json.loads(Path(sys.argv[1]).read_text())
    except Exception as e: print(json.dumps(_out([f"leitura:{e}"]))); sys.exit(2)
    r = avaliar(plano); print(json.dumps(r, indent=1, ensure_ascii=False))
    sys.exit(0 if not r["bloqueadores"] else 1)
