"""Modelo canonico w16-73-vmalloc16: inventario BLOCKED de vmalloc.

Constroi o inventario pinado a partir da matriz (vmalloc16_matriz):
tudo null/NAO-ALEGADO/NAO-PROVADO, HW=0, authorizes=false, placar
54/190, nenhuma area alegada. Cobertura e contagem de perguntas, nao
de provas; nao move o placar.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import vmalloc16_matriz as mz

LEGENDA_NULL = mz.LEGENDA_NULL
SUPERFICIES = mz.SUPERFICIES
CONFIG_CELULAS = mz.CONFIG_CELULAS
AREAS = mz.AREAS
METRICAS = mz.METRICAS
OPERACAO_CELULAS = mz.OPERACAO_CELULAS
REGRAS = mz.REGRAS
RISCOS = mz.RISCOS


def cobertura(inv):
    """Contagem de perguntas null, nao de provas; nao move o placar."""
    return (len(inv["superficies"]) * 3
            + len(inv["configuracao"]["celulas"])
            + len(inv["areas"]) * 6
            + len(inv["metricas"]) * 2
            + len(inv["operacoes"]["celulas"]))


def build_inventory():
    inv = {
        "schema": "w16-73-vmalloc16/v1",
        "lane": "w16-73-vmalloc16",
        "kernel": "7.3",
        "soc": "MT6899",
        "verdict": "BLOCKED",
        "flashable": "NAO-FLASHABLE",
        "hw_percent": 0,
        "authorizes": False,
        "placar": {"provados": 54, "total": 190},
        "legenda_null": LEGENDA_NULL,
        "superficies": [
            {"nome": n, "vocabulario": v, "presenca": None,
             "legivel": None, "formato_confirmado": None,
             "evidencia_ref": None, "medido": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n, v in SUPERFICIES],
        "configuracao": {
            "celulas": {c: None for c in CONFIG_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "config candidata e pergunta: presenca null, sem fonte",
        },
        "areas": [
            {"nome": n, "presenca": None, "inicio": None, "fim": None,
             "tamanho": None, "alinhamento": None, "guard": None,
             "evidencia_ref": None, "medido": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in AREAS],
        "metricas": [
            {"nome": n, "valor": None, "unidade_confirmada": None,
             "evidencia_ref": None, "medido": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in METRICAS],
        "operacoes": {
            "celulas": {c: None for c in OPERACAO_CELULAS},
            "executado": "NAO-ALEGADO",
            "estado": "NAO-PROVADO",
            "nota": ("desenho de operacao apenas: sem area alegada, "
                     "nada alocado nem executado alegado"),
        },
        "regras_nao_transferencia": [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in REGRAS],
        "riscos": [{"id": i, "risco": t} for i, t in RISCOS],
        "travamento": {"flip_permitido": False,
                       "ok_explicito_deivison": False,
                       "ler_vmallocinfo_hw": False,
                       "alocar_vmalloc": False,
                       "executar_hw": False,
                       "bloco_unico": None, "acao_nomeada": None,
                       "data_ok": None},
    }
    inv["cobertura"] = cobertura(inv)
    return inv
