"""Modelo canonico w9-73-cgroup9: cgroup v2 offline (BLOCKED).

Vocabulario de perguntas, nao afirmacoes: controller listado nao prova
disponibilidade no rodin/MT6899, limite listado nao prova valor nem
aplicacao, e pressao/zram sem fonte ficam null (sem numeros inventados).
"""
LEGENDA_NULL = "NAO-PROVADO: sem evidencia; comportamento nao afirmado (nem existe nem nao existe)"
CONTROLLERS = ["cpu", "memory", "io", "pids", "cpuset", "freezer"]
SLICES = ["init.scope", "system.slice", "user.slice"]
LIMITES = ["memory.max", "memory.high", "memory.low", "memory.min",
           "memory.swap.max", "cpu.max", "cpu.weight", "io.max",
           "io.weight", "pids.max"]
DELEGACAO_CELULAS = ["delegate_controllers", "delegate_subgroup",
                     "user_slice_delegado", "quem_gerencia_raiz",
                     "processo_interno_raiz", "evidencia_ref"]
PRESSAO_CELULAS = ["psi_memory_some", "psi_memory_full",
                   "memory_pressure_eventos", "oom_kill_contagem",
                   "zram_presente", "zram_tamanho", "zram_algoritmo",
                   "zram_prioridade_swap", "swap_total",
                   "relacao_pressao_zram", "evidencia_ref"]
REGRAS = [
    ("s1", "controller disponivel nao prova limite aplicado"),
    ("s2", "limite declarado em unit nao prova escrita no cgroupfs"),
    ("s3", "delegacao systemd nao prova controller habilitado no subtree"),
    ("s4", "pressao PSI nao prova causa nem papel do zram"),
    ("s5", "zram presente nao prova swap ativo nem alivio de pressao"),
    ("s6", "comportamento de outro SoC ou distro nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "memory.max assumido aplicado sem prova mata processo sob pressao"),
    ("r2", "delegacao ampla permite escapar do limite do slice pai"),
    ("r3", "processo interno na raiz quebra a regra no-internal-process"),
    ("r4", "cpu.max ou io.max inventado estrangula servico sem medicao"),
    ("r5", "zram dimensionado por chute troca pressao de memoria por CPU"),
    ("r6", "oom_kill atribuido ao cgroup sem contagem confunde diagnostico"),
]

def cobertura(inv):
    return (len(inv["controllers"]) * 2 + len(inv["delegacao"]["celulas"])
            + len(inv["delegacao"]["slices"]) * 2 + len(inv["limites"]) * 2
            + len(inv["pressao_memoria"]["celulas"]))

def build_inventory():
    inv = {
        "schema": "w9-73-cgroup9/v1",
        "lane": "w9-73-cgroup9",
        "kernel": "7.3",
        "soc": "MT6899",
        "verdict": "BLOCKED",
        "flashable": "NAO-FLASHABLE",
        "hw_percent": 0,
        "authorizes": False,
        "placar": {"provados": 54, "total": 190},
        "legenda_null": LEGENDA_NULL,
        "controllers": [{"nome": n, "disponivel": None,
                         "habilitado_subtree": None, "evidencia_ref": None,
                         "estado": "NAO-PROVADO"} for n in CONTROLLERS],
        "delegacao": {
            "celulas": {c: None for c in DELEGACAO_CELULAS},
            "slices": [{"nome": n, "delegate": None, "controllers": None,
                        "evidencia_ref": None, "estado": "NAO-PROVADO"}
                       for n in SLICES],
            "estado": "NAO-PROVADO",
        },
        "limites": [{"nome": n, "valor_declarado": None,
                     "aplicado": "NAO-ALEGADO", "evidencia_ref": None,
                     "estado": "NAO-PROVADO"} for n in LIMITES],
        "pressao_memoria": {
            "celulas": {c: None for c in PRESSAO_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "pressao vs zram sem numeros inventados: tudo null ate haver fonte",
        },
        "regras_nao_transferencia": [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in REGRAS],
        "riscos": [{"id": i, "risco": t} for i, t in RISCOS],
        "travamento": {"flip_permitido": False,
                       "ok_explicito_deivison": False,
                       "aplicar_limites": False,
                       "escrever_cgroupfs": False,
                       "executar_hw": False,
                       "bloco_unico": None, "acao_nomeada": None,
                       "data_ok": None},
    }
    inv["cobertura"] = cobertura(inv)
    return inv
