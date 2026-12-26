"""Modelo offline keyring15: kernel keyring (tipos/keyrings/confianca).

Desenho apenas. PRESENCA HONESTA: nenhum tipo de chave, keyring,
config (CONFIG_KEYS e afins), certificado ou cadeia de confianca e
afirmado presente NEM ausente no rodin/MT6899 (presente_rodin=null,
config_valor_rodin=null); sem prova em hardware nao se alega chave,
certificado, serial, quota, assinatura de modulo nem keyring
funcional/ativo no aparelho. Nenhuma chave/cert real (nem de
exemplo) nesta lane: material e sempre null.
"""
LANE = "w15-73-keyring15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_KEYRING15"
PROVA_HW = 0

# (codigo, familia, papel, config_candidata) -- taxonomia generica do
# subsistema keyring, nao afirmacao de presenca/ausencia no aparelho.
TIPOS = [
    ("user", "generico", "candidato_payload_userspace", "CONFIG_KEYS"),
    ("logon", "generico", "candidato_payload_nao_legivel", "CONFIG_KEYS"),
    ("big_key", "generico", "candidato_payload_grande", "CONFIG_BIG_KEYS"),
    ("asymmetric", "assimetrico", "candidato_verificacao_assinatura",
     "CONFIG_ASYMMETRIC_KEY_TYPE"),
    ("trusted", "protegido", "candidato_chave_protegida_hw_ou_tpm",
     "CONFIG_TRUSTED_KEYS"),
    ("encrypted", "protegido", "candidato_chave_cifrada",
     "CONFIG_ENCRYPTED_KEYS"),
    ("dns_resolver", "especial", "candidato_cache_dns", "CONFIG_DNS_RESOLVER"),
    ("request_key_auth", "especial", "candidato_autorizacao_request_key",
     "CONFIG_KEYS"),
    ("keyring", "colecao", "candidato_colecao_de_chaves", "CONFIG_KEYS"),
    ("persistent_keyring", "colecao", "candidato_keyring_persistente",
     "CONFIG_PERSISTENT_KEYRINGS"),
    ("system_trusted_keyring", "confianca", "candidato_raiz_confianca",
     "CONFIG_SYSTEM_TRUSTED_KEYRING"),
    ("secondary_trusted_keyring", "confianca", "candidato_confianca_secundaria",
     "CONFIG_SECONDARY_TRUSTED_KEYRING"),
    ("blacklist_keyring", "confianca", "candidato_lista_revogacao",
     "CONFIG_SYSTEM_BLACKLIST_KEYRING"),
    ("platform_keyring", "confianca", "candidato_confianca_plataforma",
     "CONFIG_PLATFORM_KEYRING"),
    ("machine_keyring", "confianca", "candidato_confianca_maquina",
     "CONFIG_MACHINE_KEYRING"),
    ("key_notifications", "evento", "candidato_notificacao_mudanca",
     "CONFIG_KEY_NOTIFICATIONS"),
]
# Matriz de desenho: (tipo, keyring_candidato, uso_candidato).
# Material/serial/selecao sao null/false: candidato nao e provado.
MATRIZ = [
    ("user", "session_keyring", "desenho_payload_sessao"),
    ("logon", "user_session_keyring", "desenho_credencial_nao_legivel"),
    ("big_key", "session_keyring", "desenho_payload_grande"),
    ("asymmetric", "secondary_trusted_keyring", "desenho_verificar_assinatura"),
    ("asymmetric", "blacklist_keyring", "desenho_revogacao"),
    ("trusted", "user_keyring", "desenho_chave_protegida"),
    ("encrypted", "user_keyring", "desenho_chave_cifrada"),
    ("dns_resolver", "session_keyring", "desenho_cache_dns"),
    ("user", "persistent_keyring", "desenho_persistencia_entre_sessoes"),
    ("asymmetric", "platform_keyring", "desenho_confianca_plataforma"),
]
# Quotas apenas como candidatas de desenho; nenhuma selecionada e
# nenhum valor afirmado como vigente no aparelho.
QUOTA_CANDIDATOS = [200, 1000]
# Etapas de desenho do ciclo de vida, em ordem obrigatoria.
ETAPAS_CICLO = [
    "criacao_via_userspace_desenho",
    "permissoes_possessor_desenho",
    "quota_e_limites_a_validar",
    "expiracao_e_revogacao_desenho",
    "invalidacao_e_coleta_desenho",
    "falha_sem_acesso_silencioso",
]
# Etapas de desenho de confianca, em ordem obrigatoria.
ETAPAS_CONFIANCA = [
    "certificado_fora_do_repo",
    "nenhuma_cadeia_alegada",
    "blacklist_apenas_desenho",
    "revogacao_a_validar",
    "assinatura_de_modulo_nao_alegada",
    "falha_fechada_sem_confianca",
]
PROIBIDAS = [
    "ALEGAR_KEYRING_PRESENTE_SEM_PROVA",
    "ALEGAR_KEYRING_AUSENTE_SEM_PROVA",
    "ALEGAR_CONFIG_KEYS_SEM_PROVA",
    "ALEGAR_CHAVE_PRESENTE_SEM_PROVA",
    "ALEGAR_CERTIFICADO_CONFIADO_SEM_PROVA",
    "ALEGAR_CADEIA_CONFIANCA_SEM_PROVA",
    "ALEGAR_ASSINATURA_MODULO_SEM_PROVA",
    "SELECIONAR_TIPO_OU_KEYRING_PARA_RODIN_SEM_PROVA",
    "HABILITAR_KEYRING_NO_RODIN_SEM_PROVA",
    "CHAVE_OU_CERT_REAL_EM_REPO_DOC_OU_FIXTURE",
    "CHAVE_NA_CMDLINE_OU_LOG",
    "ACESSO_SEM_PERMISSAO_POSSESSOR",
    "IGNORAR_EXPIRACAO_OU_REVOGACAO",
    "DESABILITAR_KEYRING_EXISTENTE_SEM_PROVA",
]
ACOES_PROIBIDAS = ["alegar_presenca_keyring", "alegar_ausencia_keyring",
                   "alegar_chave_presente", "alegar_certificado_confiado",
                   "alegar_assinatura_modulo", "selecionar_tipo_keyring_rodin",
                   "habilitar_keyring", "gravar_chave_ou_cert_real",
                   "acesso_sem_permissao", "ignorar_revogacao"]
