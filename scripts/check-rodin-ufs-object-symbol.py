#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""UFS MT6899 object + exact-symbol assert -- NAO-FLASHABLE, HW=0.

Lane28: drivers/ufs/host/ufs-mt6899.o ja esta em OBJECTS do
mini-build (compile-only, CONFIG_SCSI_UFS_MT6899_GATE not set),
mas o loop pos-OBJECTS so fazia test -s + readelf AArch64: um
objeto vazio de simbolo, renomeado ou de outro driver passava
como "objeto OK", e um assert por substring ("ufs") casaria
qualquer simbolo. Este checker amarra, fail-closed:

  1. OBJECTS contem exatamente uma vez, como linha exata,
     drivers/ufs/host/ufs-mt6899.o (nem ausente, nem duplicado,
     nem outro objeto ufs* contado no lugar);
  2. o mini-build afirma o simbolo EXATO no objeto gerado via
     llvm-nm ancorado (^addr [tT] ufs_mt6899_probe$), sem
     assert por substring sobre o probe;
  3. nenhum flip: GATE/MEDIATEK/BSG/PHY_MTK_UFS seguem
     "# CONFIG_... is not set" no defconfig e no fragmento
     (SCSI_UFSHCD=y pre-existente nao e o gate MT6899);
  4. honestidade: relatorio/ledger passado com --report nao
     pode afirmar Image/linkado/provada/HW>0 a partir do
     mini-build compile-only (objeto fora da Image nunca e
     "provada"; teto de ufs:build e parcial).

Com --nm-output <arquivo> (saida de llvm-nm do objeto real do
mesmo SHA) exige a linha exata do simbolo; substring, sufixo
(.isra/.constprop) ou simbolo de outro driver = FAIL. Sem
--nm-output nao afirma objeto nenhum: so a fiacao estatica.
Passar nao autoriza flash/reboot/UFS-write nem sobe placar.
"""
import argparse
import re
import sys
from pathlib import Path

OBJ = "drivers/ufs/host/ufs-mt6899.o"
SYM = "ufs_mt6899_probe"
NM_LINE = re.compile(r"^[0-9a-f]+ [tT] " + SYM + r"$")
ASSERT_SNIPPET = ("grep -Eq '^[0-9a-f]+ [tT] ufs_mt6899_probe$'")
OFF = ("SCSI_UFS_MT6899_GATE", "SCSI_UFS_MEDIATEK",
       "SCSI_UFS_BSG", "PHY_MTK_UFS")
# Afirmacao de exagero a partir de compile-only. Negacoes
# ("nao entra no Image", "NAO-FLASHABLE", "HW=0") nao casam.
EXAGGERO = (
    re.compile(r"(?i)\b(linkado|na|no|dentro d[ao])\s+Image\b"),
    re.compile(r"(?i)ufs[^\n]{0,40}\bprovad[ao]\b"),
    re.compile(r"(?i)\bHW\s*=\s*[1-9]"),
    re.compile(r"(?i)flashable\s*=\s*(true|sim|1)\b"),
)


def check_mini_build(text):
    fails = []
    m = re.search(r"^OBJECTS=\(\n(.*?)^\)$", text, re.S | re.M)
    if not m:
        return ["mini-build: bloco OBJECTS ausente"]
    lines = [ln.strip() for ln in m.group(1).splitlines()
             if ln.strip() and not ln.strip().startswith("#")]
    if lines.count(OBJ) != 1:
        fails.append(f"OBJECTS: {OBJ} x{lines.count(OBJ)}, "
                     "quero exatamente 1 linha exata")
    outros = [ln for ln in lines
              if "ufs" in ln.lower() and ln != OBJ]
    if outros:
        fails.append(f"OBJECTS: outro objeto ufs contado: {outros}")
    if ASSERT_SNIPPET not in text:
        fails.append("mini-build: assert nm ancorado ausente "
                     f"({ASSERT_SNIPPET})")
    if "llvm-nm$LLVM_SUFFIX" not in text:
        fails.append("mini-build: llvm-nm$LLVM_SUFFIX ausente")
    # Substring sobre o probe fora do assert ancorado e do
    # negativo System.map ja existente (" $sym$") = furo.
    for ln in text.splitlines():
        if SYM in ln and "grep" in ln and "$'" not in ln \
                and '$"' not in ln and ASSERT_SNIPPET not in ln:
            fails.append(f"mini-build: assert substring: {ln.strip()}")
    return fails


def check_config(name, text, required):
    fails = []
    for sym in OFF:
        if re.search(rf"^CONFIG_{sym}=[ym]$", text, re.M):
            fails.append(f"{name}: CONFIG_{sym} flipado =y/m")
        if sym in required and \
                f"# CONFIG_{sym} is not set" not in text:
            fails.append(f"{name}: falta pin not-set de {sym}")
    return fails


def check_nm(text):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return ["nm: saida vazia (objeto nao provado)"]
    if not any(NM_LINE.match(ln) for ln in lines):
        return [f"nm: simbolo exato {SYM} ausente "
                "(substring/sufixo/outro driver nao conta)"]
    return []


def check_report(text):
    # Linha com negacao explicita e a afirmacao honesta, nao
    # exagero: fora antes de casar ("nao entra no Image").
    linhas = [ln for ln in text.splitlines()
              if not re.search(r"(?i)\b(nao|não|nunca|sem)\b", ln)]
    limpo = "\n".join(linhas)
    return [f"report: exagero compile-only casou {p.pattern!r}"
            for p in EXAGGERO if p.search(limpo)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--nm-output")
    ap.add_argument("--report")
    a = ap.parse_args()
    root = Path(a.root)
    fails = []

    def read(rel):
        p = root / rel
        if not p.is_file() or not p.read_text().strip():
            fails.append(f"{rel}: ausente/vazio")
            return ""
        return p.read_text()

    mb = read("scripts/ci/mini-build.sh")
    if mb:
        fails += check_mini_build(mb)
    dc = read("arch/arm64/configs/rodin_defconfig")
    if dc:
        fails += check_config("rodin_defconfig", dc, OFF)
    fr = read("arch/arm64/configs/rodin-73-ufs-mt6899.config")
    if fr:
        fails += check_config("fragmento-ufs", fr, OFF)
    if a.nm_output:
        fails += check_nm(Path(a.nm_output).read_text())
    if a.report:
        fails += check_report(Path(a.report).read_text())
    for f in fails:
        print(f"FAIL {f}", file=sys.stderr)
    if fails:
        return 1
    print("OK ufs objeto+simbolo-exato fiacao (HW=0, "
          "compile-only, sem credito Image/provada)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
