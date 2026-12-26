"""w15-73-numabalancing15 policy: NUMA balancing, presenca null.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: config, sysctl, topologia e userspace sao null
(nao medidos) ate fonte primaria. MT6899 NUMA nao e alegado: nao se
afirma que o SoC tenha nos NUMA, nem que nao tenha. Nenhum balancing
foi habilitado, medido ou alegado.
"""
LANE = "w15-73-numabalancing15"
KERNEL = "7.3"
BASE = "1f7476c"
PLACAR = [54, 190]
GATES = ["G0", "G1", "G2", "G3", "G4"]
# vocabulario fechado; ativo/okay/liberado/presente nao existem
STATUS = ["proibido", "bloqueado", "tbd", "desenho"]
ORDEM = {s: i for i, s in enumerate(STATUS)}
# padrao exato por teto (fail-closed): tbd nao avanca sem G0 resolvido
PADRAO = {
    "desenho": ["desenho"] * 5,
    "tbd": ["tbd", "bloqueado", "bloqueado", "bloqueado", "bloqueado"],
    "proibido": ["proibido"] * 5,
}
# id, tipo, teto, depende_de
NOS = [
    ("autonuma-conceito", "mm", "desenho", []),
    ("scan-pte-conceito", "mm", "desenho", ["autonuma-conceito"]),
    ("fault-migracao-conceito", "mm", "desenho", ["scan-pte-conceito"]),
    ("mbind-mempolicy-conceito", "syscall", "desenho", []),
    ("migrate-pages-conceito", "syscall", "desenho", []),
    ("config-numa-balancing", "config", "tbd", []),
    ("sysctl-numa-balancing", "sysctl", "tbd", ["config-numa-balancing"]),
    ("topologia-numa-mt6899", "topologia", "tbd", []),
    ("nodes-sysfs", "sysfs", "tbd", ["topologia-numa-mt6899"]),
    ("numactl-userspace", "userspace", "tbd", []),
    ("habilitar-numa-balancing-rodin", "proibido", "proibido", []),
    ("alegar-numa-mt6899", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "balancing_alegado", "acoes_agora",
            "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "habilitar"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "numa presente", "mt6899 e numa", "mt6899 tem numa",
    "balancing habilitado", "balancing ativo", "balancing funcionou",
    "migracao funcionou", "numactl funcionou", "presenca confirmada",
    "presente no aparelho", "medido no rodin", "testado no rodin",
    "nodes confirmados", "dois nodes", "multiplos nodes",
    "topologia confirmada",
]
