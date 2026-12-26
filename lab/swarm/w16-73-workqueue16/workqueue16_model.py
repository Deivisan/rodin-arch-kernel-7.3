"""Modelo canonico w16-73-workqueue16: desenho de presenca workqueue (BLOCKED).

workqueue aqui e vocabulario de perguntas, nao execucao: fila/flag/
operacao listada nao prova presenca no rodin/MT6899 kernel 7.3, e
nenhum worker e alegado (nem criado nem nao criado: offline, sem fonte).
Toda celula de presenca/suporte fica null; worker_criado/executada/acao
ficam "NAO-ALEGADO". Nenhum pid, cpu, max_active ou work item entra.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum worker alegado")
# (nome, vocabulario): vocabulario e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("system_wq", "system_wq"),
    ("system_highpri_wq", "system_highpri_wq"),
    ("system_long_wq", "system_long_wq"),
    ("system_unbound_wq", "system_unbound_wq"),
    ("alloc_workqueue_api", "alloc_workqueue"),
    ("kworker_threads", "kworker"),
]
CONFIG_CELULAS = ["config_wq_power_efficient_default",
                  "wq_power_efficient_param", "unbound_cpumask",
                  "workqueue_watchdog_threshold", "max_active_default",
                  "rescuer_thread", "evidencia_ref"]
# Flags como perguntas: nao se afirma suporte nem efeito neste kernel.
FLAGS = ["wq_unbound", "wq_freezable", "wq_mem_reclaim",
         "wq_highpri", "wq_cpu_intensive", "wq_sysfs"]
OPERACOES = ["queue_work", "queue_delayed_work", "flush_workqueue",
             "cancel_work_sync", "mod_delayed_work", "destroy_workqueue"]
CONSUMIDORES = ["drm_display", "mmc_storage", "wifi_connsys",
                "usb_gadget"]
REGRAS = [
    ("s1", "fila listada nao prova workqueue nem config no rodin"),
    ("s2", "flag listada nao prova suporte nem efeito da flag"),
    ("s3", "workqueue desenhada nao prova worker criado nem pid"),
    ("s4", "queue desenhado nao prova work enfileirado nem executado"),
    ("s5", "consumidor listado nao prova uso de workqueue nem work"),
    ("s6", "workqueue de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "worker inventado vira prova falsa de execucao assincrona"),
    ("r2", "flush assumido trata work pendente como concluido e seguro"),
    ("r3", "freezable assumido suspende fila que talvez nao congele"),
    ("r4", "unbound assumido espalha work por cpu sem prova de afinidade"),
    ("r5", "ausencia assumida de workqueue fecha investigacao que nem abriu"),
    ("r6", "mem_reclaim assumido confia em rescuer nao provado sob pressao"),
]


def cobertura(inv):
    """Contagem de perguntas null, nao de provas; nao move o placar."""
    return (len(inv["superficies"]) * 3
            + len(inv["configuracao"]["celulas"])
            + len(inv["flags"]) * 2
            + len(inv["operacoes"]) * 2
            + len(inv["consumidores"]) * 2)


def build_inventory():
    inv = {
        "schema": "w16-73-workqueue16/v1",
        "lane": "w16-73-workqueue16",
        "kernel": "7.3",
        "soc": "MT6899",
        "verdict": "BLOCKED",
        "flashable": "NAO-FLASHABLE",
        "hw_percent": 0,
        "authorizes": False,
        "placar": {"provados": 54, "total": 190},
        "legenda_null": LEGENDA_NULL,
        "superficies": [
            {"nome": n, "vocabulario": c, "presenca": None,
             "utilizavel": None, "semantica_confirmada": None,
             "evidencia_ref": None, "worker_criado": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n, c in SUPERFICIES],
        "configuracao": {
            "celulas": {c: None for c in CONFIG_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "config e politica sao perguntas: presenca null, sem fonte",
        },
        "flags": [
            {"nome": n, "suportada": None, "efeito_confirmado": None,
             "evidencia_ref": None, "worker_criado": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in FLAGS],
        "operacoes": [
            {"nome": n, "presenca": None, "semantica_confirmada": None,
             "evidencia_ref": None, "executada": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in OPERACOES],
        "consumidores": [
            {"nome": n, "presenca": None, "usa_workqueue": None,
             "evidencia_ref": None, "acao_tomada": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in CONSUMIDORES],
        "regras_nao_transferencia": [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in REGRAS],
        "riscos": [{"id": i, "risco": t} for i, t in RISCOS],
        "travamento": {"flip_permitido": False,
                       "ok_explicito_deivison": False,
                       "criar_worker_hw": False,
                       "enfileirar_work_hw": False,
                       "executar_hw": False,
                       "bloco_unico": None, "acao_nomeada": None,
                       "data_ok": None},
    }
    inv["cobertura"] = cobertura(inv)
    return inv
