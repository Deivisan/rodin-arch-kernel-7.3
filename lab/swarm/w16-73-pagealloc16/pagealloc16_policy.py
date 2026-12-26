"""w16-73-pagealloc16 policy: page allocator, presenca null.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: config, sysctl, procfs, daemon e contadores sao
null (nao medidos) ate fonte primaria. Nenhum watermark vigente foi
lido, ajustado ou alegado nesta lane.
"""
LANE = "w16-73-pagealloc16"
KERNEL = "7.3"
BASE = "4a2a9ed"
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
    ("buddy-allocator", "mm", "desenho", []),
    ("free-area-ordens", "free-list", "desenho", ["buddy-allocator"]),
    ("migratetype-fallback", "migratetype", "desenho", ["free-area-ordens"]),
    ("allocpages-gfp", "alocacao", "desenho", ["buddy-allocator"]),
    ("watermarks-zona", "watermark", "tbd", ["buddy-allocator"]),
    ("min-free-kbytes-sysctl", "sysctl", "tbd", ["watermarks-zona"]),
    ("watermark-scale-factor-sysctl", "sysctl", "tbd", ["watermarks-zona"]),
    ("kswapd", "daemon", "tbd", ["watermarks-zona"]),
    ("pcp-percpu-pages", "per-cpu", "tbd", ["allocpages-gfp"]),
    ("zoneinfo-vmstat-contadores", "procfs", "tbd", []),
    ("escrever-watermark-real", "proibido", "proibido", []),
    ("forcar-alocacao-real", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "watermark_medido_alegado",
            "acoes_agora", "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "alocar"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "watermark vigente confirmado", "watermark lido no aparelho",
    "kswapd rodando", "kswapd ativo", "alocacao ok",
    "alocacao funcionou", "paginas livres confirmadas",
    "presenca confirmada", "presente no aparelho",
    "medido no rodin", "testado no rodin",
    "min_free_kbytes ajustado", "watermark ajustado",
    "reclaim observado", "oom observado",
]
