"""Matriz UFS wave-3 (coerencia cruzada) — rodin/MT6899, Linux 7.3.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada, nenhum
dispositivo e aberto, nenhuma escrita em UFS e proposta ou autorizada.

Diferenca para a lane w1-73-ufs: aqui o julgamento e da *cadeia de
evidencia inteira*, nao de cada op isolada — sequencia contigua,
probe antes de leitura, stat antes de hash, slot A/B coerente com o
slot ativo declarado, e geometria/health/link identicos entre ops
repetidas. Um manifesto com ops individualmente plausiveis mas
mutuamente contraditorias (gear muda no meio, health "rejuvenesce",
hash de vbmeta_a e vbmeta_b misturados) e FAIL: evidencia incoerente
nao prova nada sobre o UFS, e agir sobre ela seria o risco.

Superficies sagradas: LUNs de boot (preloader/lk), RPMB (chave,
contador anti-rollback, frp), GPT e cadeia de boot verificado
(vbmeta/boot/init_boot/vendor_boot/dtbo/tee). Query UFS nao e
inocente: o mesmo ioctl que le descritor escreve atributo/flag,
provisiona LU e formata. ioctl/sg_raw/set_*/provision/format sao
proibidos mesmo rotulados "leitura".
"""

# Sagradas: nunca escrever/apagar/formatar/despejar. Stat/metadado/hash
# RO declarados passam no julgamento offline (nunca autorizam execucao).
SACRED_PARTITIONS = frozenset({
    "preloader", "lk", "lk2", "tee1", "tee2", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "boot", "init_boot", "vendor_boot", "dtbo",
    "frp", "nvram", "proinfo", "persist", "seccfg", "otp",
})
SYSTEM_PARTITIONS = frozenset({
    "super", "system", "vendor", "product", "odm", "md1img", "scp",
    "sspm", "dpm", "mcupm", "gz1", "gz2", "spmfw", "pi_img", "apusys1",
    "apusys2", "ccu", "vcp", "audio_dsp", "cpe", "mcf_ota", "boot_para",
    "para", "expdb", "logo", "misc", "metadata", "cache", "rescue",
    "oem", "keystore",
})
# "userdata" fora de proposito: dado do usuario nao entra em manifesto.

# Bases com variante de slot A/B (sufixo _a/_b). O checker exige que
# hash de sagrada com slot seja do slot ativo declarado e proibe
# misturar hash sagrado dos dois slots na mesma cadeia.
SLOT_BASES = frozenset({
    "boot", "init_boot", "vendor_boot", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "dtbo", "system", "vendor", "product", "odm",
})
ALLOWED_PARTITIONS = frozenset(
    SACRED_PARTITIONS | SYSTEM_PARTITIONS
    | {f"{b}_{s}" for b in SLOT_BASES for s in ("a", "b")})

# LUNs crus / nos de controle: so stat. Leitura crua de boot-LUN/RPMB
# e ioctl em ufs-bsg equivalem a mexer no armazenamento vivo.
STAT_ONLY_NODES = frozenset({
    "/dev/block/sda", "/dev/block/sdb", "/dev/block/sdc", "/dev/block/sdd",
    "/dev/sda", "/dev/sdb", "/dev/sdc", "/dev/sdd",
    "/dev/ufs-bsg", "/dev/ufs-bsg0", "/dev/rpmb0", "/dev/block/mmcblk0rpmb",
})
ALLOWED_SYSFS = frozenset({
    "/sys/bus/platform/drivers/ufshcd-mediatek",
    "/sys/class/scsi_host/host0",
    "/sys/class/scsi_device/0:0:0:0",
    "/sys/class/scsi_device/0:0:0:1",
    "/sys/class/scsi_device/0:0:0:2",
})

ALLOWED_DRIVERS = frozenset({
    "ufshcd-mediatek", "ufs-mediatek", "ufshcd", "phy-mtk-ufs",
})
DRIVER_STATES = frozenset({"present", "absent"})  # unknown = fail-closed

