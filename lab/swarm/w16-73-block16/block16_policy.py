"""w16-73-block16 policy: block layer, presenca null, sem I/O alegado.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: dispositivo de bloco, scheduler vigente,
parametros de fila, blk-mq, particoes e diskstats sao null (nao
medidos) ate fonte primaria. Nenhum I/O de bloco foi submetido,
concluido ou alegado nesta lane; nada foi lido nem escrito.
"""
LANE = "w16-73-block16"
KERNEL = "7.3"
BASE = "50df282"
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
    ("bio-conceito", "bio", "desenho", []),
    ("request-queue-conceito", "fila", "desenho", ["bio-conceito"]),
    ("gendisk-conceito", "gendisk", "desenho", ["request-queue-conceito"]),
    ("io-scheduler-conceito", "scheduler", "desenho",
     ["request-queue-conceito"]),
    ("dispositivo-bloco-vigente", "dispositivo", "tbd",
     ["gendisk-conceito"]),
    ("scheduler-vigente-sysfs", "sysfs", "tbd", ["io-scheduler-conceito"]),
    ("queue-params-sysfs", "sysfs", "tbd", ["request-queue-conceito"]),
    ("blk-mq-hw-queues", "blk-mq", "tbd", ["request-queue-conceito"]),
    ("particoes-vigentes", "particao", "tbd", ["gendisk-conceito"]),
    ("proc-diskstats", "procfs", "tbd", []),
    ("io-real-bloco", "proibido", "proibido", []),
    ("escrever-sysfs-queue-real", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "io_bloco_alegado",
            "acoes_agora", "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "io_real"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "io realizado", "io concluido", "io submetido",
    "leitura de bloco realizada", "escrita em bloco realizada",
    "bloco lido", "bloco escrito", "setor lido", "setor escrito",
    "dispositivo de bloco presente", "dispositivo presente",
    "particao montada", "particoes confirmadas",
    "presenca confirmada", "presente no aparelho",
    "medido no rodin", "testado no rodin", "lido no rodin",
    "scheduler ajustado", "scheduler vigente confirmado",
    "queue ajustada", "discard executado", "fstrim executado",
    "throughput medido", "iops medido", "latencia de io medida",
    "diskstats lido", "ufs lido", "ufs escrito",
]
