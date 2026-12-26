"""Matriz canonica w16-73-vmalloc16: desenho de presenca vmalloc (BLOCKED).

vmalloc aqui e vocabulario de perguntas, nao medicao de area virtual:
superficie/config/area listada nao prova presenca no rodin/MT6899, e
nenhuma area e alegada -- sem inicio, fim, faixa, tamanho, alinhamento
ou guard page afirmados. Toda celula de presenca/valor fica null;
medido/executado ficam "NAO-ALEGADO" (nem true nem false: offline,
nenhum dos dois tem fonte).

Eixo: presenca do subsistema vmalloc em si (superficies, config
candidata, areas virtuais candidatas, metricas e operacoes) antes de
qualquer alocacao, mapeamento ou dimensionamento de espaco virtual.
Nao julga CMA, compaction nem relacao com pools/heaps de outras lanes.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhuma area "
                "vmalloc alegada")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_vmallocinfo", "/proc/vmallocinfo"),
    ("proc_meminfo_vmalloc",
     "/proc/meminfo campos VmallocTotal/VmallocUsed/VmallocChunk"),
    ("proc_config", "/proc/config.gz"),
    ("dmesg_faixa_vmalloc", "linha de faixa vmalloc no log do kernel"),
    ("debugfs_candidata", "superficie debugfs candidata de vmalloc"),
    ("simbolos_vmalloc", "simbolos vmalloc/vfree candidatos no kernel"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_suporte_vmalloc_candidato",
                  "config_debug_vm_candidato",
                  "config_vmap_stack_candidato",
                  "config_kasan_vmalloc_candidato",
                  "config_vmalloc_debug_candidato",
                  "evidencia_ref"]
# Areas como perguntas de presenca apenas: sem inicio, sem fim, sem
# faixa, sem tamanho, sem alinhamento e sem guard alegados.
AREAS = ["area_vmalloc_geral", "area_vmap", "area_ioremap_candidata",
         "area_modulos_candidata", "area_com_guard_candidata",
         "area_sem_guard_candidata"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhum
# total/usado/chunk medido e alegado nesta lane.
METRICAS = ["vmalloc_total", "vmalloc_usado", "maior_chunk",
            "areas_ativas", "areas_livres", "falhas_alocacao",
            "fragmentacao"]
OPERACAO_CELULAS = ["vmalloc", "vzalloc", "vfree", "vmap", "vunmap",
                    "vmalloc_user_candidato",
                    "remap_vmalloc_range_candidato", "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca de vmalloc no rodin"),
    ("s2", "campo VmallocTotal listado nao prova area nem tamanho medido"),
    ("s3", "area desenhada nao prova faixa, inicio, fim ou guard reais"),
    ("s4", "operacao desenhada nao prova alocacao executada nem sucesso"),
    ("s5", "config candidata nao prova valor compilado nem simbolo presente"),
    ("s6", "vmalloc de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "faixa inventada vira mapa virtual falso do kernel"),
    ("r2", "tamanho chutado dimensiona alocacao sem fonte primaria"),
    ("r3", "chunk assumido mascara fragmentacao e falha de vmalloc"),
    ("r4", "guard assumida promete protecao que nao foi provada"),
    ("r5", "ausencia assumida de vmalloc fecha investigacao que nem abriu"),
    ("r6", "vmallocinfo de outro aparelho tratado como leitura do rodin"),
]
