#!/usr/bin/env python3
"""Gate cross-file: nos DSI/panel/backlight/MIPI-TX retargetados do rodin
(mt6899) seguem status = "disabled" em TODOS os DTS/DTSI rodin/mt6899,
nao so nos nos pinados pelos checkers existentes
(check-rodin-display-panel-disabled.py / check-rodin-dsi-0121-retarget.py,
que fixam arquivo e nos especificos).

Pega o que aqueles nao pegam:
  1. panel/DSI/backlight NOVO em outro arquivo, habilitado ou sem status
     (sem status = implicitamente "okay" no DT);
  2. override por label (&dsi0 { status = "okay"; }) em qualquer arquivo;
  3. status duplicado ou diferente de "disabled" num no gated.

Definicao de no gated: exige exatamente um status direto = "disabled".
Override &label gated: se declarar status, tem que ser "disabled"
(amendment sem status nao habilita nada e e permitido).
Zero nos gated encontrados = fail-closed (exit 2), scan quebrado nao passa.

Nao autoriza nada: sem flip, sem flash/reboot/UFS. HW 0/190 NAO-FLASHABLE.
Uso: check-dsi-retarget-disabled-gate.py [arquivo.dts ...]
     sem args: varre arch/arm64/boot/dts/mediatek/{mt6899,*-rodin}*.{dts,dtsi}
     do repo em ~/workspace/kernel/rodin-arch-kernel-7.3 (ou $RODIN_REPO).
Exit 0 PASS, 1 violacao, 2 ilegivel/sem nos gated.
"""
import os
import re
import sys
from pathlib import Path

NAME_RE = re.compile(
    r"^(dsi.*|panel.*|backlight.*|.*-backlight|mipi-tx.*|dsiphy.*)$")
COMPAT_RE = re.compile(
    r"(-dsi\"|,lcm\"|rodin-o10|mipi-tx|mipi-dphy|panel|backlight)")
LABEL_RE = re.compile(
    r"^(dsi\d+|panel\d*|rodin_.*_dsc_vdo|dsiphy\d+|mipi_tx_config\d+|"
    r".*backlight.*)$")
HEADER_RE = re.compile(
    r"(?:(?P<label>[A-Za-z_][\w]*)\s*:\s*)?"
    r"(?P<name>[A-Za-z_][\w.-]*(?:@[0-9a-fA-F]+)?)\s*\{"
    r"|&(?P<ref>[A-Za-z_][\w]*)\s*\{")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def direct_props(block):
    """status/compatible declarados no nivel direto do bloco (depth 0)."""
    status, compat, depth, buf = [], [], 0, ""
    for ch in block:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            buf += ch
    for m in re.finditer(r'status\s*=\s*"([^"]*)"\s*;', buf):
        status.append(m.group(1))
    m = re.search(r'compatible\s*=\s*([^;]*);', buf)
    if m:
        compat = m.group(1)
    return status, compat


def check_file(path):
    """Retorna (violacoes, nos_gated)."""
    text = strip_comments(path.read_text())
    violations, gated = [], 0
    for m in HEADER_RE.finditer(text):
        # bloco do no: brace-matching a partir do '{' do header
        start = m.end() - 1
        depth, i = 0, start
        while i < len(text):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        if depth != 0:
            violations.append(f"{path.name}: bloco sem fechar em "
                              f"offset {start}")
            continue
        block = text[start + 1:i]
        status, compat = direct_props(block)
        line = text.count("\n", 0, m.start()) + 1
        if m.group("ref"):
            if not LABEL_RE.match(m.group("ref")):
                continue
            gated += 1
            for s in status:
                if s != "disabled":
                    violations.append(
                        f"{path.name}:{line} override &{m.group('ref')} "
                        f'status="{s}" (gate: disabled)')
            continue
        name = m.group("name").split("@")[0]
        if not (NAME_RE.match(name) or COMPAT_RE.search(compat or "")):
            continue
        gated += 1
        where = f"{path.name}:{line} {m.group('name')}"
        if not status:
            violations.append(
                f"{where} sem status (implicito okay; gate: disabled)")
        elif status != ["disabled"]:
            violations.append(
                f"{where} status={status} (gate: exatamente [disabled])")
    return violations, gated


def default_files():
    repo = Path(os.environ.get(
        "RODIN_REPO",
        Path.home() / "workspace/kernel/rodin-arch-kernel-7.3"))
    d = repo / "arch/arm64/boot/dts/mediatek"
    files = sorted(set(d.glob("mt6899*.dts")) | set(d.glob("mt6899*.dtsi"))
                   | set(d.glob("*rodin*.dts")) | set(d.glob("*rodin*.dtsi")))
    return files


def main(argv):
    files = [Path(a) for a in argv] or default_files()
    if not files:
        print("FAIL-CLOSED: nenhum DTS encontrado")
        return 2
    all_v, total_gated = [], 0
    for f in files:
        try:
            v, g = check_file(f)
        except OSError as e:
            print(f"FAIL-CLOSED: {f}: {e}")
            return 2
        all_v += v
        total_gated += g
        print(f"{f.name}: nos gated={g}")
    print(f"arquivos={len(files)} nos_gated={total_gated}")
    if total_gated == 0:
        print("FAIL-CLOSED: zero nos gated (scan quebrado nao passa)")
        return 2
    if all_v:
        for v in all_v:
            print(f"VIOLACAO: {v}")
        print(f"FAIL: {len(all_v)} violacao(oes) do gate disabled")
        return 1
    print("PASS: todo no DSI/panel/backlight/MIPI-TX retargetado "
          "status=disabled, nenhum override habilita")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
