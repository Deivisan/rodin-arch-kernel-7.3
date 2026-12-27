#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes lane28: objeto UFS + simbolo exato (HW=0).

Normal PASS; mutantes (a) objeto removido/renomeado em
OBJECTS, (b) simbolo substring/sufixo/outro driver no nm,
(c) CONFIG UFS flipado =y, (d) relatorio afirmando Image/
provada a partir de compile-only -- todos FAIL. Fixtures sao
texto sintetico de logica; nao provam objeto real nem HW.
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-ufs-object-symbol.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)

MB_OK = """OBJECTS=(
\tdrivers/ufs/host/ufs-mt6899.o
\tdrivers/usb/host/rodin-mt6899-usb.o
)
"llvm-nm$LLVM_SUFFIX" "$UFS_OBJ" | \\
\tgrep -Eq '^[0-9a-f]+ [tT] ufs_mt6899_probe$'
"""
CFG_OK = "\n".join(f"# CONFIG_{s} is not set" for s in chk.OFF)
NM_OK = "0000000000000000 t ufs_mt6899_probe\n" \
        "0000000000000010 d ufs_mt6899_driver\n"

casos = [
    ("normal mini-build", chk.check_mini_build(MB_OK), True),
    ("normal config", chk.check_config("c", CFG_OK, chk.OFF), True),
    ("normal nm exato", chk.check_nm(NM_OK), True),
    ("normal report honesto", chk.check_report(
        "objeto compile-only, nao entra no Image, HW=0"), True),
    # (a) remover/renomear objeto
    ("mut-a objeto removido", chk.check_mini_build(
        MB_OK.replace("\tdrivers/ufs/host/ufs-mt6899.o\n", "")),
     False),
    ("mut-a objeto renomeado", chk.check_mini_build(
        MB_OK.replace("ufs-mt6899.o", "ufs-mt6899-v2.o")), False),
    ("mut-a outro ufs contado", chk.check_mini_build(
        MB_OK.replace("rodin-mt6899-usb.o", "ufs-mediatek.o")),
     False),
    # (b) substring / sufixo / outro driver
    ("mut-b nm substring", chk.check_nm(
        "0000 t ufs_mt6899_probe_extra\n"), False),
    ("mut-b nm sufixo isra", chk.check_nm(
        "0000 t ufs_mt6899_probe.isra.0\n"), False),
    ("mut-b nm outro driver", chk.check_nm(
        "0000 t ufshcd_probe\n"), False),
    ("mut-b nm vazio", chk.check_nm(""), False),
    ("mut-b assert substring", chk.check_mini_build(
        MB_OK.replace(
            "grep -Eq '^[0-9a-f]+ [tT] ufs_mt6899_probe$'",
            'grep -q ufs_mt6899_probe')), False),
    # (c) flip CONFIG
    ("mut-c gate =y", chk.check_config(
        "c", CFG_OK.replace(
            "# CONFIG_SCSI_UFS_MT6899_GATE is not set",
            "CONFIG_SCSI_UFS_MT6899_GATE=y"), chk.OFF), False),
    ("mut-c mediatek =m", chk.check_config(
        "c", CFG_OK + "\nCONFIG_SCSI_UFS_MEDIATEK=m\n", chk.OFF),
     False),
    # (d) exagero
    ("mut-d report Image", chk.check_report(
        "ufs-mt6899.o linkado no Image"), False),
    ("mut-d report provada", chk.check_report(
        "ufs:build provada pelo mini-build"), False),
    ("mut-d report HW=1", chk.check_report("HW=1"), False),
]

def main():
    falhas = 0
    for nome, erros, quer_pass in casos:
        ok = (not erros) == quer_pass
        print(f"{'PASS' if ok else 'FAIL'} {nome}: {erros or 'sem erro'}")
        falhas += 0 if ok else 1
    print(f"{len(casos) - falhas}/{len(casos)} casos")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
