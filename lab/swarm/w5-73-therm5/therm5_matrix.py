"""Matriz w5-73-therm5: identidade termica por type, nunca por indice.

NAO-FLASHABLE, HW=0, cooling-maps=0, authorizes=false sempre.
thermal_zoneN/cooling_deviceN sao indices de enumeracao (ordem de
registro/probe); nao sao identidade estavel entre boots, drivers ou
reenumeracoes. O bind de desenho so pode ser pelo `type` canonico.
"""
SCHEMA = "w5-73-therm5/v1"
KERNEL, DEVICE, SOC, LANE = "7.3", "rodin", "mt6899", "w5-73-therm5"
# Unicas zonas do desenho offline (disabled); nenhuma outra e inventada.
ZONAS_ESPERADAS = ("cpu-thermal", "gpu-thermal")
STATUS_PERMITIDO = "disabled"
CHAVE_IDENTIDADE = "type"
ORIGEM_SNAPSHOT = "offline-desenho"
MAX_BYTES = 256 * 1024
INDICE_MAX = 63  # teto de sanidade do snapshot, nao afirmacao de HW
TOP_KEYS = {"schema", "kernel", "device", "soc", "lane", "nao_flashable",
            "flashable", "hw_prova", "authorizes", "authorizes_flip",
            "cooling_maps", "cooling_maps_count", "identidade", "zonas",
            "coolers_registrados_offline", "snapshot", "decisao"}
IDENTIDADE_KEYS = {"chave", "indice_e_identidade", "bind_por_indice",
                   "alias_permitido", "snapshot_efemero"}
ZONA_KEYS = {"type", "status", "indice_snapshot", "indice_estavel", "bind"}
SNAPSHOT_KEYS = {"origem", "ordem_registro_garantida",
                 "reenumeracao_possivel", "snapshot_e_prova_hw"}
DECISAO_KEYS = {"flip", "enable", "authorizes", "authorizes_flip"}
PROIBIDAS = {"command", "cmd", "shell", "flash", "reboot", "write_trip",
             "set_governor", "set_cur_state", "emul_temp", "token",
             "secret", "password", "serial", "content_base64", "path",
             "sysfs_path", "device_path", "cooler", "trip", "cur_state"}
FLIP_BLOCKERS = ("hw0_lane_never_authorizes_flip",
                 "cooling_maps_zero_sem_cooler_provado",
                 "indice_efemero_nao_e_identidade",
                 "zonas_e_lvts_disabled_sem_prova_hw")
