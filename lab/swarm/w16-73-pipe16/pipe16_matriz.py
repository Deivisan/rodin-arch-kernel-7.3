"""Matriz canonica w16-73-pipe16: desenho de presenca pipe (BLOCKED).

Pipe aqui e vocabulario de perguntas, nao medicao de canal: superficie/
config/canal listado nao prova presenca no rodin/MT6899, e nenhum fd e
alegado -- sem fd de leitura, fd de escrita, capacidade, tamanho de
buffer ou modo afirmados. Toda celula de presenca/valor fica null;
medido/executado ficam "NAO-ALEGADO" (nem true nem false: offline,
nenhum dos dois tem fonte).

Eixo: presenca do subsistema pipe em si (superficies, config candidata,
canais candidatos, metricas e operacoes) antes de qualquer criacao,
abertura ou dimensionamento de canal. Nao julga socket, binder, fila de
mensagens nem IPC de outras lanes.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum fd "
                "pipe alegado")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_sys_fs_pipe_max_size", "/proc/sys/fs/pipe-max-size"),
    ("proc_sys_fs_pipe_user_pages",
     "/proc/sys/fs/pipe-user-pages-soft e pipe-user-pages-hard"),
    ("proc_fd_pipe", "entrada pipe:[...] candidata em /proc/<pid>/fd"),
    ("proc_config", "/proc/config.gz"),
    ("dmesg_pipe", "linha de pipe no log do kernel"),
    ("simbolos_pipe", "simbolos pipe/pipe2 candidatos no kernel"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_suporte_pipe_candidato",
                  "config_pipe_packet_candidato",
                  "config_user_ns_pipe_candidato",
                  "config_debug_pipe_candidato",
                  "config_splice_candidato",
                  "evidencia_ref"]
# Canais como perguntas de presenca apenas: sem fd de leitura, sem fd
# de escrita, sem capacidade, sem buffer e sem modo alegados.
CANAIS = ["canal_pipe_anonimo", "canal_pipe2_candidato",
          "canal_fifo_nomeado_candidato", "canal_packet_candidato",
          "canal_cloexec_candidato", "canal_nonblock_candidato"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhuma
# capacidade/limite/contagem medida e alegada nesta lane.
METRICAS = ["capacidade_padrao", "pipe_max_size",
            "paginas_usuario_soft", "paginas_usuario_hard",
            "buffers_ativos", "falhas_criacao", "bytes_em_transito"]
OPERACAO_CELULAS = ["pipe", "pipe2", "mkfifo_candidato",
                    "fcntl_f_setpipe_sz_candidato",
                    "fcntl_f_getpipe_sz_candidato",
                    "splice_candidato", "tee_candidato",
                    "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca de pipe no rodin"),
    ("s2", "campo pipe-max-size listado nao prova capacidade medida"),
    ("s3", "canal desenhado nao prova fd, capacidade ou modo reais"),
    ("s4", "operacao desenhada nao prova pipe criado nem sucesso"),
    ("s5", "config candidata nao prova valor compilado nem simbolo presente"),
    ("s6", "pipe de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "fd inventado vira canal falso tratado como aberto"),
    ("r2", "capacidade chutada dimensiona buffer sem fonte primaria"),
    ("r3", "limite assumido mascara bloqueio e falha de escrita"),
    ("r4", "modo packet assumido promete semantica nao provada"),
    ("r5", "ausencia assumida de pipe fecha investigacao que nem abriu"),
    ("r6", "pipe de outro aparelho tratado como leitura do rodin"),
]
