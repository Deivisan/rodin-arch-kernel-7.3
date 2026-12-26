"""Matriz canonica w17-73-lease17: desenho de presenca lease (BLOCKED).

Lease (arrendamento de arquivo via fcntl) aqui e vocabulario de
perguntas, nao medicao: superficie/config/lease listado nao prova
presenca no rodin/MT6899, e nenhum lease e alegado -- sem titular,
pid, fd, tipo (leitura/escrita), prazo, sinal ou quebra afirmados.
Toda celula de presenca/valor fica null; medido/executado ficam
"NAO-ALEGADO" (nem true nem false: offline, nenhum dos dois tem fonte).

Eixo: presenca do subsistema lease em si (superficies, config
candidata, leases candidatos, metricas e operacoes) antes de qualquer
aquisicao, quebra ou liberacao. Nao julga flock, POSIX lock, OFD lock,
inotify/fanotify nem dnotify de outras lanes.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum lease "
                "alegado")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_sys_fs_lease_break_time", "/proc/sys/fs/lease-break-time"),
    ("proc_locks_lease", "linha lease candidata em /proc/locks"),
    ("proc_fdinfo_lease", "campo lease candidato em /proc/<pid>/fdinfo"),
    ("proc_config", "/proc/config.gz"),
    ("dmesg_lease", "linha de lease no log do kernel"),
    ("simbolos_lease", "simbolos fcntl lease candidatos no kernel"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_suporte_lease_candidato",
                  "config_lease_escrita_candidato",
                  "config_lease_sinal_candidato",
                  "config_debug_lease_candidato",
                  "config_file_locking_candidato",
                  "evidencia_ref"]
# Leases como perguntas de presenca apenas: sem titular/pid, sem fd,
# sem tipo, sem prazo, sem sinal e sem estado de quebra alegados.
LEASES = ["lease_leitura_candidato", "lease_escrita_candidato",
          "lease_sinal_candidato", "lease_quebra_candidato",
          "lease_expiracao_candidato", "lease_liberacao_candidato"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhuma
# contagem/prazo/quebra medida e alegada nesta lane.
METRICAS = ["leases_ativos", "tempo_quebra", "quebras_notificadas",
            "expiracoes", "falhas_aquisicao", "liberacoes",
            "sinais_entregues"]
OPERACAO_CELULAS = ["fcntl_f_setlease_candidato",
                    "fcntl_f_getlease_candidato",
                    "fcntl_f_setsig_candidato",
                    "quebrar_lease_candidato",
                    "liberar_lease_candidato",
                    "aguardar_quebra_candidato",
                    "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca de lease no rodin"),
    ("s2", "campo lease-break-time listado nao prova prazo medido"),
    ("s3", "lease desenhado nao prova titular, tipo ou prazo reais"),
    ("s4", "operacao desenhada nao prova lease adquirido nem sucesso"),
    ("s5", "config candidata nao prova valor compilado nem simbolo presente"),
    ("s6", "lease de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "titular inventado vira lease falso tratado como vigente"),
    ("r2", "prazo chutado promete janela de quebra sem fonte primaria"),
    ("r3", "tipo assumido mascara conflito leitura/escrita nao provado"),
    ("r4", "sinal assumido promete notificacao de quebra nao provada"),
    ("r5", "ausencia assumida de lease fecha investigacao que nem abriu"),
    ("r6", "lease de outro aparelho tratado como leitura do rodin"),
]
