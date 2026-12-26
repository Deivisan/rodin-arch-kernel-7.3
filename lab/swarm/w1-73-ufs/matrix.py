"""Matriz UFS (ufshcd-mtk) — rodin (MT6899), Linux 7.3.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada aqui, nenhum
dispositivo e aberto, nenhuma escrita em UFS e proposta ou autorizada.

Superficies sagradas do UFS: LUNs de boot (boot0/boot1, onde moram
preloader/lk), LUN RPMB (chave de autenticacao, contador de escrita,
frp/rollback — escrita errada e irreversivel e pode brickar o boot
verificado), GPT e particoes de boot/verificacao (vbmeta, boot,
init_boot, vendor_boot, dtbo, tee). Query UFS nao e inocente: o mesmo
ioctl (UFS_IOCTL_QUERY / /dev/ufs-bsg*) le descriptor e escreve
atributo/flag, provisiona LU e formata unidade. Por isso ioctl,
sg_raw, set_attribute/flag, provision e format sao proibidos mesmo
com rotulo "leitura": nesta lane so metadado/hash/descritor declarados
em manifesto, julgados offline.
"""

# Particoes sagradas: nunca escrever, apagar, formatar, despejar conteudo.
# Metadado/hash somente-leitura declarado ainda passa no julgamento.
SACRED_PARTITIONS = frozenset({
    "preloader", "lk", "lk2", "tee1", "tee2", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "boot", "init_boot", "vendor_boot", "dtbo",
    "frp", "nvram", "proinfo", "persist", "seccfg", "otp",
})

# Firmware/sistema: metadado/hash RO ok no papel; escrita = flash.
SYSTEM_PARTITIONS = frozenset({
    "super", "system", "vendor", "product", "odm", "md1img", "scp",
    "sspm", "dpm", "mcupm", "gz1", "gz2", "spmfw", "pi_img", "apusys1",
    "apusys2", "ccu", "vcp", "audio_dsp", "cpe", "mcf_ota", "boot_para",
    "para", "expdb", "logo", "misc", "metadata", "cache", "rescue",
    "oem", "keystore",
})
# "userdata" fora de proposito: hash/dump de dado do usuario nunca entra
# num manifesto; nem metadado dele e assunto desta lane.

ALLOWED_PARTITIONS = SACRED_PARTITIONS | SYSTEM_PARTITIONS

# LUNs crus e nos de controle: so stat. Leitura crua de LUN de boot/RPMB
# e ioctl em ufs-bsg sao equivalentes a mexer no armazenamento vivo.
STAT_ONLY_NODES = frozenset({
    "/dev/block/sda", "/dev/block/sdb", "/dev/block/sdc", "/dev/block/sdd",
    "/dev/sda", "/dev/sdb", "/dev/sdc", "/dev/sdd",
    "/dev/ufs-bsg", "/dev/ufs-bsg0", "/dev/rpmb0", "/dev/block/mmcblk0rpmb",
})
# GPT: nem stat por nome inventado; gpt/pgpt/sgpt fora da allowlist.

# Sysfs somente-leitura do host UFS (leitura declarada, sem escrita).
ALLOWED_SYSFS = frozenset({
    "/sys/bus/platform/drivers/ufshcd-mediatek",
    "/sys/class/scsi_host/host0",
    "/sys/class/scsi_device/0:0:0:0",
    "/sys/class/scsi_device/0:0:0:1",
    "/sys/class/scsi_device/0:0:0:2",
})

ALLOWED_DRIVERS = frozenset({
    "ufshcd-mediatek", "ufs-mediatek", "ufshcd", "phy-mtk-ufs",
    "ufs-mediatek-dbg",
})
DRIVER_STATES = frozenset({"present", "absent"})  # "unknown" = fail-closed

# Descritores UFS legiveis (QUERY REQUEST read descriptor). "configuration"
# fora: e o descritor que se escreve no provisionamento.
ALLOWED_DESCRIPTORS = frozenset({
    "device", "geometry", "unit", "health", "power", "string",
    "interconnect",
})
# Atributos/flags somente leitura declarada; set_* e proibido.
ALLOWED_ATTRIBUTES = frozenset({
    "bBootLunEn", "bConfigDescrLock", "bMaxNumOfRTT", "dDynCapNeeded",
    "bRefClkFreq", "bConfigDescrLock", "dNumAllocUnits", "bActiveICCLevel",
    "wExceptionEventControl", "bOutOfOrderDataEn",
})

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "hash_readonly", "list_devices",
    "probe_driver", "read_descriptor", "read_attribute",
})
# Explicitamente proibidas (documentacao; o checker recusa qualquer op
# fora de ALLOWED_OPS, esta lista so melhora a mensagem). Inclui tudo que
# escreve, apaga, provisiona, muda link/power ou fala query crua.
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
    "backup_content", "restore",
})

ALLOWED_MODES = frozenset({"ro", "readonly"})

# Faixas de sanidade genericas UFS (nao sao afirmacao sobre o rodin):
# gear HS-G1..HS-G5, 1-2 lanes, rate A/B, setor logico 512/4096.
LINK_GEARS = frozenset({1, 2, 3, 4, 5})
LINK_LANES = frozenset({1, 2})
LINK_RATES = frozenset({"A", "B"})
SECTOR_SIZES = frozenset({512, 4096})
# Health descriptor: pre-EOL 0..3, lifetime est. 0..0x0B (JEDEC UFS).
PRE_EOL_MAX = 3
LIFETIME_MAX = 0x0B

# Chaves proibidas em qualquer profundidade: conteudo/identidade/chave
# nunca entra num manifesto (hash sim, dado nao; RPMB key jamais).
FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "serial", "mac_address", "raw_bytes", "hex_dump", "rpmb_key",
    "auth_key", "key", "password", "token", "secret",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "synthetic", "operations",
})
OP_KEYS = frozenset({
    "op", "target", "mode", "driver", "state",
    "hash_algo", "read_count", "hashes",
    "descriptor", "attribute", "value",
    "gear", "lanes", "rate",
    "sector_size", "block_count", "capacity_bytes",
    "pre_eol_info", "life_time_est_a", "life_time_est_b",
})
SCHEMA = "w1-73-ufs/v1"
