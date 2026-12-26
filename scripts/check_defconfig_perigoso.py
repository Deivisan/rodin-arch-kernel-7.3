#!/usr/bin/env python3
"""Lane 07 metodologia 7.3: checker fail-closed de familias perigosas.

NAO-FLASHABLE, HW=0. Sem simbolo inventado: lista = simbolos observados
em rodin_defconfig (snapshot 1501 linhas/1465 simbolos; re-medido na lane).

Modos:
  --seed FILE     exige "# CONFIG_X is not set" explicito p/ todos os 36
                  conhecidos (KEXEC*, MAGIC_SYSRQ, SCSI_UFS_BSG, MTD*,
                  NVMEM_MTK_EFUSE, DEBUG_FS/*_DEBUGFS, CORESIGHT*,
                  KALLSYMS_ALL) e nenhum perigoso =y/=m/valor.
                  Lane1815: debugfs+CoreSight (STM/CPU_DEBUG/CTI/TMC)
                  expoem trace/debug de HW e KALLSYMS_ALL vaza enderecos
                  (anula RANDOMIZE_BASE); estavam =y/=m na main e o
                  checker nao cobria as familias (PASS falso).
  --regen FILE    savedefconfig omite default n: ausencia ok, mas qualquer
                  perigoso ligado (y/m/valor) ou duplicado = FAIL.
  --fragments DIR opcional: divergencia estrita fragmento x --seed/--regen
                  (mesmo simbolo, valor diferente) = FAIL (fonte unica).
Exit 0=PASS, 1=FAIL, 2=uso/IO. Duplicado e linha CONFIG malformada = FAIL.
"""
import argparse, pathlib, re, sys

CORE = ["KEXEC", "KEXEC_FILE", "MAGIC_SYSRQ", "SCSI_UFS_BSG",
        "MTD", "NVMEM_MTK_EFUSE"]
# Sub-simbolos MTD observados na base (snapshot + re-medicao).
MTD_SUB = ["MTD_BLOCK", "MTD_CFI", "MTD_CFI_ADV_OPTIONS", "MTD_CFI_INTELEXT",
           "MTD_CFI_AMDSTD", "MTD_CFI_STAA", "MTD_PHYSMAP", "MTD_PHYSMAP_OF",
           "MTD_DATAFLASH", "MTD_SST25L", "MTD_RAW_NAND",
           "MTD_NAND_DENALI_DT", "MTD_NAND_BRCMNAND", "MTD_SPI_NAND",
           "MTD_SPI_NOR", "MTD_UBI", "MTD_HYPERBUS"]
# Lane1815: observados ligados na main 0a52ed0 (DEBUG_FS=y,
# PTDUMP_STAGE2_DEBUGFS=y, KALLSYMS_ALL=y, CORESIGHT* =m, PMU =m).
DEBUG_SUB = ["DEBUG_FS", "PTDUMP_STAGE2_DEBUGFS", "KALLSYMS_ALL",
             "CORESIGHT", "CORESIGHT_LINK_AND_SINK_TMC", "CORESIGHT_CATU",
             "CORESIGHT_SINK_TPIU", "CORESIGHT_SINK_ETBV10",
             "CORESIGHT_STM", "CORESIGHT_CPU_DEBUG", "CORESIGHT_CTI",
             "ARM_CORESIGHT_PMU_ARCH_SYSTEM_PMU",
             "NVIDIA_CORESIGHT_PMU_ARCH_SYSTEM_PMU"]
KNOWN = CORE + MTD_SUB + DEBUG_SUB  # 36

def is_danger(sym):
    return (sym.startswith("KEXEC") or sym == "MAGIC_SYSRQ"
            or sym == "SCSI_UFS_BSG" or sym == "MTD"
            or sym.startswith("MTD_") or sym == "NVMEM" or sym.startswith("NVMEM_")
            or sym.startswith("EEPROM_")
            or sym == "DEBUG_FS" or sym.endswith("_DEBUGFS")
            or "CORESIGHT" in sym or sym == "KALLSYMS_ALL")

def parse(path):
    """Retorna (dict, erros). Fail-closed: duplicado/malformado = erro."""
    d, errs = {}, []
    for i, line in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.*)$", line)
        n = re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m:
            sym, val = m.group(1), m.group(2)
        elif n:
            sym, val = n.group(1), "n"
        elif line.startswith("CONFIG_") or line.startswith("# CONFIG_"):
            errs.append(f"{path}:{i}: malformada: {line!r}")
            continue
        else:
            continue
        if sym in d:
            errs.append(f"{path}:{i}: duplicado CONFIG_{sym}")
        d[sym] = val
    return d, errs

def check(path, seed_mode):
    d, errs = parse(path)
    for sym, val in sorted(d.items()):
        if is_danger(sym) and val != "n":
            errs.append(f"PERIGOSO LIGADO CONFIG_{sym}={val}")
    if seed_mode:
        for sym in KNOWN:
            if d.get(sym) != "n":
                errs.append(f"seed sem off explicito CONFIG_{sym} "
                            f"(valor={d.get(sym, 'AUSENTE')})")
    return d, errs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed")
    ap.add_argument("--regen")
    ap.add_argument("--fragments", help="dir com rodin-73-*.config")
    a = ap.parse_args()
    if bool(a.seed) == bool(a.regen):
        print("uso: exatamente um de --seed/--regen", file=sys.stderr)
        return 2
    path = a.seed or a.regen
    try:
        d, errs = check(path, seed_mode=bool(a.seed))
    except OSError as e:
        print(f"FAIL io: {e}")
        return 2
    if a.fragments:
        for f in sorted(pathlib.Path(a.fragments).glob("rodin-73-*.config")):
            fd, ferrs = parse(f)
            errs += ferrs
            for sym, val in sorted(fd.items()):
                if is_danger(sym) and val != "n":
                    errs.append(f"{f.name}: PERIGOSO LIGADO CONFIG_{sym}={val}")
                if sym in d and d[sym] != val:
                    errs.append(f"divergencia {f.name} CONFIG_{sym}: "
                                f"fonte={d[sym]} fragmento={val}")
    if errs:
        print(f"FAIL {path} ({len(errs)} erros)")
        for e in errs:
            print(" ", e)
        return 1
    print(f"PASS {path} simbolos={len(d)} perigosos_on=0 "
          f"modo={'seed' if a.seed else 'regen'}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
