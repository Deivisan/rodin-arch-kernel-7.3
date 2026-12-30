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
# DMABUF_HEAPS_CMA; reserved-memory and memory: CMA/DMA_CMA); and no
# occurrence of any of the four symbols in any other file under
# arch/arm64/configs/ except the exact off pin. Missing file,
# missing pin, duplicate, or =y/=m/=value is FAIL, never a skip.
#
# Lane0392: the anti-orphan scan skipped the pinned fragments, so a
# symbol outside a fragment's pin tuple escaped entirely (proved:
# CONFIG_ZONE_DMA=y appended to rodin-73-power-failclosed.config
# passed, exit 0; likewise DMABUF_HEAPS_CMA/ZONE_DMA in
# reserved-memory). It also globbed only rodin-73-*.config, so a
# mergeable fragment with any other name (proved: cma-on.config with
# CONFIG_CMA=y/CONFIG_DMA_CMA=y) passed unseen, and the existing
# CMA/DMA_CMA pins in rodin-73-memory.config could be deleted
# silently. The scan now covers every regular file under configs/
# recursively (pinned fragments included; symlinks/unreadable files
# are FAIL) and memory is a required pin mirror like reserved-memory.
#
# Lane0418: occurrences() stripped each line before comparing to the
# exact pin, so an indented pin (proved: every CMA pin indented by two
# spaces passed, exit 0) counted as pinned -- but Kconfig confdata only
# honours a line starting exactly "# CONFIG_X is not set\n" and
# merge_config.sh only extracts that exact form to delete a prior =y,
# so an indented/trailing-space/CRLF/unterminated pin pins nothing and
# a default/select (or a merged =y) resurrects the symbol unseen. The
# stripped line still detects mentions (fail-closed), but only the raw,
# newline-terminated line counts as the exact off pin. Files are read
# as bytes+decode: read_text() universal-newline translation would
# hide a CRLF pin's \r and resurrect the same hole.
#
# Lane0441: a superficie de config ja era fail-closed (bateria de
# mutacao: =y em fragmento/subdir/dotfile/renomeado, pin CRLF/
# indentado/decoy/apagado, duplicata =y posterior, symlink -- tudo
# FAIL), mas o checker nao exigia ser chamado: apagar a linha dele
# do mini-build.sh passava (exit 0) e o gate sumia do CI sem
# reprovar, ao contrario do dma-ext irmao. Agora exige a chamada
# exata 1x no mini-build.sh (linha crua; CRLF quebra o arg no bash).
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
    "rodin-73-memory.config": ("CMA", "DMA_CMA"),
}
LINE = re.compile(r"^(?:# )?CONFIG_([A-Z0-9_]+)(?:=(.*)| is not set)$")


def occurrences(text, sym):
    """All values for sym: 'n' for the exact off pin, else raw value."""
    vals = []
    lines = text.split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        m = LINE.match(stripped)
        if m and m.group(1) == sym:
            # So o pin exato conta como "n": "# CONFIG_X=y" e comentario
            # sem pin (default/select pode ressuscitar), nao pin off.
            # Exato = linha crua, terminada em \n: indentado, espaco/\r
            # no fim ou EOF sem \n e ignorado pelo Kconfig/merge_config.
            exact = (i < len(lines) - 1
                     and line == f"# CONFIG_{sym} is not set")
            vals.append("n" if exact else m.group(2))
    return vals


def read_raw(path):
    """UTF-8 text with line endings untouched (no \\r\\n translation)."""
    return path.read_bytes().decode()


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
        text = read_raw(path)
        for sym in SYMBOLS:
            check_exact(errors, name, text, sym)
    for name, syms in FRAGMENT_PINS.items():
        path = cfg / name
        if not path.is_file() or not path.stat().st_size:
            errors.append(f"{name}: fragmento ausente/vazio")
            continue
        text = read_raw(path)
        for sym in syms:
            check_exact(errors, name, text, sym)
    # Anti-orfaos em TODO arquivo sob configs/ (recursivo, qualquer
    # nome/extensao: merge_config aceita qualquer fragmento, nao so
    # rodin-73-*.config), fragmentos pinados incluidos -- simbolo
    # fora da tupla de pins do fragmento nao escapa. Qualquer mencao
    # aos 4 simbolos so pode ser o pin off exato, uma unica vez.
    scanned = 0
    for path in sorted(cfg.rglob("*")):
        if path.is_dir() and not path.is_symlink():
            continue
        rel = path.relative_to(cfg)
        if path.is_symlink() or not path.is_file():
            errors.append(f"{rel}: nao e arquivo regular (FAIL)")
            continue
        try:
            text = read_raw(path)
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}: ilegivel ({exc})")
            continue
        scanned += 1
        for sym in SYMBOLS:
            vals = occurrences(text, sym)
            if vals and vals != ["n"]:
                errors.append(
                    f"{rel}: CONFIG_{sym}={vals} (so pin off exato)")
    if not scanned:
        errors.append("configs/: nenhum arquivo varrido (FAIL)")
    mini = Path(args.root) / "scripts/ci/mini-build.sh"
    call = ('python3 "$ROOT/scripts/check-rodin-dma-cma-disabled.py"'
            ' --root "$ROOT"')
    try:
        n_call = read_raw(mini).split("\n").count(call)
    except (OSError, UnicodeDecodeError):
        n_call = 0
    if n_call != 1:
        errors.append(
            "mini-build.sh nao chama o checker exatamente 1x (orfao)")
    if errors:
        for e in errors:
            print(f"FAIL dma-cma: {e}")
        return 1
    print("OK dma-cma: CMA/DMA_CMA/DMABUF_HEAPS_CMA/ZONE_DMA pin off "
          "exato (defconfig+seed+fragmentos) NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
