"""Matriz canonica w15-73-cma15: desenho de presenca CMA (BLOCKED).

CMA (Contiguous Memory Allocator) aqui e vocabulario de perguntas, nao
medicao de pool: superficie/config/area listada nao prova presenca no
rodin/MT6899, e nenhum tamanho de pool, total ou livre e alegado.
Toda celula de presenca/valor fica null; medido/executado ficam
"NAO-ALEGADO" (nem true nem false: offline, nenhum dos dois tem fonte).

Eixo ortogonal a mm14: mm14 julga relacoes entre pool/ION/heaps
(quem backa quem, migracao, sobreposicao). Esta lane julga a presenca
do subsistema CMA em si (superficies, config candidata, areas,
metricas de pool e operacoes) antes de qualquer relacao ou alocacao.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum pool "
                "medido alegado")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_meminfo_cma", "/proc/meminfo campos CmaTotal/CmaFree"),
    ("debugfs_cma", "/sys/kernel/debug/cma/"),
    ("dt_reserved_memory", "reserved-memory com compatible shared-dma-pool"),
    ("cmdline_cma", "parametro cma= na cmdline"),
    ("dmesg_reserva_cma", "linha de reserva CMA no log do kernel"),
    ("proc_cmdline", "/proc/cmdline"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_cma", "config_dma_cma", "config_cma_areas",
                  "config_cma_size_mbytes", "config_cma_size_percentage",
                  "config_cma_alignment", "config_cma_debug",
                  "evidencia_ref"]
# Areas como perguntas de presenca apenas: sem tamanho, sem base, sem
# relacao com heap/ION (isso e mm14, nao duplicar aqui).
AREAS = ["area_padrao_global", "area_por_dispositivo",
         "area_compartilhada", "area_dedicada_candidata"]
# Metricas de pool: desenho de campos a confirmar. Valor sempre null;
# nenhum pool medido (total/livre/usado/bloco) e alegado nesta lane.
METRICAS = ["cma_total", "cma_livre", "cma_usado",
            "maior_bloco_contiguo", "falhas_alocacao",
            "paginas_migradas", "fragmentacao"]
OPERACAO_CELULAS = ["alocacao_contigua", "liberacao", "migracao_paginas",
                    "compactacao", "fallback_sem_cma",
                    "falha_fragmentacao", "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca nem CONFIG_CMA no rodin"),
    ("s2", "campo CmaTotal listado nao prova pool medido nem tamanho"),
    ("s3", "area desenhada nao prova area reservada nem base ou tamanho"),
    ("s4", "operacao desenhada nao prova alocacao executada nem sucesso"),
    ("s5", "config candidata nao prova valor compilado nem cmdline real"),
    ("s6", "CMA de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "pool inventado vira dimensionamento falso de memoria contigua"),
    ("r2", "tamanho chutado de area reserva memoria sem fonte primaria"),
    ("r3", "CmaFree assumido mascara fragmentacao e falha de alocacao"),
    ("r4", "alocacao contigua assumida promete o que o pool nao entrega"),
    ("r5", "ausencia assumida de CMA fecha investigacao que nem abriu"),
    ("r6", "cmdline de outro aparelho tratada como cmdline do rodin"),
]
