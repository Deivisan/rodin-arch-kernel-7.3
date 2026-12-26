#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Crypto/HWRNG rodin (MT6899) fail-closed -- NAO-FLASHABLE, HW=0.

Furo que fecha (main 0a52ed093fb8): rodin_defconfig ligava, como =m,
drivers de crypto/HWRNG de outro SoC (HiSilicon TRNG/SEC2/ZIP/HPRE,
ARM CCREE/CCTRNG) e CONFIG_TEE/OPTEE=y + AF_ALG (CRYPTO_USER/
USER_API_RNG/BENCHMARK), mas nenhum mt6899*.dts/.dtsi descreve no
crypto/rng/tee -- ou seja, modulo morto compilado no mini-build sem
hardware que o vincule, e superficie AF_ALG/TEE sem consumidor.
Sem endereco/compatible MT6899 medido, nao se inventa no TRNG:
desliga-se tudo e o pin explicito "# CONFIG_X is not set" faz o
mini-build reprovar se o Kconfig religar por select/default.

Mantido de proposito: HW_RANDOM+VIRTIO (entropia do QEMU smoke) e o
crypto de software do FBE (ADIANTUM/HCTR2/CHACHA20POLY1305).
Religar qualquer OFF exige, na mesma mudanca: no DTS com
compatible/reg medidos, driver portado e remocao do pin aqui.
"""
import argparse
import pathlib
import re
import sys

OFF = [
    "CONFIG_HW_RANDOM_HISI_TRNG", "CONFIG_HW_RANDOM_CCTRNG",
    "CONFIG_TEE", "CONFIG_OPTEE",
    "CONFIG_CRYPTO_USER", "CONFIG_CRYPTO_BENCHMARK",
    "CONFIG_CRYPTO_USER_API_RNG", "CONFIG_CRYPTO_DEV_CCREE",
    "CONFIG_CRYPTO_DEV_HISI_SEC2", "CONFIG_CRYPTO_DEV_HISI_ZIP",
    "CONFIG_CRYPTO_DEV_HISI_HPRE",
]
ON = ["CONFIG_HW_RANDOM=y", "CONFIG_HW_RANDOM_VIRTIO=y",
      "CONFIG_CRYPTO_ADIANTUM=y", "CONFIG_CRYPTO_HCTR2=y",
      "CONFIG_CRYPTO_CHACHA20POLY1305=y"]
# Compatible de crypto/rng/tee estrangeiro ou inventado no DTS, e
# seed fixa no chosen (entropia/KASLR inventada = fail-open).
DTS_FORBIDDEN = re.compile(
    r'"[^"]*(hisi|ccree|linaro,optee|arm,ffa)[^"]*"'
    r'|"mediatek,[^"]*(rng|trng|crypto)[^"]*"'
    r'|\b(kaslr-seed|rng-seed)\b', re.I)
CFG_LINE = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.+)$")
CFG_OFF = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def parse_cfg(path, errors):
    """Retorna {simbolo: valor|None}; duplicado/malformado = erro."""
    seen = {}
    if not path.is_file() or path.stat().st_size == 0:
        errors.append(f"ausente/vazio: {path}")
        return seen
    for n, line in enumerate(path.read_text().splitlines(), 1):
        m = CFG_LINE.match(line) or CFG_OFF.match(line)
        if m:
            sym = m.group(1)
            if sym in seen:
                errors.append(f"{path.name}:{n} simbolo duplicado {sym}")
            seen[sym] = m.group(2) if m.re is CFG_LINE else None
        elif line.startswith("CONFIG_") or line.startswith("# CONFIG_"):
            errors.append(f"{path.name}:{n} linha malformada: {line!r}")
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = pathlib.Path(ap.parse_args().root)
    errors = []
    cfgdir = root / "arch/arm64/configs"
    for name in ("rodin_defconfig", "seed-off.config"):
        seen = parse_cfg(cfgdir / name, errors)
        for sym in OFF:
            if sym not in seen:
                errors.append(f"{name}: pin ausente '# {sym} is not set'")
            elif seen[sym] is not None:
                errors.append(f"{name}: {sym}={seen[sym]} (sem no MT6899)")
        for line in ON:
            sym, val = line.split("=")
            if seen.get(sym) != val:
                errors.append(f"{name}: {line} ausente/alterado")
    # Fragmento nao pode religar por tras do defconfig.
    frags = sorted(cfgdir.glob("rodin-73-*.config"))
    if not frags:
        errors.append("nenhum fragmento rodin-73-*.config (root errado?)")
    for frag in frags:
        seen = parse_cfg(frag, errors)
        for sym in OFF:
            if seen.get(sym) is not None:
                errors.append(f"{frag.name}: religa {sym}={seen[sym]}")
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    dts = sorted(dtsdir.glob("mt6899*.dts")) + sorted(dtsdir.glob("mt6899*.dtsi"))
    if not dts:
        errors.append("nenhum mt6899*.dts/.dtsi (root errado?)")
    for f in dts:
        text = re.sub(r"/\*.*?\*/", "", f.read_text(), flags=re.S)
        text = re.sub(r"//[^\n]*", "", text)
        for m in DTS_FORBIDDEN.finditer(text):
            errors.append(f"{f.name}: crypto/rng/tee proibido: {m.group(0)}")
    if errors:
        print("FAIL crypto/hwrng fail-closed:", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1
    print(f"crypto/hwrng OK: {len(OFF)} OFF pinados, {len(frags)} "
          f"fragmentos limpos, {len(dts)} DTS sem no crypto/rng/tee")
    return 0


if __name__ == "__main__":
    sys.exit(main())
