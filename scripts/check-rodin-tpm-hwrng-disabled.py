#!/usr/bin/env python3
"""TPM estrangeiro/HWRNG fail-closed (rodin 7.3, NAO-FLASHABLE, HW=0).

Furo: rodin_defconfig+seed-off.config ligavam TCG_TPM=y + TIS/CR50
(Google)/Infineon sem nenhum no TPM nos mt6899*.dts/.dtsi, e
CONFIG_HW_RANDOM_TPM nem aparecia: no Kconfig pinado
(drivers/char/tpm/Kconfig) ele e `default y` com
`depends on TCG_TPM && HW_RANDOM`, e ambos estavam =y -- provider
hwrng estrangeiro ligava invisivel, sem pin e sem checker.
Sem compatible/reg TPM medido no MT6899 nao se inventa no: desliga
tudo e pina `# CONFIG_X is not set` (o pin explicito vence o
`default y` e o mini-build reprova se select/default religar).
Religar exige, na mesma mudanca: no DTS medido + driver + este pin.
"""
import argparse
import pathlib
import re
import sys

OFF = [
    "CONFIG_TCG_TPM", "CONFIG_TCG_TIS", "CONFIG_TCG_TIS_SPI",
    "CONFIG_TCG_TIS_SPI_CR50", "CONFIG_TCG_TIS_I2C_CR50",
    "CONFIG_TCG_TIS_I2C_INFINEON", "CONFIG_HW_RANDOM_TPM",
]
ON = ["CONFIG_HW_RANDOM=y", "CONFIG_HW_RANDOM_VIRTIO=y"]
CFG_LINE = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.+)$")
CFG_OFF = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")
# compatible e lista de strings: o token proibido pode estar em
# qualquer posicao (ex.: "mediatek,foo", "infineon,slb9670"), nao
# so na primeira -- olhar so a 1a string era fail-open.
DTS_BAD = re.compile(
    r"compatible\s*=\s*(?:\"[^\"]*\"\s*,\s*)*"
    r"\"[^\"]*(?:tpm|cr50|infineon)[^\"]*\"", re.I)


def parse_config(path, errors):
    seen = {}
    for lineno, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.strip()
        m = CFG_LINE.match(line) or CFG_OFF.match(line)
        if m:
            sym = m.group(1)
            if sym in seen:
                errors.append(f"{path.name}:{lineno}: {sym} duplicado")
            seen[sym] = line
        elif line.startswith("CONFIG_") or line.startswith("# CONFIG_"):
            errors.append(f"{path.name}:{lineno}: linha malformada: {line!r}")
    return seen


def check(root):
    errors = []
    cfgdir = root / "arch/arm64/configs"
    for name in ("rodin_defconfig", "seed-off.config"):
        path = cfgdir / name
        if not path.is_file():
            errors.append(f"{name}: ausente")
            continue
        seen = parse_config(path, errors)
        for sym in OFF:
            want = f"# {sym} is not set"
            if seen.get(sym) != want:
                errors.append(
                    f"{name}: {sym}={seen.get(sym)!r}, esperado {want!r}")
        for line in ON:
            sym = line.split("=")[0]
            if seen.get(sym) != line:
                errors.append(
                    f"{name}: {sym}={seen.get(sym)!r}, esperado {line!r}")
    frags = sorted(cfgdir.glob("rodin-73-*.config"))
    if not frags:
        errors.append("nenhum fragmento rodin-73-*.config encontrado")
    for frag in frags:
        seen = parse_config(frag, errors)
        for sym in OFF:
            if sym in seen and seen[sym] != f"# {sym} is not set":
                errors.append(f"{frag.name}: religa {seen[sym]!r}")
    dtsdir = root / "arch/arm64/boot/dts/mediatek"
    dts = sorted(dtsdir.glob("mt6899*.dts")) + \
        sorted(dtsdir.glob("mt6899*.dtsi"))
    if not dts:
        errors.append("nenhum mt6899*.dts/.dtsi encontrado")
    for path in dts:
        text = re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S)
        text = re.sub(r"//[^\n]*", "", text)
        for m in DTS_BAD.finditer(text):
            errors.append(f"{path.name}: no TPM estrangeiro: {m.group(0)}")
    return errors, len(frags), len(dts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    errors, nfrags, ndts = check(pathlib.Path(args.root))
    if errors:
        for e in errors:
            print(f"FAIL tpm/hwrng: {e}", file=sys.stderr)
        return 1
    print(f"tpm/hwrng OK: {len(OFF)} OFF pinados, {nfrags} fragmentos "
          f"limpos, {ndts} DTS sem no tpm/cr50/infineon")
    return 0


if __name__ == "__main__":
    sys.exit(main())
