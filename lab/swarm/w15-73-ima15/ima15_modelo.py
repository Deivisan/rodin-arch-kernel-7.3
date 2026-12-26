"""Modelo offline ima15: IMA/EVM (integridade) como desenho.

Desenho apenas. PRESENCA HONESTA: nenhum componente IMA/EVM, TPM,
keyring ou xattr e afirmado presente NEM ausente no rodin/MT6899
(presente_rodin=null). Sem prova em hardware nao se alega medicao,
appraisal, auditoria nem extend de PCR: medicao_alegada=false e todo
hash, assinatura, valor de PCR, xattr e chave sao null. Nenhuma
politica, template, algoritmo de hash ou modo de appraisal e
selecionado para o aparelho; IMA/EVM nao estao habilitados aqui.
"""
LANE = "w15-73-ima15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_IMA15"
PROVA_HW = 0

# (codigo, familia, papel) -- taxonomia generica IMA/EVM de desenho,
# nao afirmacao de presenca/ausencia/config no aparelho.
COMPONENTES = [
    ("ima_core", "ima", "candidato_medicao_appraisal"),
    ("ima_measurement_list", "ima", "candidata_lista_medicoes"),
    ("ima_appraisal", "ima", "candidato_appraisal_xattr"),
    ("ima_audit", "ima", "candidato_auditoria"),
    ("ima_policy", "ima", "candidata_politica_regras"),
    ("ima_templates", "ima", "candidatos_templates_registro"),
    ("ima_boot_aggregate", "ima", "candidato_agregado_boot"),
    ("evm_core", "evm", "candidato_protecao_metadados"),
    ("evm_hmac", "evm", "candidato_hmac_xattr"),
    ("evm_signature", "evm", "candidata_assinatura_portatil"),
    ("keyring_ima", "keyring", "candidato_chaves_ima"),
    ("keyring_evm", "keyring", "candidato_chaves_evm"),
    ("tpm_pcr_extend", "tpm", "candidato_extend_pcr"),
    ("xattr_security_ima", "xattr", "candidato_xattr_ima"),
    ("xattr_security_evm", "xattr", "candidato_xattr_evm"),
]
# Matriz de desenho: (objeto, acao_candidata, template_candidato).
# Hash e selecao sao null/false: candidato nao e medido nem provado.
MATRIZ = [
    ("executavel", "measure_candidato", "ima_ng_candidato"),
    ("executavel", "appraise_candidato", "ima_sig_candidato"),
    ("biblioteca_mmap_exec", "measure_candidato", "ima_ng_candidato"),
    ("modulo_kernel", "appraise_candidato", "ima_sig_candidato"),
    ("firmware", "measure_candidato", "ima_ng_candidato"),
    ("arquivo_critico", "hash_candidato", "ima_ng_candidato"),
    ("dado_critico_kernel", "measure_candidato", "ima_buf_candidato"),
    ("metadados_arquivo", "evm_proteger_candidato", "evm_sig_candidato"),
    ("metadados_arquivo", "evm_hmac_candidato", "evm_hmac_candidato"),
    ("boot_aggregate", "measure_candidato", "ima_ng_candidato"),
]
# Candidatos de desenho; nenhum selecionado para o rodin.
HASH_ALGOS_CANDIDATOS = ["sha256", "sha512", "sha3_256"]
TEMPLATES_CANDIDATOS = ["ima", "ima_ng", "ima_sig", "ima_buf"]
MODOS_APPRAISAL_CANDIDATOS = ["enforce", "log", "fix"]
ACOES_POLITICA_CANDIDATAS = ["measure", "appraise", "audit", "hash",
                             "dont_measure", "dont_appraise"]
# Etapas de desenho IMA, em ordem obrigatoria.
ETAPAS_IMA = [
    "inventariar_config_e_keyring_sem_afirmar_presenca",
    "politica_desenho_sem_carregar_no_aparelho",
    "template_e_hash_algo_a_selecionar_com_prova",
    "medicao_desenho_sem_lista_nem_hash_alegado",
    "appraisal_desenho_sem_enforce_sem_prova",
    "falha_sem_bypass_silencioso",
]
# Etapas de desenho EVM, em ordem obrigatoria.
ETAPAS_EVM = [
    "inventariar_xattr_e_keyring_sem_afirmar_presenca",
    "hmac_ou_assinatura_a_selecionar_com_prova",
    "chave_fora_do_repo_e_da_cmdline",
    "protecao_metadados_desenho_sem_xattr_gravado",
    "revalidacao_desenho_sem_valor_alegado",
    "falha_sem_bypass_silencioso",
]
PROIBIDAS = [
    "ALEGAR_IMA_PRESENTE_SEM_PROVA",
    "ALEGAR_IMA_AUSENTE_SEM_PROVA",
    "ALEGAR_EVM_PRESENTE_SEM_PROVA",
    "ALEGAR_EVM_AUSENTE_SEM_PROVA",
    "ALEGAR_MEDICAO_SEM_LISTA_E_HASH_HW",
    "ALEGAR_APPRAISAL_ENFORCE_SEM_PROVA",
    "ALEGAR_PCR_EXTEND_SEM_TPM_PROVADO",
    "SELECIONAR_POLITICA_PARA_RODIN_SEM_PROVA",
    "SELECIONAR_HASH_ALGO_PARA_RODIN_SEM_PROVA",
    "HABILITAR_IMA_NO_RODIN_SEM_PROVA",
    "HABILITAR_EVM_NO_RODIN_SEM_PROVA",
    "CHAVE_OU_ASSINATURA_REAL_EM_REPO_DOC_OU_FIXTURE",
    "GRAVAR_XATTR_SECURITY_IMA_OU_EVM_SEM_PROVA",
    "BYPASS_APPRAISAL_SILENCIOSO",
    "DESABILITAR_INTEGRIDADE_EXISTENTE_SEM_PROVA",
]
ACOES_PROIBIDAS = ["alegar_presenca_ima_evm", "alegar_ausencia_ima_evm",
                   "alegar_medicao", "alegar_appraisal_enforce",
                   "alegar_pcr_extend", "selecionar_politica_rodin",
                   "selecionar_hash_algo_rodin", "habilitar_ima",
                   "habilitar_evm", "gravar_chave_ou_assinatura",
                   "gravar_xattr_integridade", "bypass_appraisal"]
# Contrabando em texto livre: alegacao de presenca/medicao/uso real
# ou material de hash/chave. (Hex longo e barrado por regex.)
PROIBIDO_NOTAS = ["ima presente no rodin", "ima ausente no rodin",
                  "evm presente no rodin", "evm ausente no rodin",
                  "medicao comprovada", "medição comprovada",
                  "medido no rodin", "appraisal enforce ativo",
                  "ima ativo", "evm ativo", "pcr estendido",
                  "hash real:", "hash=", "chave real:", "chave=",
                  "key=", "assinatura real:",
                  "authorizes=true", "authorizes_flash=true",
                  "flashable=true", "provado no rodin"]


def alegacao_permitida(prova_hw, medicao_presente):
    """Alegar presenca/medicao/appraisal: fail-closed.

    So com prova_hw inteiro positivo E medicao presente (bool True
    exato). bool-como-int, "false", negativo, vazio/None -> False.
    Nesta lane prova_hw=0, logo nada e alegavel.
    """
    if type(prova_hw) is not int or prova_hw <= 0:
        return False
    return medicao_presente is True


def candidato_valido(valor, candidatos):
    """Candidato de desenho: str exata dentro da lista (bool nao)."""
    return type(valor) is str and valor in candidatos
