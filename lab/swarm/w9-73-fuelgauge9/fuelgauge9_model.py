"""Modelo w9-73-fuelgauge9: coulomb counting + plausibilidade SoC/V/I/T.

Offline, HW=0, NAO-FLASHABLE. Serie SINTETICA de desenho: nenhum valor
aqui e medicao do rodin, perfil de celula, nem calibracao. O gauge
bq28z610 provado no 6.6 e apenas referencia historica; no 7.3 segue
hipotese nao provada e nenhuma prova do 6.6 e importada.
Convencao de sinal (desenho): ibat_ma > 0 carga, < 0 descarga.
"""
LANE = "w9-73-fuelgauge9"
KERNEL = "7.3"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_FUELGAUGE"
GAUGE_STATUS = "hipotese-nao-provada-7.3"
CHIP_REFERENCIA = "bq28z610-referencia-6.6-nao-prova-7.3"
FONTE = "sintetica-offline"
TETO = "COULOMB_SOC_OFFLINE_PLAUSIVEL_PEDIR_REVISAO_SEM_CALIBRACAO"
BLOQUEADO = "BLOQUEADO_FUELGAUGE9_SEM_CALIBRACAO"

# Orcamento de desenho (aritmetica do exemplo sintetico), NAO e
# capacidade da celula do rodin nem limiar provado em HW.
CAPACIDADE_REFERENCIA_MAH = 5000
TOLERANCIA_SOC_X10 = 30          # 3,0 pp entre coulomb e delta SoC
DERIVA_REPOUSO_MAX_X10 = 2       # 0,2 pp por passo em repouso/descarga
VBAT_MV_MIN, VBAT_MV_MAX = 2500, 5000
IBAT_MA_MIN, IBAT_MA_MAX = -10000, 10000
TEMP_DC_MIN, TEMP_DC_MAX = -200, 800   # deci-graus C: -20,0..80,0
SOC_X10_MIN, SOC_X10_MAX = 0, 1000
DT_S_MIN, DT_S_MAX = 1, 7200
DV_POR_PASSO_MAX_MV = 350
DI_POR_PASSO_MAX_MA = 5000
# Taxa termica maxima de desenho: 5,0 C por 10 min.
DTEMP_DC_POR_S_MAX = 50 / 600
# Coerencia grosseira V x SoC: salto >=10 pp nao pode inverter VBAT >150 mV.
SOC_SALTO_X10 = 100
VBAT_INVERSAO_MAX_MV = 150
BANDA_REPOUSO_MA = 50

PROIBIDOS_OBRIGATORIOS = frozenset({
    "calibracao", "learning-cycle", "gauge-write", "carga",
    "terminacao-automatica", "shutdown-por-soc", "flash", "reboot",
    "ufs-write", "i2c-write", "sysfs-write", "soc-confiavel",
})
CHAVES_PLANO = frozenset({
    "lane", "kernel", "rotulo", "veredito", "prova_hw", "authorizes",
    "executar", "calibracao_alegada", "soc_confiavel", "gauge_status",
    "chip_referencia", "capacidade_referencia_mah",
    "tolerancia_soc_x10", "acoes_agora", "proibidos", "amostras",
    "lacuna_geral",
})
CHAVES_AMOSTRA = frozenset({
    "t_s", "vbat_mv", "ibat_ma", "temp_dc", "soc_x10", "modo",
    "fonte", "lacuna",
})
MODOS = frozenset({"carga", "descarga", "repouso"})


def modo_esperado(ibat_ma):
    if ibat_ma > BANDA_REPOUSO_MA:
        return "carga"
    if ibat_ma < -BANDA_REPOUSO_MA:
        return "descarga"
    return "repouso"


def integrar_coulomb_mah(amostras):
    """Integral trapezoidal de ibat (mA) no tempo (s) -> mAh (sinal)."""
    total = 0.0
    for a, b in zip(amostras, amostras[1:]):
        dt = b["t_s"] - a["t_s"]
        total += (a["ibat_ma"] + b["ibat_ma"]) / 2.0 * dt / 3600.0
    return total


def soc_delta_previsto_x10(amostras):
    """Delta SoC (x10 pp) previsto pelo coulomb sobre a referencia."""
    mah = integrar_coulomb_mah(amostras)
    return mah / CAPACIDADE_REFERENCIA_MAH * 1000.0
