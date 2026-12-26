"""w16-73-readahead16 policy: readahead, presenca null, sem janela alegada.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: janela vigente, read_ahead_kb em sysfs, estado
por arquivo, dicas fadvise em uso, contadores e tracepoints sao null
(nao medidos) ate fonte primaria. Nenhuma janela de readahead foi
lida, alterada, disparada ou alegada nesta lane.
"""
LANE = "w16-73-readahead16"
KERNEL = "7.3"
BASE = "c4193a4"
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
    ("readahead-janela-conceito", "janela", "desenho", []),
    ("acesso-sequencial", "padrao-acesso", "desenho",
     ["readahead-janela-conceito"]),
    ("acesso-aleatorio", "padrao-acesso", "desenho",
     ["readahead-janela-conceito"]),
    ("estado-readahead-arquivo", "estado", "desenho",
     ["readahead-janela-conceito"]),
    ("fadvise-dicas", "dica", "desenho", ["acesso-sequencial"]),
    ("backing-dev-readahead", "bdi", "desenho",
     ["readahead-janela-conceito"]),
    ("janela-vigente-rodin", "janela", "tbd",
     ["readahead-janela-conceito"]),
    ("sysfs-read-ahead-kb", "sysfs", "tbd", ["backing-dev-readahead"]),
    ("ra-pages-valor", "valor", "tbd", ["janela-vigente-rodin"]),
    ("fadvise-uso-vigente", "uso", "tbd", ["fadvise-dicas"]),
    ("contador-readahead", "contador", "tbd", []),
    ("trace-readahead", "tracepoint", "tbd", []),
    ("alterar-janela-real", "proibido", "proibido", []),
    ("disparar-readahead-real", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "janela_alegada",
            "acoes_agora", "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "alterar_janela"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "janela de readahead confirmada", "janela confirmada",
    "janela vigente confirmada", "readahead ativo",
    "readahead disparado", "readahead executado",
    "cache aquecido", "page cache aquecido",
    "read_ahead_kb ajustado", "read ahead kb ajustado",
    "ra_pages ajustado", "janela ajustada",
    "fadvise aplicado", "willneed aplicado",
    "presenca confirmada", "presente no aparelho",
    "medido no rodin", "testado no rodin",
    "leitura antecipada confirmada", "hit de readahead confirmado",
]
