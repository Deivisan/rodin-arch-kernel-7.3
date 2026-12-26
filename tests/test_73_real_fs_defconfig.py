"""Filesystems de boot ext4/f2fs/erofs fail-closed (NAO-FLASHABLE, HW=0).

Le os arquivos que o CI consome: pin no rodin_defconfig E assert no
.config resolvido dentro do scripts/ci/mini-build.sh. Feature que
vive so de default/select do Kconfig (EROFS_FS_ZIP, F2FS_FS_LZ4,
inline-crypt) sumir nao pode deixar o CI verde com mount quebrado.
DEFLATE/ZSTD do EROFS tem default n no pin v7.3.11: sem pin, imagem
comprimida nesses layouts nao monta.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
MINI_BUILD = ROOT / "scripts/ci/mini-build.sh"

# Boot: root/userdata/system montam antes de modulo existir => =y.
PINS = (
    "CONFIG_EXT4_FS=y", "CONFIG_EXT4_FS_POSIX_ACL=y",
    "CONFIG_EXT4_FS_SECURITY=y",
    "CONFIG_F2FS_FS=y", "CONFIG_F2FS_FS_XATTR=y",
    "CONFIG_F2FS_FS_POSIX_ACL=y", "CONFIG_F2FS_FS_SECURITY=y",
    "CONFIG_F2FS_FS_COMPRESSION=y", "CONFIG_F2FS_FS_LZO=y",
    "CONFIG_F2FS_FS_LZORLE=y", "CONFIG_F2FS_FS_LZ4=y",
    "CONFIG_F2FS_FS_LZ4HC=y", "CONFIG_F2FS_FS_ZSTD=y",
    "CONFIG_EROFS_FS=y", "CONFIG_EROFS_FS_XATTR=y",
    "CONFIG_EROFS_FS_POSIX_ACL=y", "CONFIG_EROFS_FS_SECURITY=y",
    "CONFIG_EROFS_FS_BACKED_BY_FILE=y", "CONFIG_EROFS_FS_ZIP=y",
    "CONFIG_EROFS_FS_ZIP_LZMA=y", "CONFIG_EROFS_FS_ZIP_DEFLATE=y",
    "CONFIG_EROFS_FS_ZIP_ZSTD=y", "CONFIG_EROFS_FS_PCPU_KTHREAD=y",
    "CONFIG_FS_ENCRYPTION=y", "CONFIG_FS_VERITY=y",
    "CONFIG_DM_VERITY=y",
)
# So existem via default/select: assert e no .config do mini-build.
ASSERTS_CONFIG = (
    "CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y",
    "CONFIG_BLK_INLINE_ENCRYPTION=y",
    "CONFIG_BLK_INLINE_ENCRYPTION_FALLBACK=y",
    "CONFIG_LZ4_DECOMPRESS=y", "CONFIG_ZSTD_DECOMPRESS=y",
    "CONFIG_XZ_DEC_MICROLZMA=y", "CONFIG_CRYPTO_AES_ARM64_CE_BLK=y",
)


class TestRealFsDefconfig(unittest.TestCase):
    def test_pins_built_in_unicos(self):
        lines = DEFCONFIG.read_text().splitlines()
        for pin in PINS:
            self.assertEqual(lines.count(pin), 1, pin)
            self.assertNotIn(pin[:-1] + "m", lines, pin + " nao pode ser =m")

    def test_mini_build_asserta_config_resolvido(self):
        text = MINI_BUILD.read_text()
        for sym in PINS + ASSERTS_CONFIG:
            self.assertIn(sym, text, sym + " sem assert no mini-build")
        self.assertIn("filesystem boot ausente no .config", text)


if __name__ == "__main__":
    unittest.main()
