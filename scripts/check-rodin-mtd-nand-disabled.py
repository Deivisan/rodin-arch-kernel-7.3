#!/usr/bin/env python3
# Fail-closed: MTD/NAND/NOR/UBI no rodin (MT6899), Linux 7.3.
# NAO-FLASHABLE, HW=0. O rodin boota de UFS (mt6899-storage.dtsi,
# tudo disabled); nao ha NAND/NOR no board. Os pins "# CONFIG_MTD*
# is not set" do rodin_defconfig eram a unica trava, e o mini-build
# so confere linha presente: apagar os pins (ex.: savedefconfig,
# que descarta default-off) passava verde e um select/fragmento
# futuro ligava MTD sem ninguem ver. Aqui pin ausente/duplicado,
# qualquer CONFIG_MTD*/NAND/UBI/JFFS2/SPI_MEM =y/=m em qualquer
# arquivo de arch/arm64/configs/, ou compatible MTD/NAND/SPI-NOR
# em qualquer mt6899*.dts[i] e FAIL. Zero escrita em UFS/flash.
# Uso: check-rodin-mtd-nand-disabled.py [--root DIR]
# Exit 0 = PASS, 1 = FAIL com motivos, 2 = uso/IO.
import pathlib
import re
import sys

DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
CONFIGS_DIR = "arch/arm64/configs"
DTS_DIR = "arch/arm64/boot/dts/mediatek"

# Pins que tem que existir exatamente 1x, off, no rodin_defconfig.
PINNED_OFF = [
    "MTD", "MTD_BLOCK", "MTD_CFI", "MTD_CFI_ADV_OPTIONS",
    "MTD_CFI_INTELEXT", "MTD_CFI_AMDSTD", "MTD_CFI_STAA",
    "MTD_PHYSMAP", "MTD_PHYSMAP_OF", "MTD_DATAFLASH", "MTD_SST25L",
    "MTD_RAW_NAND", "MTD_NAND_DENALI_DT", "MTD_NAND_BRCMNAND",
    "MTD_SPI_NAND", "MTD_SPI_NOR", "MTD_UBI", "MTD_HYPERBUS",
    "UBIFS_FS",
]
# Familia proibida ligada (=y/=m) em qualquer config/fragmento.
BANNED_ON = re.compile(
    r"^CONFIG_(MTD[A-Z0-9_]*|UBIFS_FS|JFFS2_FS|SPI_MEM)=[ym]$")
BANNED_COMPAT = re.compile(
    r'compatible\s*=\s*"[^"]*(mtd|nand|spi-nor|spi_nor)[^"]*"', re.I)


def strip_dts_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check(defconfig_text, configs, dts_files):
    """configs/dts_files: {nome: texto}. Retorna lista de erros."""
    errs = []
    if "NAO-FLASHABLE" not in defconfig_text:
        errs.append("rodin_defconfig sem selo NAO-FLASHABLE")
    lines = defconfig_text.splitlines()
    for sym in PINNED_OFF:
        pin = "# CONFIG_%s is not set" % sym
        n = lines.count(pin)
        if n != 1:
            errs.append("pin %r aparece %dx (esperado 1x): "
                        "apagar pin nao pode passar" % (pin, n))
    if not configs:
        errs.append("nenhum arquivo em %s conferido" % CONFIGS_DIR)
    for name, text in sorted(configs.items()):
        for ln in text.splitlines():
            if BANNED_ON.match(ln.strip()):
                errs.append("%s: %s ligado (MTD/NAND proibido, "
                            "rodin e UFS disabled)" % (name, ln.strip()))
    if not dts_files:
        errs.append("nenhum mt6899*.dts[i] conferido em %s" % DTS_DIR)
    for name, text in sorted(dts_files.items()):
        for m in BANNED_COMPAT.finditer(strip_dts_comments(text)):
            errs.append("%s: compatible MTD/NAND proibido: %s"
                        % (name, m.group(0)))
    return errs


def main(argv):
    root = pathlib.Path(__file__).resolve().parent.parent
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = pathlib.Path(argv[1])
    elif argv:
        print("uso: check-rodin-mtd-nand-disabled.py [--root DIR]",
              file=sys.stderr)
        return 2
    try:
        defconfig = (root / DEFCONFIG).read_text(errors="strict")
        configs = {p.name: p.read_text(errors="strict")
                   for p in sorted((root / CONFIGS_DIR).iterdir())
                   if p.is_file()}
        dts = {p.name: p.read_text(errors="strict")
               for p in sorted((root / DTS_DIR).glob("mt6899*.dts*"))
               if p.is_file()}
    except OSError as e:
        print("FAIL mtd-nand: leitura: %s" % e, file=sys.stderr)
        return 1
    errs = check(defconfig, configs, dts)
    if errs:
        for e in errs:
            print("FAIL mtd-nand: %s" % e, file=sys.stderr)
        return 1
    print("mtd-nand OK: %d pins off, %d configs, %d dts sem MTD/NAND "
          "(NAO-FLASHABLE)" % (len(PINNED_OFF), len(configs), len(dts)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
