"""w17-73-writeback17 policy: writeback, presenca null, sem flush alegado.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: limites dirty de sysctl, paginas sujas/em
writeback vigentes, threads flusher/wb e contadores sao null (nao
medidos) ate fonte primaria. Nenhum flush/sync/fsync/writeback foi
disparado, concluido ou alegado nesta lane; nada foi lido nem escrito.
"""
LANE = "w17-73-writeback17"
KERNEL = "7.3"
BASE = "f31aa90"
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
    ("pagina-suja-conceito", "pagina", "desenho", []),
    ("inode-suja-conceito", "inode", "desenho", ["pagina-suja-conceito"]),
    ("bdi-writeback-conceito", "bdi", "desenho", ["inode-suja-conceito"]),
    ("flusher-conceito", "flusher", "desenho", ["bdi-writeback-conceito"]),
    ("dirty-ratio-sysctl", "sysctl", "tbd", ["pagina-suja-conceito"]),
    ("dirty-background-sysctl", "sysctl", "tbd", ["pagina-suja-conceito"]),
    ("dirty-expire-writeback-sysctl", "sysctl", "tbd",
     ["flusher-conceito"]),
    ("paginas-sujas-vigentes", "procfs", "tbd", ["pagina-suja-conceito"]),
    ("writeback-vigente", "procfs", "tbd", ["bdi-writeback-conceito"]),
    ("flusher-threads-vigentes", "thread", "tbd", ["flusher-conceito"]),
    ("flush-real", "proibido", "proibido", []),
    ("escrever-sysctl-vm-real", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "flush_alegado",
            "acoes_agora", "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "flush_real"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "flush realizado", "flush concluido", "flush disparado",
    "writeback realizado", "writeback concluido", "writeback disparado",
    "sync executado", "fsync executado", "fdatasync executado",
    "syncfs executado", "paginas descarregadas", "pagina descarregada",
    "paginas sujas descarregadas", "dirty pages flushed",
    "presenca confirmada", "presente no aparelho",
    "medido no rodin", "testado no rodin", "lido no rodin",
    "dirty ratio ajustado", "sysctl vm ajustado", "sysctl ajustado",
    "flusher confirmado", "threads flusher confirmadas",
    "contadores writeback lidos", "vmstat lido", "meminfo lido",
    "ufs escrito", "dados persistidos no aparelho",
]
