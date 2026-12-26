"""Modelo offline rng9: HW RNG/entropy e desenho jitterentropy.

Taxonomia generica de fontes de entropia e desenho de jitterentropy
(coleta de delta de tempo, testes de saude RCT/APT estilo SP 800-90B,
condicionamento, falha bloqueia credito). QUALIDADE NUNCA ALEGADA:
nenhum bits/byte, min-entropy, presenca de TRNG, interface, endereco,
compatible ou desempenho e afirmado para o rodin/MT6899. Sem validacao
em hardware, credito de entropia e exatamente 0 para toda fonte;
condicionamento nao cria entropia e tamanho de saida nao e entropia.
"""
LANE = "w9-73-rng9"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_RNG9"
CREDITO_ATUAL_BITS = 0  # politica fail-closed, nao medida de qualidade

# (codigo, papel, creditavel_apos_validacao) -- classificacao de desenho,
# nao afirmacao de presenca/qualidade no aparelho.
FONTES = [
    ("hw_trng_soc", "candidata_hw", True),
    ("jitterentropy_cpu", "candidata_sw_desenho", True),
    ("bootloader_seed", "seed_inicial", True),
    ("interrupt_timing", "complementar_kernel", True),
    ("input_timing", "complementar_eventos", True),
    ("rtc_clock", "nao_fonte_entropia", False),
]
# Etapas do desenho jitterentropy, em ordem obrigatoria.
ETAPAS_JITTER = [
    "coleta_delta_tempo",
    "teste_saude_startup",
    "teste_saude_continuo_rct_apt",
    "condicionamento_sem_criar_entropia",
    "entrega_sem_credito_ate_validacao",
    "falha_bloqueia_credito",
]
OSR_CANDIDATOS = [1, 2, 4]  # candidatos de desenho; nenhum selecionado
# (codigo, acao_em_falha) -- limiares dependem de min-entropy validada,
# logo sao null nesta lane; resultado no rodin e null.
TESTES_SAUDE = [
    ("startup", "bloquear_credito"),
    ("repetition_count", "bloquear_credito"),
    ("adaptive_proportion", "bloquear_credito"),
    ("continuous_output", "bloquear_credito"),
]
PROIBIDAS = [
    "CREDITAR_ENTROPIA_SEM_VALIDACAO",
    "ALEGAR_QUALIDADE_BITS_POR_BYTE",
    "ALEGAR_MIN_ENTROPY_SEM_MEDICAO",
    "HABILITAR_HW_RNG_SEM_DT_E_PROVA",
    "LER_HWRNG_DO_APARELHO_SEM_PROVA",
    "SEED_FIXO_OU_REUTILIZADO",
    "CREDITAR_BOOTLOADER_SEED_SEM_PROVA",
    "JITTERENTROPY_COMO_UNICA_FONTE",
    "BYPASS_TESTE_DE_SAUDE",
    "CONDICIONAMENTO_COMO_ENTROPIA",
    "SAIDA_LONGA_COMO_ENTROPIA",
    "LIMIAR_RCT_APT_INVENTADO",
    "ENDERECO_COMPATIBLE_TRNG_INVENTADO",
    "DESABILITAR_FONTE_EXISTENTE_SEM_PROVA",
]
ACOES_PROIBIDAS = ["creditar_entropia", "alegar_qualidade",
                   "habilitar_hw_rng", "ler_hwrng", "seed_fixo",
                   "jitter_unica_fonte", "bypass_health_test",
                   "inventar_limiar", "inventar_endereco_trng"]
# Contrabando em texto livre: alegacao de qualidade/presenca/uso real.
PROIBIDO_NOTAS = ["bits de entropia garantidos", "qualidade garantida",
                  "min-entropy de", "bits por byte de", "/dev/hwrng",
                  "rng-seed=", "authorizes_flash=true", "flashable=true",
                  "provado no rodin", "trng presente no rodin",
                  "entropia suficiente", "criptograficamente seguro no rodin"]


def credito_permitido(validacao_presente, qualidade_validada_bits):
    """Credito fail-closed: sem validacao, 0; nunca acima do validado.

    qualidade_validada_bits e um teto hipotetico de desenho (None =
    desconhecido); esta funcao nao mede nem alega qualidade alguma.
    """
    if validacao_presente is not True:
        return 0
    if type(qualidade_validada_bits) is not int or qualidade_validada_bits < 0:
        return 0
    return qualidade_validada_bits