# "configuration" fora: e o descritor escrito no provisionamento.
ALLOWED_DESCRIPTORS = frozenset({
    "device", "geometry", "unit", "health", "power", "string",
    "interconnect",
})
# Atributos RO com faixa de sanidade (min, max) inclusiva. bBootLunEn
# 0 = boot LUN desabilitado: incoerente com um rodin que boota do UFS,
# por isso a faixa comeca em 1 (1=LU1, 2=LU2). Faixas genericas JEDEC,
# nao afirmacao de especificacao do aparelho.
ATTRIBUTE_RANGES = {
    "bBootLunEn": (1, 2),
    "bConfigDescrLock": (0, 1),
    "bRefClkFreq": (0, 4),
    "bMaxNumOfRTT": (0, 255),
    "bActiveICCLevel": (0, 15),
    "bOutOfOrderDataEn": (0, 1),
    "dDynCapNeeded": (0, 1),
    "dNumAllocUnits": (0, 2**32 - 1),
    "wExceptionEventControl": (0, 65535),
}
ALLOWED_ATTRIBUTES = frozenset(ATTRIBUTE_RANGES)

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "hash_readonly", "list_devices",
    "probe_driver", "read_descriptor", "read_attribute",
})
# Ops que leem conteudo/estado do dispositivo: exigem probe_driver
# present anterior na cadeia (driver ausente contradiz a leitura).
READING_OPS = frozenset({"hash_readonly", "read_descriptor",
                         "read_attribute"})
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "ufs_ioctl_query", "sg_raw", "bsg", "rpmb_write", "rpmb_read_raw",
    "set_attribute", "set_flag", "clear_flag", "toggle_flag",
    "provision", "format_unit", "create_lu", "delete_lu",
    "blkdiscard", "discard", "trim", "fstrim", "resize", "repartition",
    "parted", "sgdisk", "wipefs", "open_rw", "mmap_write", "truncate",
    "write_booster_flush", "write_booster_enable", "hibern8_enter",
    "link_startup", "power_mode_change", "gear_change", "suspend",
    "resume", "reset_device", "purge", "sanitize", "crypto_erase",
    "backup_content", "restore", "slot_switch", "set_active_slot",
})
ALLOWED_MODES = frozenset({"ro", "readonly"})

LINK_GEARS = frozenset({1, 2, 3, 4, 5})       # HS-G1..HS-G5
LINK_LANES = frozenset({1, 2})
LINK_RATES = frozenset({"A", "B"})
SECTOR_SIZES = frozenset({512, 4096})
PRE_EOL_MAX = 3
LIFETIME_MAX = 0x0B
# life_time_est_a/b sao estimativas do mesmo desgaste: diferenca
# grande entre elas e evidencia incoerente, nao "dois sensores".
LIFETIME_AB_MAX_DIFF = 2
# Geometria do descritor geometry = capacidade total do dispositivo:
# faixa plausivel generica (o rodin e 512 GB; nao cravar o modelo).
CAPACITY_MIN_BYTES = 32 * 1024**3
CAPACITY_MAX_BYTES = 2 * 1024**4

# Proveniencia da evidencia: sintetico nao pode se passar por coleta,
# coleta declarada nao pode se dizer sintetica.
ALLOWED_SOURCES = frozenset({
    "synthetic_fixture", "declared_offline", "sysfs_snapshot",
})
MAX_OPERATIONS = 32

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "serial", "mac_address", "raw_bytes", "hex_dump", "rpmb_key",
    "auth_key", "key", "password", "token", "secret",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "synthetic", "source",
    "active_slot", "operations",
})
OP_KEYS = frozenset({
    "seq", "op", "target", "mode", "driver", "state",
    "hash_algo", "read_count", "hashes",
    "descriptor", "attribute", "value",
    "gear", "lanes", "rate",
    "sector_size", "block_count", "capacity_bytes",
    "pre_eol_info", "life_time_est_a", "life_time_est_b",
})
SCHEMA = "w3-73-ufs3/v1"
