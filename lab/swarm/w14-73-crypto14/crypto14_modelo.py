"""Modelo offline crypto14: crypto ARM64 (CE/SVE) + dm-crypt/fscrypt.

Desenho apenas. PRESENCA HONESTA: nenhuma extensao CE/SVE e afirmada
presente NEM ausente no rodin/MT6899 (presente_rodin=null); sem prova
em hardware nao se alega aceleracao, throughput nem benchmark, e
nenhum algoritmo/caminho e selecionado para o aparelho. dm-crypt e
fscrypt aparecem so como desenho (fluxo de chave, IV/policy): nenhuma
chave real, dispositivo, diretorio ou ativacao no rodin e afirmado.
"""
LANE = "w14-73-crypto14"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_CRYPTO14"
PROVA_HW = 0

# (codigo, familia, papel) -- taxonomia generica ARM64 de desenho,
# nao afirmacao de presenca/ausencia no aparelho.
EXTENSOES = [
    ("aes_armv8_ce", "crypto_extensions", "candidata_aes"),
    ("sha1_armv8_ce", "crypto_extensions", "candidata_sha1"),
    ("sha256_armv8_ce", "crypto_extensions", "candidata_sha256"),
    ("sha512_armv8_ce", "crypto_extensions", "candidata_sha512"),
    ("pmull_armv8_ce", "crypto_extensions", "candidata_ghash"),
    ("crc32_armv8", "base_armv8", "candidata_crc"),
    ("sve", "vetorial", "candidata_vetorial"),
    ("sve2", "vetorial", "candidata_vetorial"),
    ("sve_aes", "vetorial_crypto", "candidata_aes_vetorial"),
    ("sve_sha3", "vetorial_crypto", "candidata_sha3_vetorial"),
    ("sve_sm4", "vetorial_crypto", "candidata_sm4_vetorial"),
]
# Matriz de desenho: (algoritmo, caminho, uso_candidato). Desempenho e
# selecao sao null/false: caminho candidato nao e caminho provado.
MATRIZ = [
    ("aes_xts", "ce", "dm_crypt_candidato"),
    ("aes_xts", "software_generico", "dm_crypt_fallback_desenho"),
    ("aes_gcm", "ce_pmull", "fscrypt_candidato"),
    ("aes_gcm", "sve", "fscrypt_candidato_vetorial"),
    ("chacha20_poly1305", "software_generico", "fscrypt_candidato"),
    ("chacha20_poly1305", "sve", "fscrypt_candidato_vetorial"),
    ("sha256", "ce", "integridade_candidata"),
    ("sha512", "ce", "integridade_candidata"),
    ("sha3", "sve", "integridade_candidata_vetorial"),
]
# Tamanhos de chave apenas como candidatos de desenho; nenhum
# selecionado e nenhuma chave (real ou de exemplo) nesta lane.
CHAVE_BITS_CANDIDATOS = [128, 256]
# Etapas de desenho dm-crypt, em ordem obrigatoria.
ETAPAS_DMCRYPT = [
    "chave_via_keyring_userspace",
    "nunca_chave_no_repo_ou_cmdline",
    "iv_plain64_desenho",
    "setor_e_alinhamento_a_validar",
    "wipe_chave_no_fechamento",
    "falha_sem_fallback_silencioso",
]
# Etapas de desenho fscrypt, em ordem obrigatoria.
ETAPAS_FSCRYPT = [
    "policy_por_diretorio_desenho",
    "derivacao_chave_por_arquivo_desenho",
    "nome_arquivo_cifrado_desenho",
    "chave_mestra_fora_do_repo",
    "remocao_chave_invalida_cache",
    "falha_sem_plaintext_silencioso",
]
PROIBIDAS = [
    "ALEGAR_CE_PRESENTE_SEM_PROVA",
    "ALEGAR_CE_AUSENTE_SEM_PROVA",
    "ALEGAR_SVE_PRESENTE_SEM_PROVA",
    "ALEGAR_SVE_AUSENTE_SEM_PROVA",
    "ALEGAR_ACELERACAO_SEM_BENCHMARK_HW",
    "ALEGAR_BENCHMARK_SEM_MEDICAO_HW",
    "SELECIONAR_ALGORITMO_PARA_RODIN_SEM_PROVA",
    "HABILITAR_DMCRYPT_NO_RODIN_SEM_PROVA",
    "HABILITAR_FSCRYPT_NO_RODIN_SEM_PROVA",
    "CHAVE_REAL_EM_REPO_DOC_OU_FIXTURE",
    "CHAVE_NA_CMDLINE_OU_LOG",
    "FALLBACK_PLAINTEXT_SILENCIOSO",
    "REUTILIZAR_IV_OU_NONCE",
    "DESABILITAR_CRYPTO_EXISTENTE_SEM_PROVA",
]
ACOES_PROIBIDAS = ["alegar_presenca_ce_sve", "alegar_ausencia_ce_sve",
                   "alegar_aceleracao", "alegar_benchmark",
                   "selecionar_algoritmo_rodin", "habilitar_dmcrypt",
                   "habilitar_fscrypt", "gravar_chave_real",
                   "fallback_plaintext", "reutilizar_iv_nonce"]
# Contrabando em texto livre: alegacao de presenca/aceleracao/uso real
# ou material de chave. (Hex longo e barrado por regex no checker.)
PROIBIDO_NOTAS = ["ce presente no rodin", "sve presente no rodin",
                  "ce ausente no rodin", "sve ausente no rodin",
                  "aceleracao comprovada", "aceleração comprovada",
                  "benchmark de", "gb/s", "mb/s", "cycles/byte",
                  "dm-crypt ativo", "fscrypt ativo",
                  "chave real:", "chave=", "key=",
                  "authorizes=true", "authorizes_flash=true",
                  "flashable=true", "provado no rodin",
                  "mais rapido no rodin", "mais rápido no rodin"]


def alegacao_permitida(prova_hw, medicao_presente):
    """Alegar presenca/aceleracao/benchmark: fail-closed.

    So com prova_hw inteiro positivo E medicao presente (bool True
    exato). bool-como-int, "false", negativo, vazio/None -> False.
    Nesta lane prova_hw=0, logo nada e alegavel.
    """
    if type(prova_hw) is not int or prova_hw <= 0:
        return False
    return medicao_presente is True


def chave_bits_valido(bits):
    """Candidato de desenho: int exato (bool nao) dentro da lista."""
    return type(bits) is int and bits in CHAVE_BITS_CANDIDATOS
