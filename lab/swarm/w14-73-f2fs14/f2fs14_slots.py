"""f2fs14_slots — registro canonico da lane w14-73-f2fs14.

Desenho (politica, nao medicao): o rootfs e EROFS read-only (lane
erofs9) e o upper do overlay e tmpfs volatil; F2FS nao e rootfs nem
upper. F2FS so aparece como candidato futuro a dados persistentes em
particao separada — nao adotado, nao montado, nao formatado, zero
escrita em UFS. Tudo que dependeria de particao/kernel/HW fica null
honesto com motivo/evidencia/desbloqueio compativeis por slot.
NAO-FLASHABLE, HW=0, authorizes=false.
"""

# Decisoes fixas de relacao com rootfs RO/erofs9. Qualquer desvio
# (F2FS como rootfs/upper, mount/format alegado, escrita) reprova.
DECISOES = {
    "rootfs_fs": "erofs",
    "rootfs_modo": "ro",
    "f2fs_como_rootfs": False,
    "overlay_upper": "tmpfs",
    "f2fs_como_overlay_upper": False,
    "f2fs_papel_candidato": "dados-persistentes-futuro",
    "f2fs_adotado_agora": False,
    "mount_alegado": False,
    "format_alegado": False,
    "writes_ufs": 0,
    "trim": False,
    "discard": False,
    "gc_em_ufs": False,
    "atualizacao_rootfs": "nova-imagem-fora-de-escopo",
}

PLACEHOLDERS = {"", "tbd", "todo", "?", "-", "n/a", "na", "desconhecido",
                "pendente", "a definir", "xxx"}

# slot -> (motivos, evidencias_faltantes, desbloqueios) compativeis.
REGISTRO = {
    "particao_alvo": (
        {"sem_acesso_particao", "sem_decisao_particao"},
        {"dump_tabela_particoes", "decisao_registrada"},
        {"obter_dump_particoes", "registrar_decisao"}),
    "tamanho_bytes": (
        {"sem_acesso_particao", "sem_decisao_tamanho"},
        {"dump_tabela_particoes", "decisao_registrada"},
        {"obter_dump_particoes", "registrar_decisao"}),
    "fs_atual_userdata": (
        {"sem_acesso_particao", "sem_extracao_vendor"},
        {"dump_tabela_particoes", "extracao_vendor"},
        {"obter_dump_particoes", "obter_extracao_vendor"}),
    "config_kernel_f2fs": (
        {"sem_build_73", "sem_defconfig_conferido"},
        {"build_73_autorizado", "defconfig_73"},
        {"executar_build_autorizado", "conferir_defconfig"}),
    "opcoes_criacao_fs": (
        {"sem_decisao_formato", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"registrar_decisao", "executar_hw73_autorizado"}),
    "opcoes_mount_futuras": (
        {"sem_decisao_mount", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"registrar_decisao", "executar_hw73_autorizado"}),
    "politica_gc": (
        {"sem_medicao_carga", "sem_hw73"},
        {"medicao_carga", "medicao_hw73"},
        {"medir_carga_autorizado", "executar_hw73_autorizado"}),
    "intervalo_checkpoint": (
        {"sem_medicao_carga", "sem_decisao_checkpoint"},
        {"medicao_carga", "decisao_registrada"},
        {"medir_carga_autorizado", "registrar_decisao"}),
    "compressao": (
        {"sem_medicao_carga", "sem_decisao_compressao"},
        {"medicao_carga", "decisao_registrada"},
        {"medir_carga_autorizado", "registrar_decisao"}),
    "fscrypt": (
        {"sem_decisao_criptografia", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"registrar_decisao", "executar_hw73_autorizado"}),
    "quota_projeto": (
        {"sem_decisao_quota", "sem_medicao_carga"},
        {"decisao_registrada", "medicao_carga"},
        {"registrar_decisao", "medir_carga_autorizado"}),
    "politica_trim_discard": (
        {"sem_medicao_ufs", "sem_decisao_trim"},
        {"medicao_ufs", "decisao_registrada"},
        {"medir_ufs_autorizado", "registrar_decisao"}),
    "estrategia_fsck": (
        {"sem_decisao_fsck", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"registrar_decisao", "executar_hw73_autorizado"}),
    "migracao_rollback": (
        {"sem_decisao_migracao", "sem_backup_definido"},
        {"decisao_registrada", "plano_backup"},
        {"registrar_decisao", "definir_plano_backup"}),
    "criterio_aceite_hw": (
        {"sem_hw73"},
        {"medicao_hw73"},
        {"executar_hw73_autorizado"}),
}

SLOTS = tuple(REGISTRO.keys())
