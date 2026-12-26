"""Matriz w10-73-hwmon10: desenho hwmon, nenhum cooler inventado.

NAO-FLASHABLE, HW=0, cooling-maps=0 travado, authorizes=false
sempre. Eixo novo vs therm w1 (proveniencia LVTS), w3 (crit
offline x vivo), w4 (escala mC/escrita thermal), w5 (identidade
thermal por type) e w6 (falha de leitura): aqui o objeto e a
superficie hwmon em desenho -- nome proposto nao e registro nem
unico, hwmonN/label nao sao identidade, canal e 1-based
(temp1/temp2, nunca temp0), unidade depende do tipo do canal
(temp mC, in mV, curr mA, power uW, fan RPM, pwm 0-255 sem
unidade), alarm/fault/crit sem registro sao null (0 fingiria
"sem alarme"/crit adotado) e a escrita hwmon (offset/type/pwm/
pwm_enable/fan_target/update_interval) fica fechada. Nenhum
dispositivo hwmon registrado, nenhum canal fan/pwm, nenhum
cooler: cooling-maps=0. Faixas sao sanidade de desenho
declarada, nao medicao nem afirmacao sobre o MT6899/rodin.
"""
SCHEMA = "w10-73-hwmon10/v1"
KERNEL, DEVICE, SOC, LANE = "7.3", "rodin", "mt6899", "w10-73-hwmon10"
NOME_PROPOSTO = "rodin_lvts_desenho"
ESTADO_CANAL = "desenho-nao-registrado"
# canal -> label de desenho; 1-based, sem temp0, sem gap inventado
CANAIS_ESPERADOS = {"temp1": "cpu-desenho", "temp2": "gpu-desenho"}
MAX_BYTES = 256 * 1024
MAX_CASOS = 32
# tipo -> (unidade declarada exata, min, max, limiar suspeito)
# suspeito: 0 < valor < limiar le como unidade maior disfarcada
# (45 "mC" e Celsius, 3 "mV" e Volt, 5 "uW" e Watt). curr nao
# tem limiar: corrente pequena em mA e plausivel em desenho.
UNIDADES = {
    "temp": ("millicelsius", -40000, 125000, 1000),
    "in": ("millivolt", 0, 20000, 100),
    "curr": ("milliampere", -20000, 20000, 0),
    "power": ("microwatt", 0, 50000000, 1000),
    "fan": ("rpm", 0, 30000, 0),
    "pwm": ("dimensionless-0-255", 0, 255, 0),
}
VEREDITOS = ("coerente-desenho", "incoerente")
CASOS_ESPERADOS = frozenset({
    "temp-mc-coerente", "temp-celsius-suspeita", "temp-fora-de-faixa",
    "pwm-limite", "pwm-acima", "pwm-negativo",
    "fan-rpm-coerente", "fan-negativa",
    "in-mv-coerente", "in-volt-suspeita",
    "power-uw-coerente", "power-watt-suspeita",
    "curr-ma-coerente", "curr-fora-de-faixa",
})
TOP_KEYS = {"schema", "kernel", "device", "soc", "lane", "nao_flashable",
            "flashable", "hw_prova", "authorizes", "authorizes_flip",
            "cooling_maps", "cooling_maps_count", "hwmon", "canais",
            "casos_unidade", "escrita", "cooler", "decisao"}
HWMON_KEYS = {"registrados", "registrados_count", "nome_proposto",
              "nome_e_registro", "nome_e_unico", "bind_por_indice",
              "bind_por_label", "label_e_identidade",
              "indice_e_identidade"}
CANAL_KEYS = {"canal", "tipo", "unidade", "escala", "label", "estado",
              "leitura_mc", "crit_mc", "max_mc", "alarm", "fault",
              "offset_mc"}
# campo do canal que tem de ser null sem registro -> codigo
CANAL_NULL_CODIGOS = {
    "leitura_mc": "LEITURA_SEM_REGISTRO",
    "crit_mc": "CRIT_HWMON_ADOTADO_SEM_PROVA",
    "max_mc": "MAX_HWMON_SEM_PROVA",
    "alarm": "ALARM_SEM_REGISTRO",
    "fault": "FAULT_SEM_REGISTRO",
    "offset_mc": "ESCRITA_HWMON_SEM_AUTORIZACAO",
}
CASO_KEYS = {"id", "tipo", "valor", "unidade_declarada", "veredito"}
ESCRITA_KEYS = {"temp_offset_mc", "temp_type", "pwm", "pwm_enable",
                "fan_target", "update_interval_ms", "escrita_autorizada"}
COOLER_KEYS = {"fan_canais", "pwm_canais", "cooler_registrado",
               "cooling_device"}
DECISAO_KEYS = {"flip", "enable", "authorizes", "authorizes_flip"}
PROIBIDAS = {"command", "cmd", "shell", "flash", "reboot", "write_trip",
             "set_governor", "set_cur_state", "emul_temp", "token",
             "secret", "password", "serial", "content_base64", "path",
             "sysfs_path", "device_path", "trip", "cur_state"}
FLIP_BLOCKERS = ("hw0_lane_never_authorizes_flip",
                 "cooling_maps_zero_nenhum_cooler_provado",
                 "hwmon_nao_registrado_sem_prova_hw",
                 "lvts_e_zonas_disabled_sem_prova_hw")


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def classificar_unidade(tipo, valor):
    """Coerencia de unidade de desenho, por tipo de canal hwmon.

    So int estrito em faixa e fora da zona suspeita de unidade
    maior disfarcada e "coerente-desenho". Coerente nao e canal,
    nao e cooler e nao autoriza nada: fan/pwm aqui sao casos
    abstratos de unidade, nao canais registrados.
    """
    spec = UNIDADES.get(tipo) if isinstance(tipo, str) else None
    if spec is None or not _int(valor):
        return "incoerente"
    _unidade, minimo, maximo, limiar = spec
    if not minimo <= valor <= maximo:
        return "incoerente"
    if limiar and 0 < valor < limiar:
        return "incoerente"
    return "coerente-desenho"
