"""Matriz UFS wave-5 (topologia LU + layout de particoes) — rodin/MT6899.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada, nenhum
dispositivo e aberto, nenhuma escrita em UFS e proposta ou autorizada.

Diferenca para as waves anteriores: w1 julga operacao isolada, w3 a
coerencia cruzada de uma cadeia de leitura e w4 a serie temporal de
snapshots. Aqui o julgamento e da *geometria declarada do layout*:
unidades logicas (boot/RPMB/general/enhanced), particoes GPT, zonas
reservadas, alinhamento, simetria A/B e fechamento contabil de cada
byte (soma das LUs + reservado == capacidade total; userdata fecha a
LU geral ate a zona do GPT de backup). Layout que nao fecha, que
esconde regiao nao contabilizada, que poe particao sagrada na LU
errada ou que vem com o descritor de configuracao destravado nao
prova nada sobre o aparelho — e provisionar/reparticionar a partir
dele seria exatamente a escrita irreversivel que esta lane proibe.

Superficies sagradas: LUNs de boot (preloader/lk), RPMB (chave de
autenticacao, anti-rollback, frp), GPT e cadeia de boot verificado
(vbmeta/boot/init_boot/vendor_boot/dtbo/tee). Esta lane nem aceita
operacoes/alvos/caminhos: manifesto com operations/op/target/path e
FAIL por construcao — so numeros e nomes de layout ja declarados (ou
sinteticos) entram, nunca conteudo, chave ou serial.
"""

SCHEMA = "w5-73-ufs5/v1"

SACRED_PARTITIONS = frozenset({
    "preloader", "preloader2", "lk", "tee", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "boot", "init_boot", "vendor_boot", "dtbo",
    "frp", "nvram", "proinfo", "persist", "seccfg", "otp",
})
# Ops que jamais podem aparecer como intencao declarada: o canal de
# query UFS que le tambem escreve atributo/flag, provisiona LU e
# formata unidade; discard/trim/flush/hibern8/gear/slot mexem no
# estado vivo. Listadas para teste e documentacao.
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "ufs_ioctl_query", "sg_raw", "bsg", "rpmb_write", "rpmb_read_raw",
    "set_attribute", "set_flag", "clear_flag", "toggle_flag",
    "provision", "format_unit", "create_lu", "delete_lu", "resize_lu",
    "blkdiscard", "discard", "trim", "fstrim", "resize", "repartition",
    "parted", "sgdisk", "wipefs", "open_rw", "truncate",
    "write_booster_flush", "write_booster_enable", "hibern8_enter",
    "link_startup", "power_mode_change", "gear_change", "suspend",
    "resume", "reset_device", "purge", "sanitize", "crypto_erase",
    "slot_switch", "set_active_slot", "backup_content", "restore",
})

ALLOWED_SOURCES = frozenset({
    "synthetic_fixture", "declared_offline", "sysfs_snapshot",
})

# --- Topologia de LUs -------------------------------------------------
LU_KINDS = frozenset({"boot", "rpmb", "general", "enhanced"})
BOOT_LUNS = frozenset({0, 1})        # exatamente duas LUs de boot
RPMB_LUN = 2                         # exatamente uma LU RPMB
GENERAL_LUN_MIN = 3
MAX_LOGICAL_UNITS = 8
MAX_ENHANCED_UNITS = 1
# bBootLunEn (JEDEC): 1 = Boot LU A habilitada, 2 = Boot LU B.
# 0 = boot LUN desabilitado: incoerente com rodin que boota do UFS.
BOOT_LUN_EN_RANGE = (1, 2)
# Layout julgado aqui e layout congelado: bConfigDescrLock != 1
# significa descritor de configuracao ainda gravavel (provisionamento
# em aberto), logo o layout declarado nao e fato estavel. FAIL.
CONFIG_LOCK_REQUIRED = 1

MIB = 1024 ** 2
GIB = 1024 ** 3
ALLOCATION_UNITS = frozenset({256 * 1024, 512 * 1024, MIB})
CAPACITY_MIN_BYTES = 32 * GIB
CAPACITY_MAX_BYTES = 2 * 1024 * GIB
RESERVED_MIN_BYTES = 256 * 1024
RESERVED_MAX_BYTES = GIB
LU_SIZE_RANGES = {
    "boot": (4 * MIB, 64 * MIB),
    "rpmb": (128 * 1024, 16 * MIB),
    "general": (8 * GIB, CAPACITY_MAX_BYTES),
    "enhanced": (64 * MIB, CAPACITY_MAX_BYTES),
}

