"""overlay13_slots — registro canonico dos slots de desenho dtbo (w13).

Eixo da lane: o *desenho* do dtbo antes de qualquer extracao. Cada
slot de desenho existe no registro, mas o valor e obrigatoriamente
null (null honesto): sem extracao vendor, sem dump de particao, sem
datasheet e com HW=0, qualquer numero/nome plausivel seria invencao.
O que o desenho pode afirmar hoje e apenas *por que* cada slot esta
null, *que evidencia* falta e *o que desbloqueia* — enums fechados
por slot, sem texto livre onde uma afirmacao inventada se esconda.
"""

# slot -> (motivos, evidencias, desbloqueios, padrao)
# padrao = (motivo, evidencia_faltante, desbloqueio) da matriz canonica.
REGISTRO = {
    "base_dtb_arquivo": (
        {"sem_extracao_vendor", "sem_base_confirmada"},
        {"extracao_dtbo_vendor", "base_dtb_confirmada"},
        {"obter_extracao_vendor", "confirmar_base_dtb"},
        ("sem_base_confirmada", "base_dtb_confirmada", "confirmar_base_dtb"),
    ),
    "base_dtb_sha256": (
        {"sem_extracao_vendor", "sem_base_confirmada"},
        {"extracao_dtbo_vendor", "base_dtb_confirmada"},
        {"obter_extracao_vendor", "confirmar_base_dtb"},
        ("sem_base_confirmada", "base_dtb_confirmada", "confirmar_base_dtb"),
    ),
    "compatible_base": (
        {"sem_extracao_vendor", "sem_base_confirmada"},
        {"extracao_dtbo_vendor", "base_dtb_confirmada"},
        {"obter_extracao_vendor", "confirmar_base_dtb"},
        ("sem_extracao_vendor", "extracao_dtbo_vendor", "obter_extracao_vendor"),
    ),
    "particao_dtbo_tamanho_bytes": (
        {"sem_acesso_particao", "sem_datasheet"},
        {"dump_particao_dtbo", "datasheet_mt6899"},
        {"obter_dump_particao", "obter_datasheet"},
        ("sem_acesso_particao", "dump_particao_dtbo", "obter_dump_particao"),
    ),
    "particao_dtbo_alinhamento_bytes": (
        {"sem_acesso_particao", "sem_datasheet"},
        {"dump_particao_dtbo", "datasheet_mt6899"},
        {"obter_dump_particao", "obter_datasheet"},
        ("sem_datasheet", "datasheet_mt6899", "obter_datasheet"),
    ),
    "quantidade_overlays": (
        {"sem_extracao_vendor", "sem_acesso_particao"},
        {"extracao_dtbo_vendor", "dump_particao_dtbo"},
        {"obter_extracao_vendor", "obter_dump_particao"},
        ("sem_extracao_vendor", "extracao_dtbo_vendor", "obter_extracao_vendor"),
    ),
    "alvos_fragmentos": (
        {"sem_extracao_vendor", "sem_base_confirmada"},
        {"extracao_dtbo_vendor", "base_dtb_confirmada"},
        {"obter_extracao_vendor", "confirmar_base_dtb"},
        ("sem_extracao_vendor", "extracao_dtbo_vendor", "obter_extracao_vendor"),
    ),
    "simbolos_fixups": (
        {"sem_extracao_vendor", "sem_base_confirmada"},
        {"extracao_dtbo_vendor", "inventario_simbolos_base"},
        {"obter_extracao_vendor", "inventariar_simbolos"},
        ("sem_base_confirmada", "inventario_simbolos_base", "inventariar_simbolos"),
    ),
    "ordem_aplicacao": (
        {"sem_extracao_vendor", "sem_decisao_ordem"},
        {"extracao_dtbo_vendor", "decisao_registrada"},
        {"obter_extracao_vendor", "registrar_decisao"},
        ("sem_decisao_ordem", "decisao_registrada", "registrar_decisao"),
    ),
    "estrategia_rollback": (
        {"sem_decisao_ordem", "sem_hw73"},
        {"decisao_registrada", "medicao_hw73"},
        {"registrar_decisao", "executar_hw73_autorizado"},
        ("sem_decisao_ordem", "decisao_registrada", "registrar_decisao"),
    ),
    "criterio_aceite_hw": (
        {"sem_hw73"},
        {"medicao_hw73"},
        {"executar_hw73_autorizado"},
        ("sem_hw73", "medicao_hw73", "executar_hw73_autorizado"),
    ),
    "fonte_extracao": (
        {"sem_extracao_vendor", "sem_acesso_particao"},
        {"extracao_dtbo_vendor", "dump_particao_dtbo"},
        {"obter_extracao_vendor", "obter_dump_particao"},
        ("sem_acesso_particao", "dump_particao_dtbo", "obter_dump_particao"),
    ),
}

SLOTS = tuple(REGISTRO.keys())

# Valores que fingem ser null mas nao sao: placeholder nao e null honesto.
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
