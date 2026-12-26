"""Modelo pinado w8-73-vpu8: ciclo de vida de sessao/buffer/fence.

Eixo novo vs lanes vpu anteriores (inventario de nos, firmware, matriz
HW, parser DTS, codec capability, dominio IOMMU, gate x no, matrizes
3D/4D): aqui a pergunta e TEMPORAL -- estados de sessao, transicoes,
filas de buffer, fences/sincronizacao, recuperacao de erro/watchdog e
concorrencia entre sessoes. Nada disso foi provado para o MT6899:
estado listado e pergunta, transicao listada nao afirma que ela existe
nem que e permitida (permitido=null, nem true nem false).
"""
LANE = "w8-73-vpu8"
KERNEL = "7.3"
SOC = "MT6899"
DEVICE = "rodin"
VERDICT = "BLOCKED"
EIXO = "ciclo-de-vida-sessao-buffer-fence-recuperacao"
HERDA = ["w1-73-vpu", "w6-73-vpu", "w6-73-vpu2", "w6-73-vpu3",
         "w6-73-vpu4", "w8-73-vpu4", "w20-73-vpu5", "w30-73-vpu6",
         "w34-73-vpu7", "w36-73-vpu8"]
LEGENDA_NULL = ("null = NAO-PROVADO + evidencia_ref ausente + "
                "comportamento nao afirmado (nem existe nem nao existe, "
                "nem permitido nem proibido)")

ESTADOS = ["fechada", "aberta", "configurada", "streaming",
           "drenando", "pausada", "erro", "resetando"]
# Pares canonicos = perguntas ordenadas, nao afirmacoes de existencia.
TRANSICOES = [("fechada", "aberta"), ("aberta", "configurada"),
              ("configurada", "streaming"), ("streaming", "drenando"),
              ("drenando", "configurada"), ("streaming", "pausada"),
              ("pausada", "streaming"), ("pausada", "drenando"),
              ("streaming", "erro"), ("configurada", "erro"),
              ("erro", "resetando"), ("resetando", "fechada"),
              ("resetando", "configurada"), ("aberta", "fechada"),
              ("configurada", "fechada"), ("erro", "fechada")]
TRANSICAO_CAMPOS = ["de", "para", "gatilho", "permitido",
                    "timeout_ms", "evidencia_ref"]

FILAS = ["entrada", "saida"]
BUFFER_CAMPOS = ["num_min", "num_max", "formato_pixel",
                 "tamanho_max_bytes", "alinhamento_bytes", "stride_regra",
                 "cache_coerencia", "dma_buf_import", "dma_buf_export",
                 "mapeamento_iommu_por_buffer", "refcount_regra",
                 "liberacao_apos_fence", "fonte_ref"]
FENCE_CAMPOS = ["fence_entrada_suportada", "fence_saida_gerada",
                "sync_file_exposto", "sinalizacao_em_erro",
                "sinalizacao_em_timeout", "ordem_sinalizacao_vs_frame",
                "deadline_ms", "fonte_ref"]
RECUPERACAO_CAMPOS = ["watchdog_presente", "watchdog_timeout_ms",
                      "reset_tipo", "max_tentativas", "backoff_ms",
                      "sessao_sobrevive_reset",
                      "buffers_sobrevivem_reset", "estado_apos_erro",
                      "erro_propaga_userspace",
                      "firmware_recarrega_apos_reset", "fonte_ref"]
CONCORRENCIA_CAMPOS = ["sessoes_max", "isolamento_entre_sessoes",
                       "erro_derruba_outras_sessoes",
                       "compartilha_fila_hardware", "arbitragem",
                       "fonte_ref"]

REGRAS = [
    ("s1", "fence sinalizada nao prova frame pronto nem buffer seguro "
           "para reuso sem fonte do bloco"),
    ("s2", "timeout de watchdog nao prova reset seguro nem estado "
           "conhecido apos o reset"),
    ("s3", "sessao fechada nao prova buffers liberados, refcount zerado "
           "nem mapeamento IOMMU desfeito"),
    ("s4", "transicao listada nao afirma existencia nem permissao; "
           "permitido=null ate fonte primaria do MT6899"),
    ("s5", "comportamento de sessao de outro SoC/driver generico nao "
           "transfere para o rodin"),
    ("s6", "erro numa sessao nao afirma isolamento nem derrubada das "
           "outras sessoes"),
    ("s7", "drenagem completa nao prova que nenhum frame ficou retido "
           "no hardware"),
    ("s8", "recuperacao sem firmware provado nao afirma recarga, "
           "persistencia de estado nem retomada de streaming"),
]
RISCOS = [
    "r1: reuso de buffer antes da fence real = corrupcao silenciosa",
    "r2: reset assumido seguro sem prova = estado de HW desconhecido",
    "r3: vazamento de refcount/mapeamento ao fechar sessao em erro",
    "r4: deadlock se fence de saida nunca sinaliza em erro/timeout",
    "r5: sessao zumbi segurando fila de hardware apos watchdog",
    "r6: erro de uma sessao derrubando sessoes alheias sem isolamento",
    "r7: total de perguntas lido como prova de comportamento",
    "r8: flip/streaming sem OK explicito nomeando acao e bloco unico",
]


def cobertura_esperada():
    return {
        "estados": len(ESTADOS),
        "transicoes": len(TRANSICOES),
        "celulas_buffer": len(FILAS) * len(BUFFER_CAMPOS),
        "celulas_fence": len(FENCE_CAMPOS),
        "celulas_recuperacao": len(RECUPERACAO_CAMPOS),
        "celulas_concorrencia": len(CONCORRENCIA_CAMPOS),
        "total_perguntas": (len(ESTADOS) + len(TRANSICOES)
                            + len(FILAS) * len(BUFFER_CAMPOS)
                            + len(FENCE_CAMPOS)
                            + len(RECUPERACAO_CAMPOS)
                            + len(CONCORRENCIA_CAMPOS)),
    }
