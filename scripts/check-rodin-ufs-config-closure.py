#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fechamento config UFS MT6899 entre 3 fontes (NAO-FLASHABLE, HW=0).

Furo que os gates UFS vizinhos nao veem (vigia 29/12 lane7):
check-rodin-ufs-binding.py e check-rodin-ufs-failclosed.py leem o
defconfig (MEDIATEK/BSG/PHY/BLK_DEV_SD off) e o DTS;
check-rodin-ufs-object-symbol.py le defconfig+fragmento (4 OFF) e o
mini-build; check-rodin-storage-guard.py le DTS + ban-list propria.
NENHUM le scripts/ci/resolved-config-allowlist.txt, e nenhum pina
os drivers UFS de plataforma estrangeiros
SCSI_UFS_CDNS_PLATFORM / SCSI_UFS_DWC_TC_PLATFORM no fragmento
rodin-73-ufs-mt6899.config (off explicito so no defconfig: um merge
do fragmento sobre outra base reabriria host UFS generico mesmo com
MEDIATEK/PHY/BSG off -- o mesmo risco que o fragmento ja documenta
para BLK_DEV_SD). CHR_DEV_SG (/dev/sg* passthrough SCSI, caminho
alternativo ao SCSI_UFS_BSG ja banido) nao aparece em fonte alguma:
ausencia hoje e off por default, mas =y/=m em qualquer fonte tem
que reprovar, nunca passar despercebido.

Este gate amarra, fail-closed, so lendo texto:
  1. OFF7 = MEDIATEK, BSG, PHY_MTK_UFS, BLK_DEV_SD, MT6899_GATE,
     CDNS_PLATFORM, DWC_TC_PLATFORM: "# CONFIG_X is not set"
     exatamente 1x no defconfig E exatamente 1x no fragmento
     (conjunto identico nas duas fontes, sem duplicar nem sumir);
  2. nenhum OFF7 nem CHR_DEV_SG aparece =y/=m (nem duplicado) em
     defconfig, fragmento ou resolved-config-allowlist.txt --
     allowlist e a foto do config resolvido: OFF7 ligado nela =
     config resolvido divergiu do defconfig auditado, FAIL;
  3. CHR_DEV_SG tambem nao pode estar pinado off numa fonte e
     ligado noutra (regra 2 cobre; pin off explicito e aceito).
Arquivo ausente, linha duplicada ou qualquer duvida = FAIL.
Nao le DTS, nao le driver, nao toca dispositivo/UFS/GPT.
Passar nao autoriza flash/reboot/slot nem sobe placar (HW=0).
"""
import argparse
import pathlib
import re
import sys

OFF7 = ("SCSI_UFS_MEDIATEK", "SCSI_UFS_BSG", "PHY_MTK_UFS",
        "BLK_DEV_SD", "SCSI_UFS_MT6899_GATE",
        "SCSI_UFS_CDNS_PLATFORM", "SCSI_UFS_DWC_TC_PLATFORM")
NEVER_ON = OFF7 + ("CHR_DEV_SG",)
SOURCES = {
    "defconfig": "arch/arm64/configs/rodin_defconfig",
    "fragmento": "arch/arm64/configs/rodin-73-ufs-mt6899.config",
    "allowlist": "scripts/ci/resolved-config-allowlist.txt",
}


def states(text, sym):
    """Lista de estados de CONFIG_<sym>: 'y', 'm', 'n' ou valor cru."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line == f"# CONFIG_{sym} is not set":
            out.append("n")
        else:
            m = re.fullmatch(rf"CONFIG_{sym}=(.+)", line)
            if m:
                out.append(m.group(1).strip().strip('"'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parent.parent))
    root = pathlib.Path(ap.parse_args().root)
    errs, text = [], {}
    for name, rel in SOURCES.items():
        path = root / rel
        if not path.is_file():
            errs.append(f"ausente: {rel}")
        else:
            text[name] = path.read_text(errors="strict")
    if errs:
        print("\n".join("FAIL " + e for e in errs), file=sys.stderr)
        return 1
    for sym in NEVER_ON:
        for name in SOURCES:
            st = states(text[name], sym)
            if len(st) > 1:
                errs.append(f"{name}: CONFIG_{sym} duplicado {st}")
            elif st and st[0] != "n":
                errs.append(f"{name}: CONFIG_{sym}={st[0]} (nunca on)")
    for sym in OFF7:
        for name in ("defconfig", "fragmento"):
            if states(text[name], sym) != ["n"]:
                errs.append(
                    f"{name}: CONFIG_{sym} sem pin off exato 1x "
                    f"(estados={states(text[name], sym)})")
    if errs:
        print("\n".join("FAIL " + e for e in errs), file=sys.stderr)
        return 1
    print("OK ufs-config-closure: OFF7 pinado defconfig=fragmento, "
          "allowlist sem OFF7/CHR_DEV_SG on (HW=0, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
