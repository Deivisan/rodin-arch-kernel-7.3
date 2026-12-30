#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Guard fail-closed MMC/UFS MT6899 (rodin, Linux 7.3, NAO-FLASHABLE).

HW=0: UFS e o boot storage; nenhum no mmc1/mmc2/ufsphy/ufshci/ufscfg
pode sair de status="disabled", nenhum overlay/alias pode reabilitar,
config perigosa (MTD/UBI sobre bloco UFS, passthrough UFS BSG, overlay
DT em runtime) reprova, e script com flash_erase/ubiformat/dd em bloco
reprova. Qualquer duvida (arquivo ausente, parse falho, status ausente
ou duplicado, driver storage =y/=m sem prova DTS no mesmo run) = FAIL.

Uso:
  check-rodin-storage-guard.py --dts mt6899-storage.dtsi mt6899-rodin.dts \
      [--defconfig rodin_defconfig] [--scan-scripts scripts/] \
      [--dtb-dump fdtdump.txt]
Exit 0 so com todas as provas pedidas verdes; sem argumento = FAIL.
Nunca escreve em bloco/dispositivo: so le texto.
"""
import argparse
import pathlib
import re
import sys

LABELS = {"mmc1", "mmc2", "ufsphy", "ufshci", "ufscfg_ao_clk", "ufscfg_pdn_clk"}
NODE_NAMES = {"mmc", "ufsphy", "ufshci"}
COMPATS = ("mediatek,mt6899-mmc", "mediatek,mt6899-ufsphy",
           "mediatek,mt6899-ufshci", "mediatek,mt6899-ufscfg",
           # MTD cru tambem nao pode nascer enabled: rodin nao tem
           # NAND/NOR, UFS e bloco SCSI -- no MTD aqui e erro/flip.
           "jedec,spi-nor", "cfi-flash", "nand-controller")
STORAGE_PATHS = ("/soc/mmc@11240000", "/soc/mmc@11242000",
                 "/soc/ufsphy@112a0000", "/soc/ufshci@112b0000",
                 "/soc/syscon@112b8000", "/soc/syscon@112bb000")
# Absolutamente proibidos enquanto NAO-FLASHABLE: UFS e bloco SCSI, nunca
# MTD; UBI/UBIFS/mtdblock so servem p/ tratar bloco como flash crua.
# OF_OVERLAY/OF_CONFIGFS permitem flip okay em runtime fora do DTB
# checado; UFS_BSG e passthrough de comando p/ o device UFS.
# NVMe/M.2 tambem nao: rodin nao tem NVMe nem slot M.2 (boot e UFS,
# PCIe fora do DTS final); ligado e residuo estrangeiro do seed arm64.
CONFIG_BAN = ("CONFIG_MTD_BLOCK", "CONFIG_MTD_UBI", "CONFIG_UBIFS_FS",
              "CONFIG_OF_OVERLAY", "CONFIG_OF_CONFIGFS", "CONFIG_SCSI_UFS_BSG",
              # Host MMC estrangeiro: rodin so tem mediatek,mt6899-mmc
              # (MMC_MTK gated); outro host nao tem no DTS que o justifique.
              "CONFIG_MMC_ARMMMCI", "CONFIG_MMC_SDHCI", "CONFIG_MMC_SDHCI_ACPI",
              "CONFIG_MMC_SDHCI_PLTFM", "CONFIG_MMC_SDHCI_OF_ARASAN",
              "CONFIG_MMC_SDHCI_OF_DWCMSHC", "CONFIG_MMC_SDHCI_CADENCE",
              "CONFIG_MMC_SDHCI_F_SDH30", "CONFIG_MMC_SPI", "CONFIG_MMC_DW",
              "CONFIG_MMC_DW_EXYNOS", "CONFIG_MMC_DW_HI3798CV200",
              "CONFIG_MMC_DW_K3", "CONFIG_MMC_SDHCI_XENON",
              "CONFIG_BLK_DEV_NVME", "CONFIG_NVME_MULTIPATH",
              "CONFIG_POWER_SEQUENCING_PCIE_M2")
# Driver storage compilado so e aceitavel com DTS disabled provado no
# mesmo run (prova de compilacao do mini-build, sem probe).
CONFIG_GATED = ("CONFIG_MMC", "CONFIG_MMC_MTK", "CONFIG_SCSI_UFSHCD",
                "CONFIG_SCSI_UFSHCD_PLATFORM", "CONFIG_SCSI_UFS_MEDIATEK",
                "CONFIG_PHY_MTK_XSPHY")
FORBIDDEN_OPS = re.compile(
    r"\b(flash_erase|flashcp|nandwrite|nanddump|ubiformat|ubiattach|"
    r"ubidetach|ubimkvol|ubirmvol|mtd_debug|fastboot\s+flash|"
    r"mkfs(?:\.\w+)?\s+/dev/|dd\b[^#\n]*\bof=/dev/(?:sd|mmcblk|block|mtd)|"
    r">\s*/dev/(?:sd[a-z]|mmcblk|mtd))")
SELF_NAMES = {"check-rodin-storage-guard.py", "check-rodin-storage-disabled.sh"}


class Fail(Exception):
    pass


def strip_comments(text):
    # String-aware: "/*" ou "//" dentro de string literal NAO abre
    # comentario (lexer do dtc idem). Sem isso, x="/*"; ... &mmc1
    # {status="okay";} ... y="*/" escondia o override do checker
    # enquanto o dtc o aplicava (fail-open). String/comentario nao
    # terminados = Fail, nunca chute.
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                raise Fail("string nao terminada")
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise Fail("comentario /* nao terminado")
            out.append(" ")
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse_dts(text, src):
    """Retorna lista de (path, label, name, props) ; props: nome->[valores]."""
    text = strip_comments(text)
    # Preprocessador: so #include/#define simples sao tolerados; qualquer
    # outro diretivo pode esconder status -> fail-closed.
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#") and not re.match(
                r"#(include|define|ifndef|endif)\b", s) and not re.match(
                r"#[\w,-]+\s*=", s):  # propriedade DT (#clock-cells etc)
            raise Fail(f"{src}: diretivo nao auditado: {s}")
    text = re.sub(r"(?m)^\s*#(include|define|ifndef|endif)\b.*$", "", text)
    nodes, stack = [], []
    i, n = 0, len(text)
    while i < n:
        m = re.compile(r"\s*([^{} ;][^{};]*?)\s*([;{])").match(text, i)
        if not m:
            if text[i:].strip() in ("", "};", "}"):
                break
            raise Fail(f"{src}: parse falhou perto de {text[i:i+40]!r}")
        head, term = m.group(1).strip(), m.group(2)
        i = m.end()
        if head.startswith("}"):
            raise Fail(f"{src}: chave inesperada")
        if term == "{":
            label = None
            if ":" in head:
                label, head = (p.strip() for p in head.split(":", 1))
            name = head.split("/")[-1] if head != "/" else "/"
            path = (stack[-1][0].rstrip("/") + "/" + name) if stack else name
            node = [path, label, head, {}]
            nodes.append(node)
            stack.append(node)
        else:  # propriedade ou flag dentro do no corrente
            if not stack:
                if head == "/dts-v1/":
                    continue
                if head:  # inclui /plugin/ (overlay): fail-closed
                    raise Fail(f"{src}: fora de no nao auditado: {head}")
                continue
            if "=" in head:
                key, val = (p.strip() for p in head.split("=", 1))
            else:
                key, val = head, ""
            stack[-1][3].setdefault(key, []).append(val)
            # fecha nos: "};" aparece como proximo head comecando em }
            while True:
                m2 = re.compile(r"\s*\}\s*;").match(text, i)
                if not m2:
                    break
                i = m2.end()
                if not stack:
                    raise Fail(f"{src}: }} sem no aberto")
                stack.pop()
    if stack:
        raise Fail(f"{src}: nos nao fechados: {[s[0] for s in stack]}")
    return [tuple(x) for x in nodes]


def is_storage(path, label, name, props):
    if label in LABELS or name.lstrip("&") in LABELS:
        return True
    base = name.split("@")[0].split("/")[-1]
    if base in NODE_NAMES and "@" in name:
        return True
    if path in STORAGE_PATHS:
        return True
    compat = " ".join(props.get("compatible", []))
    return any(c in compat for c in COMPATS)


def check_dts(files):
    seen_labels = set()
    for f in files:
        p = pathlib.Path(f)
        if not p.is_file():
            raise Fail(f"dts ausente: {f}")
        nodes = parse_dts(p.read_text(errors="strict"), f)
        for path, label, name, props in nodes:
            base = name.split("@")[0].split("/")[-1]
            # Overlay mirando storage: proibido mesmo "disabled"
            # (fragmento pode ser reativado fora deste checker).
            tgt = " ".join(props.get("target-path", []) +
                           props.get("target", []))
            if base in ("fragment", "__overlay__") or "target" in props \
                    or "target-path" in props:
                if any(s in tgt for s in STORAGE_PATHS) or \
                        any(f"&{l}" in tgt for l in LABELS) or \
                        any(x in tgt for x in ("mmc@", "ufsphy@", "ufshci@")):
                    raise Fail(f"{f}: overlay mira storage: {path} {tgt}")
            if base == "aliases":
                for k, vals in props.items():
                    if any(f"&{l}" in v for l in LABELS for v in vals):
                        raise Fail(f"{f}: alias {k} aponta p/ storage")
            for v in props.get("bootargs", []):
                if re.search(r"root=/dev/(sd|mmcblk|block)", v):
                    raise Fail(f"{f}: bootargs root em bloco: {v}")
            if not is_storage(path, label, name, props):
                continue
            if label in LABELS:
                seen_labels.add(label)
            st = props.get("status", [])
            if len(st) != 1:
                raise Fail(f"{f}: {path} ({name}) status ausente/duplicado"
                           f" {st} -- sem status = enabled implicito")
            if st[0].strip().strip('"') != "disabled":
                raise Fail(f"{f}: {path} ({name}) status={st[0]}"
                           " != disabled (okay/ok proibidos)")
    missing = LABELS - seen_labels
    if missing:
        raise Fail(f"labels storage nao definidos: {sorted(missing)}")
    return len(seen_labels)


def check_defconfig(path, dts_proven):
    p = pathlib.Path(path)
    if not p.is_file():
        raise Fail(f"defconfig ausente: {path}")
    vals = {}
    for line in p.read_text(errors="strict").splitlines():
        m = re.match(r"(CONFIG_\w+)=(.*)$", line.strip())
        m2 = re.match(r"# (CONFIG_\w+) is not set$", line.strip())
        sym, val = (m.group(1), m.group(2)) if m else \
            ((m2.group(1), "n") if m2 else (None, None))
        if sym:
            if sym in vals and vals[sym] != val:
                raise Fail(f"{path}: {sym} conflitante {vals[sym]} vs {val}")
            vals[sym] = val
    for sym in CONFIG_BAN:
        if vals.get(sym, "n") in ("y", "m"):
            raise Fail(f"{path}: {sym}={vals[sym]} proibido NAO-FLASHABLE")
    gated = [s for s in CONFIG_GATED if vals.get(s, "n") in ("y", "m")]
    if gated and not dts_proven:
        raise Fail(f"{path}: driver storage {gated} sem prova DTS disabled"
                   " no mesmo run")
    return gated


def check_scripts(root):
    p = pathlib.Path(root)
    if not p.exists():
        raise Fail(f"scan-scripts ausente: {root}")
    files = [p] if p.is_file() else sorted(
        x for x in p.rglob("*") if x.is_file() and x.name not in SELF_NAMES)
    if not files:
        raise Fail(f"scan-scripts vazio: {root}")
    for f in files:
        try:
            text = f.read_text(errors="strict")
        except (UnicodeDecodeError, OSError) as e:
            raise Fail(f"script ilegivel {f}: {e}")
        for no, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("#"):
                continue
            if FORBIDDEN_OPS.search(line):
                raise Fail(f"{f}:{no}: operacao proibida em bloco/MTD:"
                           f" {line.strip()}")
    return len(files)


def check_dtb_dump(path):
    """fdtdump textual: todo no storage (qualquer path) disabled."""
    p = pathlib.Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        raise Fail(f"dtb-dump ausente/vazio: {path}")
    nodes = parse_dts(p.read_text(errors="strict"), path)
    found = set()
    for npath, label, name, props in nodes:
        if "fragment" in npath or "__overlay__" in npath:
            tgt = " ".join(props.get("target-path", []))
            if any(x in tgt for x in ("mmc@", "ufsphy@", "ufshci@")):
                raise Fail(f"{path}: overlay no DTB mira storage {tgt}")
        if not is_storage(npath, label, name, props):
            continue
        found.add(npath)
        st = props.get("status", [])
        if len(st) != 1 or st[0].strip().strip('"') != "disabled":
            raise Fail(f"{path}: DTB {npath} status={st} != disabled")
    missing = set(STORAGE_PATHS) - found
    if missing:
        raise Fail(f"{path}: DTB sem nos storage {sorted(missing)}")
    return len(found)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dts", nargs="+", default=[])
    ap.add_argument("--defconfig")
    ap.add_argument("--scan-scripts")
    ap.add_argument("--dtb-dump")
    a = ap.parse_args(argv)
    if not (a.dts or a.defconfig or a.scan_scripts or a.dtb_dump):
        print("FAIL: nenhuma prova pedida", file=sys.stderr)
        return 1
    try:
        if a.dts:
            print(f"dts OK: {check_dts(a.dts)} labels storage disabled")
        if a.defconfig:
            g = check_defconfig(a.defconfig, bool(a.dts))
            print(f"defconfig OK: gated={g} banidos ausentes")
        if a.scan_scripts:
            print(f"scripts OK: {check_scripts(a.scan_scripts)} arquivos"
                  " sem op MTD/bloco")
        if a.dtb_dump:
            print(f"dtb OK: {check_dtb_dump(a.dtb_dump)} nos storage disabled")
    except Fail as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("verify OK: MMC/UFS guard fail-closed (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
