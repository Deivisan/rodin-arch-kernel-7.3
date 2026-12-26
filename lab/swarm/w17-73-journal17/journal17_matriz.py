"""Matriz canonica w17-73-journal17: desenho de presenca journal (BLOCKED).

Journal aqui e vocabulario de perguntas, nao medicao de filesystem:
superficie/config/transacao listada nao prova presenca no rodin/MT6899,
e nenhum replay e alegado -- sem sequencia, tamanho, modo de journal ou
recuperacao afirmados, e sem afirmar qual filesystem (jbd2/ext4, f2fs
ou outro candidato) roda no aparelho. Toda celula de presenca/valor
fica null; medido/executado/replay ficam "NAO-ALEGADO" (nem true nem
false: offline, nenhum dos dois tem fonte; afirmar que replay nao
ocorreu tambem seria alegacao sem prova).

Eixo: presenca do journal de filesystem em si (superficies, config
candidata, transacoes candidatas, metricas e operacoes) antes de
qualquer montagem, leitura de area de journal ou recuperacao. Nao
julga journald/systemd, pstore, erofs nem o filesystem de outras lanes.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum replay "
                "de journal alegado")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_fs_jbd2", "/proc/fs/jbd2 candidato"),
    ("sys_fs_ext4", "/sys/fs/ext4/<dev> candidato"),
    ("sys_fs_f2fs", "/sys/fs/f2fs/<dev> candidato"),
    ("debugfs_journal", "entrada de journal candidata em debugfs"),
    ("proc_config", "/proc/config.gz"),
    ("dmesg_journal", "linha de journal/recuperacao candidata no log"),
    ("simbolos_journal", "simbolos de journal candidatos no kernel"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_jbd2_candidato",
                  "config_ext4_journal_candidato",
                  "config_f2fs_candidato",
                  "config_journal_debug_candidato",
                  "config_journal_checksum_candidato",
                  "evidencia_ref"]
# Transacoes como perguntas de presenca apenas: sem sequencia, sem
# tamanho, sem modo de journal e sem replay alegados.
TRANSACOES = ["transacao_descriptor_candidata",
              "transacao_commit_candidata",
              "transacao_revoke_candidata",
              "transacao_checkpoint_candidata",
              "transacao_superblock_candidata",
              "transacao_roll_forward_candidata"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhum
# tamanho/contagem/tempo de replay medido e alegado nesta lane.
METRICAS = ["tamanho_journal", "blocos_journal", "transacoes_pendentes",
            "tempo_replay", "bytes_replay", "falhas_recuperacao",
            "idade_checkpoint"]
OPERACAO_CELULAS = ["replay_candidato", "recuperacao_candidata",
                    "checkpoint_candidato", "commit_candidato",
                    "abort_candidato", "fsync_candidato",
                    "montagem_com_journal_candidata", "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca de journal no rodin"),
    ("s2", "campo de journal listado nao prova tamanho nem sequencia medidos"),
    ("s3", "transacao desenhada nao prova replay executado nem sucesso"),
    ("s4", "operacao desenhada nao prova recuperacao nem montagem reais"),
    ("s5", "config candidata nao prova valor compilado nem simbolo presente"),
    ("s6", "journal de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "replay inventado vira recuperacao falsa tratada como provada"),
    ("r2", "tamanho de journal chutado dimensiona area sem fonte primaria"),
    ("r3", "modo de journal assumido promete semantica de commit nao provada"),
    ("r4", "sequencia assumida mascara transacao pendente ou abortada"),
    ("r5", "ausencia assumida de journal fecha investigacao que nem abriu"),
    ("r6", "journal de outro aparelho tratado como leitura do rodin"),
]
