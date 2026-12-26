"""Matriz UFS wave-4 (serie temporal) — rodin/MT6899, Linux 7.3.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada, nenhum
dispositivo e aberto, nenhuma escrita em UFS e proposta ou autorizada.

Diferenca para w1 (op isolada) e w3 (cadeia unica): aqui o julgamento
e da *serie de snapshots ao longo do tempo* do mesmo UFS. Snapshot
isolado plausivel nao prova nada se a serie e impossivel: health que
rejuvenesce, contador de erro que zera, capacidade/gear/slot que
mudam sem operacao declarada, bConfigDescrLock que destrava, ou
digest que nao encadeia = evidencia de outro aparelho, reset nao
declarado ou adulteracao. Contradicao temporal = FAIL, fail-closed.

Superficies sagradas (contexto, nunca alvo aqui): LUNs de boot
(preloader/lk), RPMB (chave, anti-rollback, frp), GPT e cadeia de
boot verificado (vbmeta/boot/init_boot/vendor_boot/dtbo/tee). Esta
lane nem aceita operacoes/alvos: manifesto com operations/op/target
e FAIL por construcao — so numeros de estado ja coletados (ou
sinteticos) entram, nunca conteudo, chave ou serial.
"""

SCHEMA = "w4-73-ufs4/v1"

# Contexto sagrado herdado: documenta o que a serie protege. Nenhum
# destes nomes e alvo aceito nesta lane (nao ha campo de alvo).
SACRED_PARTITIONS = frozenset({
    "preloader", "lk", "lk2", "tee1", "tee2", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "boot", "init_boot", "vendor_boot", "dtbo",
    "frp", "nvram", "proinfo", "persist", "seccfg", "otp",
})
# Ops que jamais podem aparecer (nem como chave/valor declarado):
# o canal de query UFS que le tambem escreve atributo/flag,
# provisiona e formata; discard/trim/flush/hibern8/gear/slot mexem
# no estado vivo. Listadas para teste e documentacao.
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "ufs_ioctl_query", "sg_raw", "bsg", "rpmb_write", "rpmb_read_raw",
    "set_attribute", "set_flag", "clear_flag", "toggle_flag",
    "provision", "format_unit", "create_lu", "delete_lu",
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
ACTIVE_SLOTS = frozenset({"a", "b"})

# Imutaveis na serie: mudanca sem operacao declarada (e operacao e
# proibida aqui) = outro aparelho / troca de slot / renegociacao de
# link nao declarada. FAIL.
IMMUTABLE_FIELDS = (
    "active_slot", "capacity_bytes", "sector_size", "block_count",
    "gear", "lanes", "rate", "bBootLunEn",
)
# Monotonicos nao-decrescentes: desgaste e contador de erro nao
# andam para tras; bConfigDescrLock uma vez 1 nao volta a 0.
MONOTONIC_FIELDS = (
    "pre_eol_info", "life_time_est_a", "life_time_est_b",
    "bConfigDescrLock", "err_phy", "err_link", "err_protocol",
)
ERROR_FIELDS = ("err_phy", "err_link", "err_protocol")

LINK_GEARS = frozenset({1, 2, 3, 4, 5})       # HS-G1..HS-G5
LINK_LANES = frozenset({1, 2})
LINK_RATES = frozenset({"A", "B"})
SECTOR_SIZES = frozenset({512, 4096})
CAPACITY_MIN_BYTES = 32 * 1024**3
CAPACITY_MAX_BYTES = 2 * 1024**4
PRE_EOL_MAX = 3
LIFETIME_MAX = 0x0B
LIFETIME_AB_MAX_DIFF = 2
# Salto maximo por snapshot: desgaste nao pula degraus de uma vez
# numa serie de vigilancia; salto grande = serie montada/adulterada.
LIFETIME_MAX_STEP = 1
PRE_EOL_MAX_STEP = 1
ERROR_MAX_STEP = 10000
BOOT_LUN_RANGE = (1, 2)       # 0 = boot LUN off: incoerente c/ boot UFS
CONFIG_LOCK_RANGE = (0, 1)
BKOPS_RANGE = (0, 3)          # 0 idle, 1 nao-urgente, 2 urgente, 3 critico
TEMP_RANGE_C = (-20, 125)
TEMP_MAX_STEP_C = 60

# wExceptionEventStatus: apenas bits conhecidos (mascara generica de
# sanidade, nao afirmacao de especificacao do aparelho). Bit fora
# da mascara = leitura crua mal interpretada ou campo trocado.
EXC_DYN_CAP_NEEDED = 0x01
EXC_SYNC_WB_FLUSH = 0x02
EXC_URGENT_BKOPS = 0x04
EXC_TOO_HIGH_TEMP = 0x08
EXC_TOO_LOW_TEMP = 0x10
EXC_PERF_THROTTLING = 0x20
EXCEPTION_KNOWN_MASK = 0x3F
TEMP_HIGH_C = 85              # TOO_HIGH_TEMP exige temp >= isto
TEMP_HIGH_FORCED_C = 100      # temp >= isto exige o bit
TEMP_LOW_C = 0                # TOO_LOW_TEMP exige temp <= isto
TEMP_LOW_FORCED_C = -10       # temp <= isto exige o bit
TEMP_THROTTLE_MIN_C = 70      # throttling termico exige temp >= isto

# Tempo: epoch plausivel, estritamente crescente, vao limitado.
EPOCH_MIN = 1704067200        # 2024-01-01 UTC
EPOCH_MAX = 2051222400        # 2035-01-01 UTC
MAX_GAP_SECONDS = 180 * 86400
MAX_SNAPSHOTS = 16
GENESIS_PREV_DIGEST = "0" * 64

FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "serial", "mac_address", "raw_bytes", "hex_dump", "rpmb_key",
    "auth_key", "key", "password", "token", "secret",
    "operations", "operation", "op", "target", "command", "cmd",
    "shell", "path", "device_path", "userdata",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "synthetic", "source",
    "snapshots",
})
SNAPSHOT_KEYS = frozenset({
    "seq", "captured_at_epoch", "digest", "prev_digest",
    "active_slot", "capacity_bytes", "sector_size", "block_count",
    "gear", "lanes", "rate", "bBootLunEn", "bConfigDescrLock",
    "pre_eol_info", "life_time_est_a", "life_time_est_b",
    "exception_event_status", "bkops_status", "temperature_c",
    "wb_flush_needed", "err_phy", "err_link", "err_protocol",
})
