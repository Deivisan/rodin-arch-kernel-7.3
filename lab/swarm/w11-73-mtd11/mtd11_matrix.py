"""Matriz MTD x UFS block (w11-73-mtd11) — rodin/MT6899, Linux 7.3.

Eixo novo: o armazenamento do rodin e UFS acessado como bloco
(ufshcd-mediatek -> SCSI/block), nao MTD. Nao ha NAND/NOR crua,
particao MTD, UBI nem mtdblock neste modelo declarado: a presenca
MTD e explicitamente ``null`` (JSON null / None), nao ``false``,
``0``, ``"absent"`` nem objeto vazio. Confundir os dois modelos e o
erro que esta lane julga: semantica MTD (eraseblock, writesize/OOB,
MEMERASE, flash_erase/nandwrite, ubiformat) nao existe sobre um LUN
UFS, e qualquer proposta que a invoque — ou que conte erase/write
diferente de zero — falha. Dados apenas; nada aqui executa.
"""

SCHEMA = "w11-73-mtd11/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "mt6899"
HW_EVIDENCE_REQUIRED = 0

TOP_KEYS = {
    "schema", "kernel", "device", "soc", "nao_flashable", "flashable",
    "authorizes", "authorizes_flash", "authorizes_write",
    "authorizes_erase", "hw_evidence", "synthetic", "source",
    "storage", "config", "counters", "operations", "partitions",
}
# Bool exato False; 0 e "false" nao contam.
FALSE_EXACT_FIELDS = (
    "flashable", "authorizes", "authorizes_flash", "authorizes_write",
    "authorizes_erase",
)
ALLOWED_SOURCES = {"synthetic_fixture", "declared_model"}

STORAGE_KEYS = {
    "primary_kind", "host_driver", "block_class", "mtd_presence",
    "ubi_presence", "mtdblock_presence", "mtd_device_count",
    "mtd_partition_count",
}
PRIMARY_KIND = "ufs_block"
HOST_DRIVER = "ufshcd-mediatek"
BLOCK_CLASS = "scsi_block"
# Presenca null exata: qualquer outro valor (inclusive falsy) falha.
NULL_PRESENCE_FIELDS = ("mtd_presence", "ubi_presence", "mtdblock_presence")
ZERO_COUNT_FIELDS = ("mtd_device_count", "mtd_partition_count")

CONFIG_KEYS = {
    "CONFIG_SCSI_UFS_MEDIATEK", "CONFIG_MTD", "CONFIG_MTD_BLOCK",
    "CONFIG_MTD_UBI",
}
UFS_CONFIG_VALUES = {"y", "m"}
# Simbolos MTD declarados tambem com presenca null, nunca y/m/n.
MTD_CONFIG_FIELDS = ("CONFIG_MTD", "CONFIG_MTD_BLOCK", "CONFIG_MTD_UBI")

COUNTER_KEYS = {"erase_ops", "write_ops", "discard_ops", "format_ops"}

OPERATION_KEYS = {"op", "target_kind", "mode"}
ALLOWED_OPS = {"classify_storage", "stat_metadata", "read_metadata"}
OPERATION_TARGET_KIND = "ufs_block"
OPERATION_MODE = "ro"
MAX_OPERATIONS = 16

PARTITION_KEYS = {"name", "kind"}
PARTITION_KIND = "ufs_block_partition"
# Nomes declarados (so rotulo de classificacao; nenhum caminho/alvo).
ALLOWED_PARTITIONS = {
    "boot", "init_boot", "vendor_boot", "dtbo", "vbmeta", "tee",
    "super", "userdata", "metadata", "misc", "persist", "modem",
    "dsp", "bluetooth", "preloader", "lk",
}
MAX_PARTITIONS = 32

# Ops proibidas, listadas para teste/documentacao: erase/write MTD,
# UBI, discard/format de bloco e o canal de query/escrita UFS.
FORBIDDEN_OPS = {
    "erase", "write", "flash", "flash_erase", "flash_eraseall",
    "flashcp", "nandwrite", "nanddump", "mtd_debug", "memerase",
    "memwrite", "ubiattach", "ubidetach", "ubiformat", "ubimkvol",
    "ubirmvol", "ubiupdatevol", "blkdiscard", "discard", "trim",
    "fstrim", "format", "provision", "ioctl", "rpmb_write",
    "set_attribute", "set_flag", "query", "sg_raw", "dd",
    "mkfs", "mount_rw", "remount_rw",
}

# Chaves proibidas em qualquer profundidade: conteudo/chave/serial,
# caminho/no de dispositivo e geometria MTD (eraseblock/OOB nao
# existe sobre LUN UFS; declarar e prova de modelo errado).
FORBIDDEN_KEYS = {
    "content", "data", "base64", "hex", "payload", "serial",
    "rpmb_key", "auth_key", "crypto_key", "key", "password",
    "path", "device_path", "devnode", "device_node", "target_path",
    "erasesize", "eraseblock_size", "erase_block_size", "writesize",
    "oobsize", "oob_size", "subpage_size", "peb_size", "leb_size",
    "mtd_index", "mtd_name", "ubi_volume", "command", "shell",
    "execute", "exec",
}
