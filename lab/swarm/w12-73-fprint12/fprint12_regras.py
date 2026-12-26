"""Constantes/política do desenho Goodix SPI+TEE (w12-73-fprint12).

Eixo novo vs w1 (descrição do sensor), w3 (sequenciamento) e w7
(sessão): aqui o objeto é o DESENHO de fronteiras/confiança entre
camadas (kernel SPI, HAL userspace, TA no TEE, serviço de política),
contrato ABI, gate de cadastro, atualização do TA, auditoria e
kill-switch. Faixas/tetos são política de sanidade do checker, não
dado do rodin. NAO-FLASHABLE, HW=0, authorizes=false.
"""

SCHEMA = "rodin.fprint12.desenho.v1"
LANE = "w12-73-fprint12"
KERNEL = "7.3"
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
GATE_OK = "NAO-RODADO"

TOP_KEYS = {
    "schema", "lane", "kernel", "verdict", "authorizes", "flashable",
    "hw_executado", "gates", "estado", "familia", "transporte",
    "camadas", "fronteiras", "cadastro_gate", "abi", "atualizacao_ta",
    "auditoria", "kill_switch", "dados_biometricos", "proveniencia",
}
# Campos de dado: todos null em NAO_EXTRAIDO, todos presentes em EXTRAIDO.
DATA_KEYS = (
    "familia", "transporte", "camadas", "fronteiras", "cadastro_gate",
    "abi", "atualizacao_ta", "auditoria", "kill_switch",
    "dados_biometricos", "proveniencia",
)

FAMILIA = "goodix"
TRANSPORTE = "spi"

# Matriz de confiança canônica: quem pode o quê. Exatamente uma camada
# acessa SPI (kernel), uma decide autenticação e guarda biometria (TA),
# uma fala com o TEE (HAL), uma gere o gate de cadastro (política).
# Ninguém expõe payload em claro fora da sua fronteira.
CAMADA_KEYS = {
    "acessa_spi", "acessa_tee", "decisao_autenticacao",
    "armazenamento_biometrico", "gerencia_gate_cadastro",
    "expoe_payload_claro",
}
MATRIZ_CAMADAS = {
    "kernel_spi": {
        "acessa_spi": True, "acessa_tee": False,
        "decisao_autenticacao": False, "armazenamento_biometrico": False,
        "gerencia_gate_cadastro": False, "expoe_payload_claro": False,
    },
    "userspace_hal": {
        "acessa_spi": False, "acessa_tee": True,
        "decisao_autenticacao": False, "armazenamento_biometrico": False,
        "gerencia_gate_cadastro": False, "expoe_payload_claro": False,
    },
    "tee_ta": {
        "acessa_spi": False, "acessa_tee": False,
        "decisao_autenticacao": True, "armazenamento_biometrico": True,
        "gerencia_gate_cadastro": False, "expoe_payload_claro": False,
    },
    "policy_service": {
        "acessa_spi": False, "acessa_tee": False,
        "decisao_autenticacao": False, "armazenamento_biometrico": False,
        "gerencia_gate_cadastro": True, "expoe_payload_claro": False,
    },
}

FRONTEIRA_KEYS = {"kernel_userspace", "userspace_tee", "spi_fisico"}
KU_KEYS = {"canal", "payload_claro", "valida_tamanho", "valida_origem",
           "max_payload_bytes"}
UT_KEYS = {"canal", "payload_claro", "autenticacao_mutua", "sessao_unica"}
SPI_KEYS = {"quadro_opaco", "payload_claro", "integridade"}
MAX_PAYLOAD_MIN, MAX_PAYLOAD_MAX = 16, 4096

# Cadastro: desenho apenas. Autorizado é sempre false nesta lane;
# cadastro real só com OK explícito do dono, que não foi dado.
CADASTRO_KEYS = {
    "desenho_apenas", "requer_ok_explicito", "autorizado",
    "ok_explicito_registrado", "presenca_fisica_requerida",
    "apagamento_requer_ok_explicito", "comando_na_abi",
    "timeout_ok_ms", "max_dedos",
}
TIMEOUT_OK_MIN, TIMEOUT_OK_MAX = 5000, 120000
MAX_DEDOS_MIN, MAX_DEDOS_MAX = 1, 10

ABI_KEYS = {"versao_major", "versao_minor", "compatibilidade",
            "quebra_requer_major", "timeout_operacao_ms", "comandos", "erros"}
# Superfície ABI sem comando de cadastro: o gate vive na política,
# nunca como comando direto chamável pela HAL.
COMANDOS_ABI = ["consultar_capacidades", "consultar_estado",
                "iniciar_autenticacao", "cancelar_operacao"]
ERROS_ABI = ["ok", "negado", "bloqueado", "timeout", "erro_hw",
             "erro_tee", "nao_autorizado"]
TIMEOUT_OP_MIN, TIMEOUT_OP_MAX = 500, 30000

TA_KEYS = {"assinatura_obrigatoria", "anti_rollback",
           "downgrade_permitido", "canal", "versao_ta",
           "versao_minima_segura"}
VERSAO_TA_MIN, VERSAO_TA_MAX = 1, 9999

AUDITORIA_KEYS = {"eventos", "registra_biometria", "registra_resultado",
                  "retencao_dias", "hash_encadeado"}
EVENTOS_AUDITORIA = ["autenticacao_resultado", "cadastro_gate_decisao",
                     "lockout", "atualizacao_ta", "kill_switch"]
RETENCAO_MIN, RETENCAO_MAX = 1, 90

KILL_KEYS = {"presente", "desliga_spi", "desliga_sessao_tee",
             "estado_padrao", "reativacao_requer_ok_explicito"}

PROVENIENCIA_KEYS = {"fonte", "metodo", "sha256"}
FONTES_OK = {"vendor": "extracao_overlay", "hw66": "medicao_hw66"}

# Tokens que nunca aparecem num manifesto de desenho: dado biométrico,
# operação de captura/cadastro e acesso a device não são desenho.
TOKENS_PROIBIDOS = (
    "template", "minutiae", "raw_image", "imagem_dedo", "capture_image",
    "enroll", "ioctl", "/" + "dev" + "/", "base64", "/" + "home" + "/",
)
