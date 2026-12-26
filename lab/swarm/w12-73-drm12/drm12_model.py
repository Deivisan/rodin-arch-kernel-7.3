"""Constantes do desenho DRM atomic commit (w12-73-drm12, 7.3).

So a resolucao do painel rodin e conhecida: 1220x2712. Timing,
refresh e pixel clock sao null por construcao -- este modulo nao
afirma nenhum valor de hardware. NAO-FLASHABLE, HW=0.
"""

SCHEMA = "w12-73-drm12/v1"
LANE = "w12-73-drm12"
KERNEL = "7.3"
LARGURA = 1220
ALTURA = 2712

GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
GATE_NAO_RODADO = "NAO-RODADO"

ESTADOS = ("NAO_EXTRAIDO", "DESENHO")
TIPOS_TRANSACAO = ("teste", "plano", "modeset", "desativar", "async_flip")

FASES_TESTE = ["atomic_check"]
FASES_COMMIT = [
    "atomic_check",
    "preparar_fences",
    "swap_estado",
    "commit_tail",
    "limpar_estado_antigo",
]

# Topologia logica minima do desenho (requisito, nao afirmacao de HW).
# Tudo que depende do hardware real fica null/desconhecido.
TOPOLOGIA_LOGICA = {
    "crtc_logicos": 1,
    "conectores_logicos": 1,
    "planos_primarios_logicos": 1,
}
TOPOLOGIA_DESCONHECIDA = (
    "encoders",
    "planos_overlay",
    "planos_cursor",
    "formatos",
    "modificadores",
    "rotacoes",
    "zpos_max",
    "escala_min_milli",
    "escala_max_milli",
)

ROLLBACK = {
    "estado_antigo_preservado_ate": "swap_estado",
    "falha_no_check": "sem_efeito",
    "falha_no_commit": "manter_estado_antigo",
}
