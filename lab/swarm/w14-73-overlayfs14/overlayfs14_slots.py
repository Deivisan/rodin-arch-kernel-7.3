"""overlayfs14_slots — registro canonico do desenho overlayfs (w14).

Eixo: desenho rootfs RO (lower) + tmpfs (upper/work) via overlayfs,
antes de qualquer mount. Nenhum mount e alegado ou executado nesta
lane (HW=0): caminho, tamanho de tmpfs, opcao ou ponto de montagem
plausivel seria invencao. Valor obrigatoriamente null (null honesto);
o desenho afirma so motivo/evidencia/desbloqueio, enums fechados
por slot, sem texto livre onde afirmacao inventada se esconda.
Workdir tem de ficar no mesmo filesystem do upper (regra do
overlayfs) e lower RO nao recebe escrita: sao perguntas do desenho,
nao fatos medidos do rodin.
"""

REGISTRO = {
    "lower_rootfs_origem": (
        {"sem_decisao_rootfs", "sem_rootfs_confirmado"},
        {"decisao_registrada", "rootfs_ro_confirmado"},
        {"confirmar_rootfs_ro", "registrar_decisao"},
        ("sem_rootfs_confirmado", "rootfs_ro_confirmado", "confirmar_rootfs_ro"),
    ),
    "lower_rootfs_formato": (
        {"sem_decisao_rootfs", "sem_rootfs_confirmado"},
        {"decisao_registrada", "rootfs_ro_confirmado"},
        {"confirmar_rootfs_ro", "registrar_decisao"},
        ("sem_decisao_rootfs", "decisao_registrada", "registrar_decisao"),
    ),
    "lower_montagem_ro": (
        {"sem_hw73", "sem_rootfs_confirmado"},
        {"medicao_hw73", "rootfs_ro_confirmado"},
        {"confirmar_rootfs_ro", "executar_hw73_autorizado"},
        ("sem_rootfs_confirmado", "rootfs_ro_confirmado", "confirmar_rootfs_ro"),
    ),
    "upper_tmpfs_tamanho": (
        {"sem_decisao_tmpfs", "sem_medicao_ram"},
        {"decisao_registrada", "medicao_ram73"},
        {"medir_ram73", "registrar_decisao"},
        ("sem_decisao_tmpfs", "decisao_registrada", "registrar_decisao"),
    ),
    "upper_tmpfs_opcoes": (
        {"sem_decisao_tmpfs", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"executar_hw73_autorizado", "registrar_decisao"},
        ("sem_decisao_tmpfs", "decisao_registrada", "registrar_decisao"),
    ),
    "workdir_local": (
        {"sem_decisao_rootfs", "sem_decisao_tmpfs"},
        {"decisao_registrada"},
        {"registrar_decisao"},
        ("sem_decisao_tmpfs", "decisao_registrada", "registrar_decisao"),
    ),
    "merged_ponto_montagem": (
        {"sem_decisao_rootfs", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"executar_hw73_autorizado", "registrar_decisao"},
        ("sem_decisao_rootfs", "decisao_registrada", "registrar_decisao"),
    ),
    "opcoes_overlayfs": (
        {"sem_decisao_overlayfs", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"executar_hw73_autorizado", "registrar_decisao"},
        ("sem_decisao_overlayfs", "decisao_registrada", "registrar_decisao"),
    ),
    "modo_volatile": (
        {"sem_decisao_overlayfs", "sem_decisao_persistencia"},
        {"decisao_registrada"},
        {"registrar_decisao"},
        ("sem_decisao_persistencia", "decisao_registrada", "registrar_decisao"),
    ),
    "persistencia_upper": (
        {"sem_decisao_persistencia", "sem_decisao_tmpfs"},
        {"decisao_registrada"},
        {"registrar_decisao"},
        ("sem_decisao_persistencia", "decisao_registrada", "registrar_decisao"),
    ),
    "whiteout_opaque": (
        {"sem_decisao_overlayfs", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"executar_hw73_autorizado", "registrar_decisao"},
        ("sem_decisao_overlayfs", "decisao_registrada", "registrar_decisao"),
    ),
    "copy_up_politica": (
        {"sem_decisao_overlayfs", "sem_medicao_ram"},
        {"decisao_registrada", "medicao_ram73"},
        {"medir_ram73", "registrar_decisao"},
        ("sem_decisao_overlayfs", "decisao_registrada", "registrar_decisao"),
    ),
    "initramfs_integracao": (
        {"sem_decisao_rootfs", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"executar_hw73_autorizado", "registrar_decisao"},
        ("sem_decisao_rootfs", "decisao_registrada", "registrar_decisao"),
    ),
    "criterio_aceite_hw": (
        {"sem_hw73"},
        {"medicao_hw73"},
        {"executar_hw73_autorizado"},
        ("sem_hw73", "medicao_hw73", "executar_hw73_autorizado"),
    ),
}

SLOTS = tuple(REGISTRO.keys())

PLACEHOLDERS = ("", "tbd", "todo", "xxx", "?", "n/a", "null", "none", "false")


def slot_canonico(nome):
    motivo, evidencia, desbloqueio = REGISTRO[nome][3]
    return {
        "slot": nome,
        "valor": None,
        "motivo": motivo,
        "evidencia_faltante": evidencia,
        "desbloqueio": desbloqueio,
    }
