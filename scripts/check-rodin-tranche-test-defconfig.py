#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tranche TEST/EPF rodin 7.3 (413): quitar DEBT TEST sem orfar pais.

NAO-FLASHABLE, HW=0, 85,26% @04c4667 (162/190 @04c4667). Base @2cab468: DEBT TEST=18
(17 =m + UAPI_HEADER_TEST=y); remoto 349: 17 (IIO_FORMAT ja off
explicito la, aqui entra como guarda). Pais: folhas *_KUNIT_TEST
dependem KUNIT; REGMAP_KUNIT/KUNIT_TEST dependem KUNIT;
PCI_EPF_TEST depende PCI_ENDPOINT_CONFIGFS; PCI_ENDPOINT_TEST e
CONFIGFS dependem PCI_ENDPOINT. Ordem de quitacao (folha->pai,
nunca pai primeiro = orfao/invisivel): 14 folhas, REGMAP_KUNIT+
KUNIT_TEST, KUNIT+UAPI_HEADER_TEST, CONFIGFS, ENDPOINT = 20 off.
Pais de produto ficam: PCI/EXT4_FS/VFAT_FS=y, SND_SOC=n
(audio fail-closed: defconfig+seed+fragmento audio-machine-gate),
PCIE_MEDIATEK_GEN3=m. Rebase main 1dfd5bc: IIO ja off la
(nao religar: atuacao off), guarda IIO=n; DEBT 100->83 (-17). Mesmo commit: -18 linhas TEST do DEBT e
REQUIRED_OFF+=KUNIT/UAPI_HEADER_TEST/PCI_ENDPOINT (raizes com
prompt; folha invisivel pos-regen nao entra, senao ABSENT-UNKNOWN
reabre -- religar folha exige pai, pai e REQUIRED-OFF-ON, e o
tripwire TEST-IN-PROD pega qualquer folha =y/=m). Supersede o
KEEP ENDPOINT/CONFIGFS/EPF/ENDPOINT_TEST da lane 406: atualizar
la no mesmo commit do integrador.
Uso: check-rodin-tranche-test-defconfig.py [--root <repo>]
Exit: 0 PASS, 1 FAIL, 2 uso/IO. Flip: consumidor+HW+OK.
"""
import argparse
import os
import pathlib
import re
import sys

CFG_DIR = "arch/arm64/configs"
DEFCONFIG = "rodin_defconfig"
SEED = "seed-off.config"
FRAGMENT = "rodin-73-tranche-test.config"
LEAVES = tuple(
    "CLK_GATE_KUNIT_TEST CLK_KUNIT_TEST EXT4_KUNIT_TESTS "
    "FAT_KUNIT_TEST HID_KUNIT_TEST IIO_FORMAT_KUNIT_TEST "
    "INPUT_KUNIT_TEST KUNIT_EXAMPLE_TEST NETDEV_ADDR_LIST_TEST "
    "PCI_ENDPOINT_TEST PCI_EPF_TEST SND_SOC_TOPOLOGY_KUNIT_TEST "
    "SND_SOC_UTILS_KUNIT_TEST TIME_KUNIT_TEST".split())
ORDER = LEAVES + ("REGMAP_KUNIT", "KUNIT_TEST", "KUNIT",
                  "UAPI_HEADER_TEST", "PCI_ENDPOINT_CONFIGFS",
                  "PCI_ENDPOINT")
REQUIRED_OFF = ORDER
TEST_EXACT = frozenset("KUNIT KUNIT_TEST UAPI_HEADER_TEST "
                       "REGMAP_KUNIT PCI_ENDPOINT "
                       "PCI_ENDPOINT_CONFIGFS".split())
TEST_SUFFIX = ("_KUNIT_TEST", "_KUNIT_TESTS", "_TEST", "_TESTS")
KEEP = {"PCI": "y", "EXT4_FS": "y", "VFAT_FS": "y",
        "SND_SOC": "n", "IIO": "n", "PCIE_MEDIATEK_GEN3": "m"}
SET_RE = re.compile(r"^CONFIG_([A-Za-z0-9_]+)=(.*)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Za-z0-9_]+) is not set$")


def parse(text):
    cfg = {}
    for raw in text.splitlines():
        line = raw.strip()
        m = SET_RE.match(line) or OFF_RE.match(line)
        if m:
            val = m.group(2) if SET_RE.match(line) else "n"
            cfg.setdefault(m.group(1), []).append(val)
        elif line.startswith(("CONFIG_", "#CONFIG_")) and \
                any(s in line for s in REQUIRED_OFF):
            cfg.setdefault("?", []).append(line)
    return cfg


def check_texts(files):
    errs = []
    for n in (DEFCONFIG, SEED, FRAGMENT):
        if n not in files:
            errs.append(f"{n}: ausente")
    if errs:
        return errs
    if "NAO-FLASHABLE" not in files[FRAGMENT]:
        errs.append(f"{FRAGMENT}: sem NAO-FLASHABLE")
    parsed = {n: parse(t) for n, t in files.items()}
    for name in (DEFCONFIG, SEED, FRAGMENT):
        for sym in REQUIRED_OFF:
            if parsed[name].get(sym) != ["n"]:
                errs.append(f"{name}: CONFIG_{sym} esperado not-set "
                            f"1x, achado {parsed[name].get(sym)}")
    for name in (DEFCONFIG, SEED):
        for sym, val in KEEP.items():
            if parsed[name].get(sym) != [val]:
                errs.append(f"{name}: manter pai CONFIG_{sym}={val} "
                            f"1x, achado {parsed[name].get(sym)}")
    extra = sorted(set(parsed[FRAGMENT]) - set(REQUIRED_OFF))
    if extra:
        errs.append(f"{FRAGMENT}: fora dos 20: {extra}")
    for name, cfg in sorted(parsed.items()):
        for sym, vals in sorted(cfg.items()):
            if sym == "?":
                errs.append(f"{name}: malformada {vals}")
            elif sym in TEST_EXACT or sym.endswith(TEST_SUFFIX):
                for v in vals:
                    if v in ("y", "m"):
                        errs.append(f"{name}: tripwire "
                                    f"CONFIG_{sym}={v}")
                    elif v != "n":
                        errs.append(f"{name}: CONFIG_{sym} valor {v!r}")
    return errs


def check(root):
    d = pathlib.Path(root) / CFG_DIR
    if not d.is_dir():
        return [f"root sem {CFG_DIR}: {root}"]
    return check_texts({p.name: p.read_text(errors="replace")
                        for p in sorted(d.iterdir()) if p.is_file()})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=os.environ.get("RODIN_ROOT"))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root) if a.root else \
        pathlib.Path(__file__).resolve().parent.parent
    if not (root / CFG_DIR).is_dir():
        print(f"FAIL: root sem {CFG_DIR}: {root}", file=sys.stderr)
        return 2
    errs = check(root)
    for e in errs:
        print(f"FAIL: {e}", file=sys.stderr)
    print(f"{'PASS' if not errs else 'FAIL'}: tranche-test off "
          f"({len(REQUIRED_OFF)} simbolos folha->pai, "
          f"defconfig+seed+fragmento, pais produto mantidos) "
          f"NAO-FLASHABLE HW=0")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
