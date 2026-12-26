"""w15-73-compaction15 policy: compaction, presenca null, sem compactacao alegada.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: config, sysctl, sysfs, daemon e contadores sao
null (nao medidos) ate fonte primaria. Nenhuma compactacao foi
disparada, observada ou alegada nesta lane.
"""
LANE = "w15-73-compaction15"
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
    ("compaction-core", "mm", "desenho", []),
    ("direct-compaction", "alocacao", "desenho", ["compaction-core"]),
    ("page-migration", "migracao", "desenho", ["compaction-core"]),
    ("kcompactd", "daemon", "tbd", ["compaction-core"]),
    ("proactive-compaction", "proativo", "tbd", ["kcompactd"]),
    ("compact-memory-proc", "procfs", "tbd", ["compaction-core"]),
    ("proactiveness-extfrag-sysctl", "sysctl", "tbd", ["proactive-compaction"]),
    ("sysfs-node-compact", "sysfs", "tbd", ["compaction-core"]),
    ("thp-interacao", "hugepage", "tbd", ["direct-compaction"]),
    ("vmstat-compact-contadores", "vmstat", "tbd", []),
    ("disparar-compactacao-real", "proibido", "proibido", []),
    ("escrever-sysctl-compaction", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "compactacao_alegada", "acoes_agora",
            "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "compactar"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "compactacao ok", "compactacao funcionou", "compactacao realizada",
    "compactou", "kcompactd rodando", "kcompactd ativo",
    "presenca confirmada", "presente no aparelho", "medido no rodin",
    "testado no rodin", "hugepage alocada", "fragmentacao zerada",
    "compact_memory acionado", "sysctl ajustado",
]
