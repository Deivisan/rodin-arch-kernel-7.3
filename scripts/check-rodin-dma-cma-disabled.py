#!/usr/bin/env python3
# Fail closed: CMA/DMA_CMA stay off on rodin (MT6899) -- NAO-FLASHABLE,
# HW=0. The ssmr/shared-dma-pool nodes are disabled and there is no
# measured CMA consumer, so a silent carve-out must never appear.
#
# Lane1920 (completing lane1904): CMA and DMA_CMA were ABSENT from
# rodin_defconfig and seed-off.config (orphans: only CMA_DEBUGFS,
# ZONE_DMA and DMABUF_HEAPS_CMA were pinned off), while the fragments
# already pinned them. Absence is not a pin: a Kconfig default/select
# could resurrect CMA without any config diff. This checker requires
# the exact off pin, exactly once, for CMA, DMA_CMA,
# DMABUF_HEAPS_CMA and ZONE_DMA in both full configs; the fragment
# pins that already exist (power-failclosed: CMA/DMA_CMA/
# DMABUF_HEAPS_CMA; reserved-memory: CMA/DMA_CMA); and no occurrence
# of any of the four symbols in any other fragment except the exact
# off pin. Missing file, missing pin, duplicate, or =y/=m/=value is
# FAIL, never a skip.
#
# Usage: check-rodin-dma-cma-disabled.py [--root <repo-root>]
import argparse
import re
import sys
from pathlib import Path

SYMBOLS = ("CMA", "DMA_CMA", "DMABUF_HEAPS_CMA", "ZONE_DMA")
FULL_CONFIGS = ("rodin_defconfig", "seed-off.config")
FRAGMENT_PINS = {
    "rodin-73-power-failclosed.config":
        ("CMA", "DMA_CMA", "DMABUF_HEAPS_CMA"),
    "rodin-73-reserved-memory.config": ("CMA", "DMA_CMA"),
}
LINE = re.compile(r"^(?:# )?CONFIG_([A-Z0-9_]+)(?:=(.*)| is not set)$")


def occurrences(text, sym):
    """All values for sym: 'n' for the exact off pin, else raw value."""
    vals = []
    for line in text.splitlines():
        stripped = line.strip()
        m = LINE.match(stripped)
        if m and m.group(1) == sym:
            # So o pin exato conta como "n": "# CONFIG_X=y" e comentario
            # sem pin (default/select pode ressuscitar), nao pin off.
            vals.append(
                "n" if stripped == f"# CONFIG_{sym} is not set"
                else m.group(2))
    return vals


def check_exact(errors, name, text, sym):
    vals = occurrences(text, sym)
    if vals != ["n"]:
        errors.append(
            f"{name}: CONFIG_{sym} pin exato ausente/errado "
            f"(esperado 1x '# CONFIG_{sym} is not set', achado {vals})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    cfg = Path(args.root) / "arch/arm64/configs"
    errors = []
    if not cfg.is_dir():
        print(f"FAIL dma-cma: configs ausente: {cfg}")
        return 1
    for name in FULL_CONFIGS:
        path = cfg / name
        if not path.is_file() or not path.stat().st_size:
            errors.append(f"{name}: arquivo ausente/vazio")
            continue
        text = path.read_text()
        for sym in SYMBOLS:
            check_exact(errors, name, text, sym)
    for name, syms in FRAGMENT_PINS.items():
        path = cfg / name
        if not path.is_file() or not path.stat().st_size:
            errors.append(f"{name}: fragmento ausente/vazio")
            continue
        text = path.read_text()
        for sym in syms:
            check_exact(errors, name, text, sym)
    # Anti-orfaos nos demais fragmentos: qualquer mencao aos 4
    # simbolos so pode ser o pin off exato, uma unica vez.
    for path in sorted(cfg.glob("rodin-73-*.config")):
        if path.name in FRAGMENT_PINS:
            continue
        text = path.read_text()
        for sym in SYMBOLS:
            vals = occurrences(text, sym)
            if vals and vals != ["n"]:
                errors.append(
                    f"{path.name}: CONFIG_{sym}={vals} (so pin off exato)")
    if errors:
        for e in errors:
            print(f"FAIL dma-cma: {e}")
        return 1
    print("OK dma-cma: CMA/DMA_CMA/DMABUF_HEAPS_CMA/ZONE_DMA pin off "
          "exato (defconfig+seed+fragmentos) NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
