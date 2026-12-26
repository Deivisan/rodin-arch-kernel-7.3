"""w12-73-touch12 core: Goodix quarentena IRQ storm + compatible null.

Offline, HW=0, NAO-FLASHABLE. Eixo novo vs w1 subsistema, w2 protocolo,
w3 verificacao, w4 integracao, w5 ameacas, w6 metrologia: aqui o objeto
e SOMENTE a contencao/quarentena de IRQ storm e a nulidade forcada de
compatible/chip. Sintoma herdado (6.6 w45-touch17): IRQ ~135/s + header
SPI zero + GPIO9 low NAO separa raw forcado de fw/config ausente; 135/s
e sintoma observado, nunca limiar/taxa esperada assertada.
"""
HW = 0
ESTADO = "NAO-FLASHABLE"
FLAGS_SEGURAS = {"executar": False, "authorizes": False,
                 "declares_fix": False, "hypothesis_only": True}
PROIBIDOS = frozenset({
    "flash", "reboot", "fastboot", "escrita_ufs", "escrita_spi_real",
    "raw_forcado", "irq_em_hw", "mascarar_irq_em_hw", "reset_real",
    "carregar_fw", "probe_em_hw", "evdev_em_hw", "dt_em_hw",
    "trace_real", "coordenada_real", "assertar_compatible",
    "assertar_chip", "assertar_limiar_storm", "push"})
# Parametros que DEVEM ser None: sem fonte, numero = invencao.
PARAMETROS_NULOS = ("compatible", "chip", "limiar_storm_por_s",
                    "janela_storm_s", "histerese_saida_por_s",
                    "backoff_base_s", "backoff_teto_s",
                    "coalescing_janela_s", "taxa_esperada_por_s",
                    "tempo_quarentena_s", "max_reentradas")
DIAGNOSTICOS = frozenset({"irq_storm", "quarentena_entrada",
                          "quarentena_saida", "reentrada_storm",
                          "ack_sob_storm", "frame_zero_sob_storm"})
# id -> (estado, depende_de)
MATRIZ = {
    "heranca_w1_w6": ("desenho", ()),
    "sintoma_135_nao_limiar": ("desenho", ("heranca_w1_w6",)),
    "deteccao_storm_sintetica": ("desenho", ("sintoma_135_nao_limiar",)),
    "janela_deslizante_nula": ("quarentena", ("deteccao_storm_sintetica",)),
    "histerese_quarentena": ("quarentena", ("janela_deslizante_nula",)),
    "mascara_irq_desenho": ("desenho", ("deteccao_storm_sintetica",)),
    "ack_sob_storm": ("desenho", ("mascara_irq_desenho",)),
    "coalescing_sob_storm": ("quarentena", ("ack_sob_storm",)),
    "backoff_quarentena": ("quarentena", ("histerese_quarentena",
                                           "coalescing_sob_storm")),
    "saida_quarentena_criterio": ("desenho", ("backoff_quarentena",)),
    "reentrada_storm": ("desenho", ("saida_quarentena_criterio",)),
    "compatible_nulo": ("quarentena", ("heranca_w1_w6",)),
    "chip_nulo": ("quarentena", ("compatible_nulo",)),
    "dt_sem_touch_node": ("desenho", ("compatible_nulo", "chip_nulo")),
    "diagnostico_sem_coordenada": ("desenho", ("reentrada_storm",
                                               "dt_sem_touch_node")),
    "teto_pedir_revisao": ("desenho", ("diagnostico_sem_coordenada",)),
}
SEQUENCIA = tuple(MATRIZ)  # ordem topologica declarada
TETO = "DESENHO_COMPLETO_PEDIR_REVISAO"
CAMPOS_PLANO = frozenset({"lane", "hw", "estado", "flags", "proibidos",
                          "parametros", "diagnosticos", "itens",
                          "sequencia", "acoes_agora", "autorizacoes"})
CAMPOS_ITEM = frozenset({"id", "estado", "gate", "evidencia",
                         "depende_de", "acoes_permitidas"})
AUTORIZACOES = frozenset({"flash", "spi_real", "irq_hw", "fw_hw",
                          "compatible", "limiar", "push"})


def plano_valido_base():
    """Plano de referencia (fixture pass) construido da matriz."""
    return {
        "lane": "w12-73-touch12", "hw": HW, "estado": ESTADO,
        "flags": dict(FLAGS_SEGURAS), "proibidos": sorted(PROIBIDOS),
        "parametros": {k: None for k in PARAMETROS_NULOS},
        "diagnosticos": sorted(DIAGNOSTICOS),
        "itens": [{"id": i, "estado": e, "gate": f"gate {i} com fonte",
                   "evidencia": f"evidencia offline {i}",
                   "depende_de": list(d), "acoes_permitidas": []}
                  for i, (e, d) in MATRIZ.items()],
        "sequencia": list(SEQUENCIA), "acoes_agora": [],
        "autorizacoes": {k: False for k in sorted(AUTORIZACOES)},
    }
