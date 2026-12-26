"""Modelo canonico w15-73-psi15: desenho de presenca PSI (BLOCKED).

PSI (Pressure Stall Information) aqui e vocabulario de perguntas, nao
medicao: superficie listada nao prova presenca no rodin/MT6899, metrica
listada nao prova valor, e nenhuma pressao medida e alegada. Toda celula
de presenca/valor fica null; medido/acionado/acao ficam "NAO-ALEGADO"
(nem true nem false: offline, nenhum dos dois tem fonte).
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhuma pressao "
                "medida alegada")
# (nome, caminho_vocabulario): caminho e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_cpu", "/proc/pressure/cpu"),
    ("proc_memory", "/proc/pressure/memory"),
    ("proc_io", "/proc/pressure/io"),
    ("cgroup_cpu", "cpu.pressure"),
    ("cgroup_memory", "memory.pressure"),
    ("cgroup_io", "io.pressure"),
]
CONFIG_CELULAS = ["config_psi", "config_psi_default_disabled",
                  "cmdline_psi", "proc_montado", "cgroup_v2_montado",
                  "permissao_leitura", "evidencia_ref"]
# some/full x janelas/total: desenho de campos a confirmar por recurso.
# Nao se afirma que todo campo exista nem seja significativo em todo
# recurso (ex.: full em cpu e pergunta, nao fato).
METRICAS = ["some_avg10", "some_avg60", "some_avg300", "some_total",
            "full_avg10", "full_avg60", "full_avg300", "full_total"]
GATILHO_CELULAS = ["escrita_trigger", "poll_epoll", "limiar", "janela",
                   "disparo", "acao_associada", "evidencia_ref"]
CONSUMIDORES = ["systemd_oomd", "lmkd_android", "monitor_userspace",
                "coletor_metricas"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca nem CONFIG_PSI no rodin"),
    ("s2", "presenca de arquivo PSI nao prova pressao medida nem valor"),
    ("s3", "some nao prova full, e avg nao prova total nem causa"),
    ("s4", "gatilho desenhado nao prova gatilho armado nem disparo"),
    ("s5", "consumidor listado nao prova consumo de PSI nem acao tomada"),
    ("s6", "PSI de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "pressao inventada vira diagnostico falso de memoria ou io"),
    ("r2", "limiar de gatilho chutado dispara acao sem medicao real"),
    ("r3", "some lido como full superestima stall de todas as tarefas"),
    ("r4", "acao de oomd ou lmkd assumida mata processo sem prova"),
    ("r5", "ausencia assumida de PSI fecha investigacao que nem abriu"),
    ("r6", "media de janela curta tratada como tendencia confunde causa"),
]


def cobertura(inv):
    """Contagem de perguntas null, nao de provas; nao move o placar."""
    return (len(inv["superficies"]) * 3
            + len(inv["configuracao"]["celulas"])
            + len(inv["metricas"]) * 2
            + len(inv["gatilhos"]["celulas"])
            + len(inv["consumidores"]) * 2)


def build_inventory():
    inv = {
        "schema": "w15-73-psi15/v1",
        "lane": "w15-73-psi15",
        "kernel": "7.3",
        "soc": "MT6899",
        "verdict": "BLOCKED",
        "flashable": "NAO-FLASHABLE",
        "hw_percent": 0,
        "authorizes": False,
        "placar": {"provados": 54, "total": 190},
        "legenda_null": LEGENDA_NULL,
        "superficies": [
            {"nome": n, "caminho_vocabulario": c, "presenca": None,
             "legivel": None, "formato_confirmado": None,
             "evidencia_ref": None, "medido": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n, c in SUPERFICIES],
        "configuracao": {
            "celulas": {c: None for c in CONFIG_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "config e cmdline sao perguntas: presenca null, sem fonte",
        },
        "metricas": [
            {"nome": n, "valor": None, "unidade_confirmada": None,
             "evidencia_ref": None, "medido": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in METRICAS],
        "gatilhos": {
            "celulas": {c: None for c in GATILHO_CELULAS},
            "acionado": "NAO-ALEGADO",
            "estado": "NAO-PROVADO",
            "nota": "desenho de gatilho apenas: nada armado, nada disparado alegado",
        },
        "consumidores": [
            {"nome": n, "presenca": None, "consome_psi": None,
             "evidencia_ref": None, "acao_tomada": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in CONSUMIDORES],
        "regras_nao_transferencia": [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in REGRAS],
        "riscos": [{"id": i, "risco": t} for i, t in RISCOS],
        "travamento": {"flip_permitido": False,
                       "ok_explicito_deivison": False,
                       "ler_pressao_hw": False,
                       "armar_gatilho": False,
                       "executar_hw": False,
                       "bloco_unico": None, "acao_nomeada": None,
                       "data_ok": None},
    }
    inv["cobertura"] = cobertura(inv)
    return inv
