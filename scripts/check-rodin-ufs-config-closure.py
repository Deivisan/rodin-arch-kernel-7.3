#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fechamento config UFS MT6899 anti-decoy (NAO-FLASHABLE, HW=0).

Este gate tinha parser proprio (states(): strip + splitlines +
regex CONFIG_X=(.+)) mais fraco que o parser unico do repo
(scripts/rodin_defconfig_parse.py, que se declara o UNICO parser
de defconfig/seed/fragmentos) e so lia 3 fontes. Medido em
5ba6784, 10 mutantes decoy passavam neste gate (rc=0) com
CONFIG_SCSI_UFS_MEDIATEK sem pin off canonico ou ligado fora
das 3 fontes:

  pin com fronteira exotica \\f / CRLF / espaco inicial / sem
  newline final (splitlines+strip creditava pin que o kconfig
  nao casa: unset exige a linha exata '# CONFIG_X is not set'),
  'CONFIG_X =y' ao lado do pin e na allowlist (regex nao via),
  'CONFIG_X=n' e 'CONFIG_X="n"' creditados como off (forma que
  savedefconfig nunca emite), flip =y em outro fragmento
  rodin-73-*.config e no seed-off.config (fontes nao lidas).

Outros gates (fonte-unica/espelho) pegam parte disso, mas gate
UFS que credita decoy nao e prova: quem audita so este checker
conclui "MEDIATEK off" de pin invisivel ao kconfig. Correcao
sem tocar storage/driver/defconfig: reusar o parser unico
(gramatica canonica, fronteira exotica, BOM, newline final,
quase-not-set, =n literal, duplicado/conflito = finding) e
cobrar o conjunto OFF em TODA fonte de config:

  1. OFF7 = MEDIATEK, BSG, PHY_MTK_UFS, BLK_DEV_SD, MT6899_GATE,
     CDNS_PLATFORM, DWC_TC_PLATFORM: pin '# CONFIG_X is not set'
     exato no defconfig, no fragmento UFS E no seed-off.config
     (espelho de regeneracao; sem ele o pin some na regen);
  2. nenhum OFF7 nem CHR_DEV_SG (/dev/sg* passthrough) aparece
     com valor != n em NENHUMA fonte: defconfig, seed-off,
     qualquer rodin-73-*.config ou resolved-config-allowlist
     (foto do resolvido: ligado nela = divergiu do auditado);
  3. arquivo fora do canon em arch/arm64/configs/ (extra.config
     e afins) = fonte paralela invisivel = FAIL, e qualquer
     finding do parser unico em fonte lida = FAIL.
Arquivo ausente, linha duplicada ou qualquer duvida = FAIL.
Nao le DTS, nao le driver, nao toca dispositivo/UFS/GPT.
Passar nao autoriza flash/reboot/slot nem sobe placar (HW=0).
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
try:
    from rodin_defconfig_parse import parse, unknown_sources
except ImportError as exc:  # sem parser unico nao ha prova: FAIL
    print(f"FAIL parser unico ausente: {exc}", file=sys.stderr)
    sys.exit(1)

OFF7 = ("SCSI_UFS_MEDIATEK", "SCSI_UFS_BSG", "PHY_MTK_UFS",
        "BLK_DEV_SD", "SCSI_UFS_MT6899_GATE",
        "SCSI_UFS_CDNS_PLATFORM", "SCSI_UFS_DWC_TC_PLATFORM")
NEVER_ON = OFF7 + ("CHR_DEV_SG",)
PIN_SOURCES = ("rodin_defconfig", "rodin-73-ufs-mt6899.config",
               "seed-off.config")
ALLOWLIST = "scripts/ci/resolved-config-allowlist.txt"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parent.parent))
    root = pathlib.Path(ap.parse_args().root)
    cfg = root / "arch/arm64/configs"
    errs, parsed = [], {}
    if not cfg.is_dir():
        print(f"FAIL ausente: {cfg}", file=sys.stderr)
        return 1
    names = sorted(p.name for p in cfg.iterdir() if p.is_file())
    errs.extend(unknown_sources(names))
    for name in PIN_SOURCES:
        if name not in names:
            errs.append(f"ausente: arch/arm64/configs/{name}")
    sources = [(name, cfg / name) for name in names]
    sources.append((ALLOWLIST, root / ALLOWLIST))
    for label, path in sources:
        if not path.is_file():
            errs.append(f"ausente: {label}")
            continue
        findings = []
        try:
            # Bytes, nao read_text: universal-newlines traduziria
            # CRLF p/ \n e o pin '# CONFIG_X is not set\r' (que o
            # kconfig nao casa) voltaria a ser creditado -- decoy
            # que escapava ate do parser unico via read_text.
            text = path.read_bytes().decode("utf-8", "strict")
        except (OSError, UnicodeDecodeError) as exc:
            errs.append(f"{label}: leitura falhou: {exc}")
            continue
        entries = parse(text, label, findings)
        errs.extend(findings)
        parsed[label] = dict(entries)
    for sym in NEVER_ON:
        for label, values in parsed.items():
            val = values.get(f"CONFIG_{sym}")
            if val is not None and val != "n":
                errs.append(f"{label}: CONFIG_{sym}={val} (nunca on)")
    for sym in OFF7:
        for name in PIN_SOURCES:
            if name in parsed and \
                    parsed[name].get(f"CONFIG_{sym}") != "n":
                errs.append(
                    f"{name}: CONFIG_{sym} sem pin off exato "
                    f"(valor={parsed[name].get(f'CONFIG_{sym}')!r})")
    if errs:
        print("\n".join("FAIL " + e for e in errs), file=sys.stderr)
        return 1
    print("OK ufs-config-closure: OFF7 pinado "
          "defconfig=fragmento=seed, nenhuma fonte "
          f"({len(names)} configs+allowlist) com OFF7/CHR_DEV_SG on, "
          "parser unico sem finding (HW=0, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