# Contrabando em texto livre: alegacao de presenca/confianca/uso real
# ou material de chave/cert. (Hex longo e barrado por regex.)
PROIBIDO_NOTAS = ["keyring presente no rodin", "keyring ausente no rodin",
                  "config_keys=y no rodin", "chave presente no rodin",
                  "certificado presente no rodin",
                  "certificado confiavel no rodin",
                  "certificado confiável no rodin",
                  "cadeia de confianca ativa", "cadeia de confiança ativa",
                  "assinatura valida no rodin", "assinatura válida no rodin",
                  "modulo assinado no rodin", "módulo assinado no rodin",
                  "keyring ativo", "chave real:", "chave=", "key=",
                  "cert=", "-----begin", "serial da chave",
                  "authorizes=true", "authorizes_flash=true",
                  "flashable=true", "provado no rodin"]


def alegacao_permitida(prova_hw, evidencia_presente):
    """Alegar presenca/chave/cert/confianca: fail-closed.

    So com prova_hw inteiro positivo E evidencia presente (bool True
    exato). bool-como-int, "false", negativo, vazio/None -> False.
    Nesta lane prova_hw=0, logo nada e alegavel.
    """
    if type(prova_hw) is not int or prova_hw <= 0:
        return False
    return evidencia_presente is True


def quota_valida(quota):
    """Candidata de desenho: int exato (bool nao) dentro da lista."""
    return type(quota) is int and quota in QUOTA_CANDIDATOS
