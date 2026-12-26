"""Matriz canonica w16-73-dentry16: desenho de presenca dentry/inode.

Dentry/inode cache aqui e vocabulario de perguntas, nao medicao: superficie/
config/cache listado nao prova presenca no rodin/MT6899, e nenhum hit e
alegado -- sem hit, miss, entradas, tamanho ou politica de shrinker
afirmados. Toda celula de presenca/valor fica null; medido/executado ficam
"NAO-ALEGADO" (nem true nem false: offline, nenhum dos dois tem fonte).

Eixo: presenca dos caches de dentry/inode em si (superficies, config
candidata, caches candidatos, metricas e operacoes) antes de qualquer
leitura de contador, lookup ou reclaim. Nao julga page cache, slab, VFS
generico nem filesystem de outras lanes.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum hit "
                "dentry/inode alegado")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_sys_fs_dentry_state", "/proc/sys/fs/dentry-state"),
    ("proc_sys_fs_inode_state",
     "/proc/sys/fs/inode-state e inode-nr candidatos"),
    ("proc_slabinfo_dentry_inode",
     "linhas dentry/inode_cache candidatas em /proc/slabinfo"),
    ("proc_meminfo_sreclaimable",
     "campo SReclaimable candidato em /proc/meminfo"),
    ("proc_config", "/proc/config.gz"),
    ("simbolos_dentry_inode",
     "simbolos d_lookup/lookup e inode candidatos no kernel"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_dcache_candidato",
                  "config_inode_cache_candidato",
                  "config_dentry_negativo_candidato",
                  "config_shrinker_dcache_candidato",
                  "config_debug_dcache_candidato",
                  "evidencia_ref"]
# Caches como perguntas de presenca apenas: sem hit, sem miss, sem
# entradas, sem tamanho e sem politica de shrinker alegados.
CACHES = ["cache_dentry_positivo_candidato",
          "cache_dentry_negativo_candidato",
          "cache_inode_candidato",
          "cache_dentry_hash_candidato",
          "cache_inode_hash_candidato",
          "cache_shrinker_candidato"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhum
# contador/hit/miss/reclaim medido e alegado nesta lane.
METRICAS = ["dentries_total_candidata", "dentries_nao_usadas_candidata",
            "limite_dentry_candidato", "inodes_total_candidata",
            "inodes_nao_usados_candidata", "hits_dentry_candidata",
            "misses_dentry_candidata"]
OPERACAO_CELULAS = ["lookup_candidato", "d_alloc_candidato",
                    "d_add_candidato", "dput_candidato",
                    "shrink_dcache_candidato",
                    "drop_caches_candidato",
                    "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca de cache no rodin"),
    ("s2", "campo dentry-state listado nao prova contador nem hit medido"),
    ("s3", "cache desenhado nao prova hit, miss, entradas ou tamanho reais"),
    ("s4", "operacao desenhada nao prova lookup executado nem sucesso"),
    ("s5", "config candidata nao prova valor compilado nem simbolo presente"),
    ("s6", "cache de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "hit inventado vira desempenho de lookup falso tratado como real"),
    ("r2", "entradas chutadas dimensionam cache sem fonte primaria"),
    ("r3", "shrinker assumido mascara pressao de memoria e reclaim real"),
    ("r4", "dentry negativo assumido promete semantica nao provada"),
    ("r5", "ausencia assumida de cache fecha investigacao que nem abriu"),
    ("r6", "cache de outro aparelho tratado como leitura do rodin"),
]
