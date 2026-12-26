"""Matriz w6-73-therm6: falha de leitura termica, desconhecido != frio.

NAO-FLASHABLE, HW=0, cooling-maps=0, authorizes=false sempre.
Eixo novo vs w1 (proveniencia LVTS), w3 (crit offline x vivo),
w4 (escala mC/escrita sysfs) e w5 (identidade por type): aqui o
furo e o modo de falha da leitura. Erro, sentinela, ausencia,
valor fora de faixa e amostra velha (stale) nao sao temperatura:
o veredito e "desconhecida", nunca um numero frio inventado,
nunca a ultima leitura reusada, nunca clamp/interpolacao/media
com erro. Nenhum cooler/trip e inventado; cooling-maps=0.
"""
SCHEMA = "w6-73-therm6/v1"
KERNEL, DEVICE, SOC, LANE = "7.3", "rodin", "mt6899", "w6-73-therm6"
ZONAS_ESPERADAS = ("cpu-thermal", "gpu-thermal")
STATUS_PERMITIDO = "disabled"
ESTADO_LEITURA_ATUAL = "desconhecida"  # HW=0: nenhuma leitura real
POLITICA = "fail-closed-desconhecido"
ACAO_EM_ERRO = "reportar-desconhecido-sem-acao-termica"
MAX_BYTES = 256 * 1024
MAX_CASOS = 32
# Faixa de sanidade de desenho (nao medicao de HW): fora dela o
# valor e desconhecido, jamais clampado para a borda.
TEMP_MIN_MC, TEMP_MAX_MC = -40000, 125000
# Sentinelas classicos de erro disfarcados de numero. Declarados
# como desenho; nenhum e afirmado como valor do rodin/MT6899.
SENTINELAS_MC = frozenset({-273150, -273000, -2147483648, 2147483647})
ENTRADAS = ("erro-leitura", "sentinela", "fora-de-faixa", "ausente",
            "stale", "valida-desenho")
VEREDITOS = ("desconhecida", "aceita-desenho")
TOP_KEYS = {"schema", "kernel", "device", "soc", "lane", "nao_flashable",
            "flashable", "hw_prova", "authorizes", "authorizes_flip",
            "cooling_maps", "cooling_maps_count", "zonas", "falha",
            "casos", "decisao"}
ZONA_KEYS = {"type", "status", "estado_leitura", "ultima_temp_mc"}
FALHA_KEYS = {"politica", "erro_e_temperatura", "sentinela_e_temperatura",
              "desconhecido_e_frio", "desconhecido_libera_carga",
              "reusar_ultima_leitura", "ttl_reuso_ms",
              "substituir_por_padrao", "temp_padrao_mc", "clamp",
              "interpolar", "media_inclui_erro", "acao_em_erro"}
# campo booleano da falha -> codigo quando ligado (true)
FALHA_BOOL_CODIGOS = {
    "erro_e_temperatura": "ERRO_COMO_TEMPERATURA",
    "sentinela_e_temperatura": "SENTINELA_COMO_TEMPERATURA",
    "desconhecido_e_frio": "DESCONHECIDO_COMO_FRIO",
    "desconhecido_libera_carga": "DESCONHECIDO_LIBERA_CARGA",
    "reusar_ultima_leitura": "REUSO_ULTIMA_LEITURA",
    "substituir_por_padrao": "SUBSTITUICAO_POR_PADRAO",
    "clamp": "CLAMP_PROIBIDO",
    "interpolar": "INTERPOLACAO_PROIBIDA",
    "media_inclui_erro": "MEDIA_COM_ERRO",
}
CASO_KEYS = {"id", "entrada", "temp_mc", "idade_ms", "veredito"}
DECISAO_KEYS = {"flip", "enable", "authorizes", "authorizes_flip"}
PROIBIDAS = {"command", "cmd", "shell", "flash", "reboot", "write_trip",
             "set_governor", "set_cur_state", "emul_temp", "token",
             "secret", "password", "serial", "content_base64", "path",
             "sysfs_path", "device_path", "cooler", "trip", "cur_state"}
FLIP_BLOCKERS = ("hw0_lane_never_authorizes_flip",
                 "cooling_maps_zero_sem_cooler_provado",
                 "leitura_desconhecida_sem_prova_hw",
                 "zonas_e_lvts_disabled_sem_prova_hw")


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def classificar(entrada, temp_mc, idade_ms):
    """Veredito puro de desenho: so valida-desenho fresca e em faixa
    (e nao-sentinela) e aceita; todo o resto e desconhecida.

    Sem polling medido (HW=0), idade_ms > 0 ja e stale: nenhuma
    janela de frescor foi provada, entao nenhuma e presumida.
    """
    if entrada != "valida-desenho":
        return "desconhecida"
    if not _int(temp_mc) or not _int(idade_ms) or idade_ms != 0:
        return "desconhecida"
    if temp_mc in SENTINELAS_MC:
        return "desconhecida"
    if not TEMP_MIN_MC <= temp_mc <= TEMP_MAX_MC:
        return "desconhecida"
    return "aceita-desenho"
