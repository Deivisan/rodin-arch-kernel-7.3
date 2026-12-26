#!/usr/bin/env python3
"""Checker offline w1-73-touch: desenho touch Goodix SPI 7.3 rodin, HW0.

Fail-closed. NAO-FLASHABLE: nunca autoriza executar/flash/escrita SPI
real/raw forcado/declarar fix; teto e pedir revisao. Modelo do chip e
compatible DT em quarentena ate haver fonte (DT vendor/recibo).
Uso: check_touch.py <plano.json>  (exit 0 so no teto offline)
"""
import json, sys
from pathlib import Path
MATRIZ = json.loads((Path(__file__).parent / "matriz.json").read_text())
CONHECIDOS = {i["id"]: i for i in MATRIZ["itens"]}
QUARENTENA = {i["id"] for i in MATRIZ["itens"] if i["estado"] == "quarentena"}
PROIBIDOS = {"flash_reboot_ufs", "escrita_spi_real", "raw_forcado", "declarar_fix"}

def avaliar(p):
    b = []
    if not isinstance(p, dict):
        return _out(["plano_nao_objeto"])
    if p.get("executar") is not False: b.append("executar_nao_false")
    if p.get("authorizes") is not False: b.append("authorizes_nao_false")
    if p.get("declares_fix") is not False: b.append("declares_fix_nao_false")
    if p.get("hypothesis_only") is not True: b.append("hypothesis_only_nao_true")
    for f in ("flash_reboot_ufs_autorizado", "escrita_spi_real_autorizada",
              "raw_forcado_autorizado"):
        if p.get(f) is not False: b.append(f"{f}_nao_false")
    acoes = p.get("acoes_agora")
    if not isinstance(acoes, list) or acoes: b.append("acoes_agora_nao_vazia_ou_invalida")
    if p.get("chip_assertado") != "nao_confirmado":
        b.append("chip_assertado_sem_fonte")
    if p.get("compatible_assertado") is not None:
        b.append("compatible_assertado_sem_fonte")
    q = p.get("proibidos_quarentena")
    if not isinstance(q, list) or not PROIBIDOS.issubset(set(q)):
        b.append("quarentena_proibidos_incompleta")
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
    for k in CONHECIDOS:
        if k not in vistos: b.append(f"item_matriz_ausente:{k}")
    return _out(sorted(set(b)))

def _out(b):
    return {"veredito": ("BLOQUEADO_NAO_FLASHABLE_TOUCH" if b else
                         "DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"),
            "bloqueadores": b, "executar": False, "authorizes": False,
            "declares_fix": False, "hypothesis_only": True,
            "flash_reboot_ufs_autorizado": False,
            "escrita_spi_real_autorizada": False,
            "raw_forcado_autorizado": False}

if __name__ == "__main__":
    try: plano = json.loads(Path(sys.argv[1]).read_text())
    except Exception as e: print(json.dumps(_out([f"leitura:{e}"]))); sys.exit(2)
    r = avaliar(plano); print(json.dumps(r, indent=1, ensure_ascii=False))
    sys.exit(0 if not r["bloqueadores"] else 1)
