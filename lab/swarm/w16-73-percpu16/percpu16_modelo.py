"""Constantes percpu16: desenho presenca null, sem alocacao alegada."""
INV = dict(
    lane="w16-73-percpu16", kernel="7.3", soc="MT6899", device="rodin",
    rotulo="NAO-FLASHABLE", veredito="NO_GO_PERCPU16",
    teto="DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO", placar="54/190",
)
BOOLS_F = ("flashable", "executar", "authorizes", "authorizes_flash",
           "authorizes_probe", "authorizes_write", "enable_liberado")
INTS_0 = ("prova_hw", "hw_validado_pct", "placar_delta")
EIXO = "percpu-presenca-null-sem-alocacao-alegada"
# Campos null obrigatorios por linha da matriz: presenca/tamanho nunca
# estimados a partir de nome de mecanismo, cluster ou outro SoC/kernel.
LINHA_NULLS = ("presente", "fonte", "tamanho_bytes", "alinhamento_bytes",
               "nr_cpus_alocado", "chunk_bytes")
LINHA_FALSE = ("alocacao_alegada", "alocacao_executada", "afirmado",
               "provado_rodin")
ALOCADOR_NULLS = ("presente", "tipo", "fonte", "first_chunk_bytes",
                  "reserved_bytes", "chunk_size_bytes", "nr_chunks",
                  "utilizacao_pct", "fragmentacao_pct")
MASCARAS_NULLS = ("nr_cpu_ids", "possible", "present", "online", "fonte")
HOTPLUG_NULLS = ("cpuhp_presente", "callbacks", "estado", "fonte")