# --- Particoes --------------------------------------------------------
# Bases com sufixo _a/_b obrigatorio e par simetrico (mesma LU, mesmo
# tamanho): a cadeia de boot verificado nao existe em um slot so.
REQUIRED_SLOTTED = frozenset({
    "vbmeta", "boot", "init_boot", "vendor_boot", "dtbo",
})
OPTIONAL_SLOTTED = frozenset({
    "lk", "tee", "vbmeta_system", "vbmeta_vendor",
    "system", "vendor", "product", "odm",
})
SLOTTED_BASES = REQUIRED_SLOTTED | OPTIONAL_SLOTTED
UNSLOTTED = frozenset({
    "preloader", "preloader2", "frp", "nvram", "proinfo", "persist",
    "seccfg", "otp", "misc", "metadata", "super", "userdata",
    "cache", "protect1", "protect2",
})
MAX_PARTITIONS = 64
MIN_PARTITIONS = 8

# Colocacao: cada nome so pode morar no tipo de LU certo. RPMB nao
# recebe particao GPT nenhuma (e LU de acesso autenticado, nao disco);
# preloader so nas LUs de boot; userdata/super/metadata/frp so na LU
# geral; enhanced so carrega cadeia de boot/sistema com slot.
BOOT_ONLY = frozenset({"preloader", "preloader2"})
GENERAL_ONLY = frozenset({
    "frp", "nvram", "proinfo", "persist", "seccfg", "otp",
    "misc", "metadata", "userdata", "cache", "protect1", "protect2",
})
ENHANCED_ALLOWED_BASES = SLOTTED_BASES | {"super"}

# Faixas de sanidade generica (nao afirmacao de especificacao rodin):
# particao sagrada minuscula demais nao cabe a imagem; gigante demais
# indica campo trocado ou layout de outro aparelho.
PARTITION_SIZE_RANGES = {
    "preloader": (512 * 1024, 16 * MIB),
    "preloader2": (512 * 1024, 16 * MIB),
    "vbmeta": (256 * 1024, 16 * MIB),
    "vbmeta_system": (256 * 1024, 16 * MIB),
    "vbmeta_vendor": (256 * 1024, 16 * MIB),
    "boot": (8 * MIB, 256 * MIB),
    "init_boot": (4 * MIB, 128 * MIB),
    "vendor_boot": (8 * MIB, 256 * MIB),
    "dtbo": (MIB, 64 * MIB),
    "lk": (512 * 1024, 32 * MIB),
    "tee": (MIB, 64 * MIB),
    "frp": (512 * 1024, 64 * MIB),
    "metadata": (MIB, GIB),
    "super": (GIB, 64 * GIB),
    "userdata": (4 * GIB, CAPACITY_MAX_BYTES),
}
PARTITION_DEFAULT_RANGE = (256 * 1024, 64 * GIB)

# Alinhamento e zonas GPT: em LU geral/enhanced o primeiro e o ultimo
# MiB sao do GPT (primario/backup) e nenhuma particao os invade;
# offset de particao alinhado a 1 MiB, tamanho multiplo de 4 KiB.
GPT_ZONE_BYTES = MIB
PARTITION_OFFSET_ALIGN = MIB
PARTITION_SIZE_ALIGN = 4096
BOOT_PARTITION_OFFSET_ALIGN = 512 * 1024
# Buraco nao contabilizado dentro da LU: regiao escondida pode guardar
# exatamente o que o layout finge nao ter. Gap acima disto = FAIL.
MAX_GAP_BYTES = 64 * MIB

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "serial", "mac_address", "raw_bytes", "hex_dump", "rpmb_key",
    "auth_key", "key", "password", "token", "secret",
    "operations", "operation", "op", "target", "command", "cmd",
    "shell", "path", "device_path", "userdata_content",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable", "authorizes",
    "authorizes_flash", "authorizes_write", "synthetic", "source",
    "total_capacity_bytes", "allocation_unit_bytes", "reserved_bytes",
    "bBootLunEn", "bConfigDescrLock", "logical_units", "partitions",
})
LU_KEYS = frozenset({"lun", "kind", "size_bytes", "bootable"})
PARTITION_KEYS = frozenset({"name", "lun", "offset_bytes", "size_bytes"})
