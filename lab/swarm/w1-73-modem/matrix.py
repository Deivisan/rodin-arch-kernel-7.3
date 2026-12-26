"""Matriz sagrada CCCI/CCIF + NVRAM — rodin (MT6899), Linux 7.3.

NAO-FLASHABLE. Somente dados: nenhuma operacao e executada aqui.
Particoes sagradas guardam calibracao/identidade do modem; perda ou
escrita nelas pode matar radio/IMEI de forma irreversivel. Por isso
qualquer proposta que as toque alem de metadado/hash somente-leitura
e recusada (fail-closed no checker).
"""

# Particoes sagradas: nunca escrever, apagar, formatar, despejar conteudo.
SACRED_PARTITIONS = frozenset({
    "nvram", "nvdata", "nvcfg",
    "protect1", "protect2",
    "sec1", "proinfo", "frp", "persist",
})

# Firmware do modem: metadado/hash RO ok; escrita = flash (proibido aqui).
MODEM_FIRMWARE_PARTITIONS = frozenset({
    "md1img", "md1dsp", "md3img", "ccu", "scp", "sspm", "dpm", "mcupm",
})

ALLOWED_PARTITIONS = SACRED_PARTITIONS | MODEM_FIRMWARE_PARTITIONS

# Nos CCCI expostos a userspace (CCIF e transporte interno kernel<->MD,
# sem no proprio: sondagem e so presenca do driver, nunca ioctl/mmap).
CCCI_NODES = frozenset({
    "/dev/ccci_fs", "/dev/ccci_md1_sta", "/dev/ccci_md1_ctl",
    "/dev/ccci_ioctl", "/dev/ccci_monitor", "/dev/ccci_aud",
    "/dev/ccci_raw_audio", "/dev/ccci_pcm_rx", "/dev/ccci_pcm_tx",
    "/dev/ttyC0", "/dev/ttyC1",
})

ALLOWED_DRIVERS = frozenset({"ccci", "ccif", "mtk_ccci", "mtk_ccif"})
DRIVER_STATES = frozenset({"present", "absent"})  # "unknown" = fail-closed

ALLOWED_OPS = frozenset({
    "stat", "read_metadata", "hash_readonly", "list_devices", "probe_driver",
})
# Explicitamente proibidas (documentacao; o checker recusa qualquer
# op fora de ALLOWED_OPS, esta lista so melhora a mensagem).
FORBIDDEN_OPS = frozenset({
    "write", "erase", "format", "flash", "dump", "dd", "mkfs", "ioctl",
    "mmap_write", "open_rw", "truncate", "restore", "backup_content",
    "set_imei", "nvram_write", "ccci_send", "at_command",
})

ALLOWED_MODES = frozenset({"ro", "readonly"})

# Chaves proibidas em qualquer profundidade: conteudo/identidade nunca
# entra num manifesto (hash sim, dado nao).
FORBIDDEN_KEYS = frozenset({
    "content", "data", "base64", "payload", "dump", "imei", "meid",
    "serial", "mac_address", "calibration", "raw_bytes", "hex_dump",
})

TOP_KEYS = frozenset({
    "schema", "kernel", "device", "soc", "flashable",
    "authorizes_flash", "authorizes_write", "synthetic", "operations",
})
OP_KEYS = frozenset({
    "op", "target", "mode", "driver", "state",
    "hash_algo", "read_count", "hashes",
})
SCHEMA = "w1-73-modem/v1"
