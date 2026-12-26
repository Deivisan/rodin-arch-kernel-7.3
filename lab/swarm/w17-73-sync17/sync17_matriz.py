"""Matriz canonica w17-73-sync17: desenho de presenca sync/fsync (BLOCKED).

Sync aqui e vocabulario de perguntas, nao medicao de durabilidade:
superficie/config/alvo listado nao prova presenca no rodin/MT6899, e
nenhum sync e alegado -- sem fd, caminho, filesystem, modo de
durabilidade, resultado, latencia ou paginas sujas afirmados. Toda
celula de presenca/valor fica null; medido/executado ficam
"NAO-ALEGADO" (nem true nem false: offline, nenhum dos dois tem fonte).

Eixo: presenca do subsistema sync/fsync em si (superficies de
writeback, config candidata, alvos candidatos, metricas e operacoes)
antes de qualquer sync, fsync, fdatasync ou escrita. Nao julga UFS,
filesystem, pagecache nem writeback de outras lanes.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum sync "
                "alegado")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_sys_vm_dirty", "/proc/sys/vm/dirty_* candidato"),
    ("proc_meminfo_dirty", "campos Dirty/Writeback candidatos em /proc/meminfo"),
    ("proc_mounts", "/proc/mounts candidato"),
    ("proc_filesystems", "/proc/filesystems candidato"),
    ("proc_config", "/proc/config.gz"),
    ("dmesg_sync", "linha de sync/writeback candidata no log do kernel"),
    ("simbolos_sync", "simbolos sync/fsync candidatos no kernel"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_writeback_candidato",
                  "config_fsync_candidato",
                  "config_sync_file_range_candidato",
                  "config_block_writeback_candidato",
                  "config_debug_writeback_candidato",
                  "evidencia_ref"]
# Alvos como perguntas de presenca apenas: sem fd, sem caminho, sem
# filesystem, sem modo de durabilidade e sem resultado alegados.
ALVOS = ["alvo_arquivo_regular_candidato", "alvo_diretorio_candidato",
         "alvo_filesystem_candidato", "alvo_bloco_candidato",
         "alvo_ufs_candidato", "alvo_memoria_candidato"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhuma
# latencia/contagem de paginas sujas medida e alegada nesta lane.
METRICAS = ["paginas_sujas", "paginas_writeback",
            "latencia_fsync", "latencia_sync",
            "bytes_sujos", "erros_writeback", "durabilidade_observada"]
OPERACAO_CELULAS = ["sync", "fsync", "fdatasync",
                    "syncfs_candidato",
                    "sync_file_range_candidato",
                    "msync_candidato", "writeback_candidato",
                    "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca de sync no rodin"),
    ("s2", "campo dirty listado nao prova paginas sujas medidas"),
    ("s3", "alvo desenhado nao prova fd, filesystem ou durabilidade reais"),
    ("s4", "operacao desenhada nao prova sync executado nem sucesso"),
    ("s5", "config candidata nao prova valor compilado nem simbolo presente"),
    ("s6", "sync de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "fsync inventado vira durabilidade falsa tratada como gravada"),
    ("r2", "latencia chutada dimensiona timeout sem fonte primaria"),
    ("r3", "writeback assumido mascara perda de dados em queda de energia"),
    ("r4", "modo de durabilidade assumido promete garantia nao provada"),
    ("r5", "ausencia assumida de sync fecha investigacao que nem abriu"),
    ("r6", "sync de outro aparelho tratado como leitura do rodin"),
]
