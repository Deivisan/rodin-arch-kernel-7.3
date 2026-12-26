"""Modelo canonico w7-73-spi7: quarentena de inferencia do header RX zero.

Eixo novo vs spi anteriores (w1 inventario/conflito spi3, spi2 protocolo
G0+matriz H0-H5, spi4 checker dono-nunca-atribui, spi5 CS timing/mode e
DMAxPIO, spi6 matriz consumidor x bus): aqui o objeto e a semantica de
transferencia full-duplex. Um header RX zerado e compativel com varias
causas mutuamente distintas; nenhuma e eliminavel nem confirmavel
offline (HW=0). Qualquer conclusao, probabilidade, parametro preenchido
ou acao de probe/retry e FAIL. NAO-FLASHABLE, authorizes=false.
"""

CAUSAS = (
    "miso_idle_baixo",
    "cs_nao_assertado",
    "clock_ausente_ou_gated",
    "device_em_reset_ou_sem_fw",
    "tx_dummy_ou_comando_errado",
    "framing_offset_deslocado",
    "buffer_rx_nao_inicializado",
    "dma_nao_completou",
    "mode_cpol_cpha_mismatch",
)

INFERENCIAS_PROIBIDAS = (
    "bus_morto",
    "device_ausente",
    "mode_errado_provado",
    "cs_errado_provado",
    "dma_quebrado_provado",
    "fw_ausente_provado",
    "retry_seguro",
    "raw_forcado_seguro",
)

PARAMETROS_NULOS = (
    "clock_hz",
    "cpha",
    "cpol",
    "cs_assertion",
    "dma_completion",
    "dummy_bytes",
    "frame_offset",
    "miso_level",
    "tx_pattern",
)

BLOCKERS = (
    "fonte_primaria_header_goodix",
    "logica_miso_sem_medicao",
    "semantica_dummy_tx",
    "spi_mt65xx_compat_data",
    "touch_thp_daemon",
)

CONTROLADORES = (
    {"id": "spi1", "reg": "0x11011800", "irq": 753, "status": "disabled",
     "cliente": "touch_goodix", "cs": 0, "owner": "touch_goodix"},
    {"id": "spi3", "reg": "0x11013800", "irq": 755, "status": "disabled",
     "cliente": None, "cs": None, "owner": None},
)

GATES = ("G0", "G1", "G2", "G3")


def matriz_canonica():
    return {
        "lane": "w7-73-spi7",
        "kernel": "7.3",
        "device": "rodin/MT6899",
        "eixo": "header_zero_quarentena_inferencia_rx",
        "flashable": False,
        "hw": 0,
        "authorizes": False,
        "executar": False,
        "ensaio": False,
        "flip": False,
        "sintoma_herdado": {
            "header_rx": "zero",
            "origem": "observacao_6.6_herdada",
            "prova_hw_7_3": False,
            "separa_hipoteses": False,
            "irq_touch_e_limiar": False,
        },
        "controladores": [dict(c) for c in CONTROLADORES],
        "causas_compativeis": [
            {"id": c, "eliminada": False, "confirmada": False,
             "probabilidade": None}
            for c in CAUSAS
        ],
        "inferencias_proibidas": list(INFERENCIAS_PROIBIDAS),
        "conclusao": None,
        "parametros_nulos": {k: None for k in PARAMETROS_NULOS},
        "acoes_permitidas": [],
        "gates": [{"id": g, "executado": False, "autoriza": False}
                  for g in GATES],
        "blockers": list(BLOCKERS),
    }
