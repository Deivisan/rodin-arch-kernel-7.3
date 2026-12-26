"""Modelo opp6: admissao de coleta read-only de frequencias (offline, HW=0).

Eixo novo vs opp anteriores: w1 endpoints/quarentena, w3/opp4/opp5 dono
cpufreq e LUT CSRAM x opp-table. Aqui o objeto e o contrato de intake de
uma futura coleta HW 6.6 read-only: o que seria admissivel como evidencia
de frequencia, sem executar coleta, sem provar tensao e sem habilitar nada.
"""
ENDPOINTS = {"policy0": (300, 2100), "policy4": (400, 3000),
             "policy7": (1000, 3250)}
CPUS = {"policy0": [0, 1, 2, 3], "policy4": [4, 5, 6], "policy7": [7]}
POLICIES = ["policy0", "policy4", "policy7"]
TETO = "DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO"
COMANDOS = [
    "cat /sys/devices/system/cpu/cpufreq/policy0/scaling_available_frequencies",
    "cat /sys/devices/system/cpu/cpufreq/policy4/scaling_available_frequencies",
    "cat /sys/devices/system/cpu/cpufreq/policy7/scaling_available_frequencies",
]
REQUER = ["proveniencia-coleta-hw-readonly-6.6", "sha256-da-saida-bruta",
          "endpoints-exatos-inclusos", "frequencias-unicas-monotonicas",
          "policy-e-cpus-exatas", "tensao-permanece-lacuna"]
BLOQUEIOS = ["coleta-nao-executada-nesta-lane", "tensao-por-opp-lacuna",
             "frequencia-nao-prova-tensao", "endpoint-66-nao-prova-dvfs-73",
             "enable-exige-ok-explicito-externo"]
FONTES = ["docs/swarm/w1-73-opp.md", "docs/swarm/w3-73-opp3.md",
          "docs/swarm/w6-73-opp4.md", "docs/swarm/w6-73-opp5.md"]
