#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed forma-DT checker: MT6899 LVTS (rodin, 7.3).

NAO-FLASHABLE, HW=0, authorizes_flip sempre false. Somente leitura.

Furo fechado: check-lvts-prop-allowlist.py / check-lvts-dts-exact.py
so leem mt6899.dtsi + mt6899-rodin.dts e so reconhecem a forma
pinada (no lvts:, thermal-zones, &lvts { status="disabled"; }).
Uma forma DT inventada/fora do pin ligava o LVTS sem tocar nesses
dois corpos conferidos:
  - overlay: /plugin/; fragment@0 { target = <&lvts>;
    __overlay__ { status = "okay"; }; }; (target=<&lvts> nao casa
    o regex &lvts\\s*\\{ do allowlist, contagem segue 1);
  - path-ref: &{/soc/thermal-sensor@10315000} { status="okay"; };
  - fragmento incluido: &lvts { status="okay"; }; ou um segundo
    no com compatible mediatek,mt6899-lvts em qualquer outro
    .dtsi do diretorio (ex.: mt6899-sensors.dtsi);
  - #include "mt6899-lvts-*.dtsi" / thermal-zones fora do pin.
Aqui TODOS os .dts/.dtsi do diretorio mediatek sao varridos
(comentarios removidos, string-aware) e qualquer forma acima,
/delete-node/ ou /delete-property/ reprova. A unica forma aceita
e a do pin: compatible 1x em mt6899.dtsi, thermal-sensor@10315000
1x, thermal-zones 1x, refs de canal <&lvts 0..28> em mt6899.dtsi
e &lvts { ... } 1x na board (conteudo segue com o allowlist).
Nenhum flip alem do uart0 ja existente e autorizado por isto:
status de no/zone continua com os checkers de allowlist/exact.

Uso: check-lvts-overlay-forma.py [--dts-dir DIR]
Exit: 0 PASS estrutural, 1 bloqueado, 2 ilegivel/sem arquivos.
"""
import argparse
import json
import re
import sys
from pathlib import Path

PIN_DTSI = "mt6899.dtsi"
PIN_BOARD = "mt6899-rodin.dts"
COMPATIBLE = '"mediatek,mt6899-lvts"'
# Formas inventadas/fora do pin: nenhuma existe no diretorio pinado.
FORBIDDEN_FORMS = (
    ("/plugin/", "PLUGIN_OVERLAY"),
    ("__overlay__", "OVERLAY"),
    ("target-path", "TARGET_PATH"),
    ("/delete-node/", "DELETE_NODE"),
    ("/delete-property/", "DELETE_PROPERTY"),
)
FRAGMENT_RE = re.compile(r"(?<![\w-])fragment\s*(?:@\s*[\w-]+)?\s*\{")
TARGET_RE = re.compile(r"(?<![\w-])target\s*=")
PATH_REF_RE = re.compile(r"&\s*\{[^}]*\}")
INCLUDE_RE = re.compile(r'#include\s*[<"]([^>"]+)[>"]')


def strip_c_comments(text):
    """Remove /* */ e // sem apagar conteudo entre aspas."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif text[i] in "\"'":
            q, j = text[i], i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == q:
                    j += 1
                    break
                if text[j] == "\n" and q == "'":
                    break
                j += 1
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def check_texts(texts):
    """texts: {nome_arquivo: conteudo_bruto}. Retorna lista de erros."""
    errors = []
    if PIN_DTSI not in texts or PIN_BOARD not in texts:
        errors.append("ARQUIVO_PIN_AUSENTE")
    for name in sorted(texts):
        code = strip_c_comments(texts[name])
        for token, tag in FORBIDDEN_FORMS:
            if token in code:
                errors.append(f"{name}:{tag}")
        if FRAGMENT_RE.search(code):
            errors.append(f"{name}:FRAGMENT_OVERLAY")
        if TARGET_RE.search(code):
            errors.append(f"{name}:TARGET_OVERLAY")
        for ref in PATH_REF_RE.findall(code):
            if re.search(r"lvts|thermal", ref):
                errors.append(f"{name}:PATH_REF_TERMICA:{ref.strip()}")
        for inc in INCLUDE_RE.findall(code):
            base = inc.rsplit("/", 1)[-1].lower()
            if "lvts" in base or "thermal" in base:
                errors.append(f"{name}:INCLUDE_TERMICO_INVENTADO:{inc}")
        # Compatible/no/zones so na forma e no arquivo do pin.
        if name != PIN_DTSI:
            if COMPATIBLE in code:
                errors.append(f"{name}:COMPATIBLE_LVTS_FORA_DO_PIN")
            if "thermal-sensor@" in code:
                errors.append(f"{name}:NO_THERMAL_SENSOR_FORA_DO_PIN")
            if re.search(r"(?<![\w-])thermal-zones\s*\{", code):
                errors.append(f"{name}:THERMAL_ZONES_FORA_DO_PIN")
        # &lvts: so canal <&lvts N> no dtsi e &lvts { } 1x na board.
        rest = code
        if name == PIN_DTSI:
            chans = [int(n) for n in re.findall(
                r"thermal-sensors\s*=\s*<&lvts\s+(\d+)>", code)]
            if sorted(chans) != list(range(29)):
                errors.append(f"{name}:CANAIS!=0..28:{sorted(chans)}")
            rest = re.sub(r"thermal-sensors\s*=\s*<&lvts\s+\d+>", "", code)
            if code.count(COMPATIBLE) != 1:
                errors.append(f"{name}:COMPATIBLE_LVTS!={code.count(COMPATIBLE)}")
            if len(re.findall(r"thermal-sensor@10315000\s*\{", code)) != 1 \
                    or code.count("thermal-sensor@") != 1:
                errors.append(f"{name}:NO_LVTS!=1")
            if len(re.findall(r"(?<![\w-])thermal-zones\s*\{", code)) != 1:
                errors.append(f"{name}:THERMAL_ZONES!=1")
        elif name == PIN_BOARD:
            if len(re.findall(r"&lvts\s*\{", code)) != 1:
                errors.append(f"{name}:OVERRIDE_LVTS!=1")
            rest = re.sub(r"&lvts\s*\{", "", code, count=1)
        if "&lvts" in rest:
            errors.append(f"{name}:REF_LVTS_FORA_DA_FORMA_PIN")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts-dir",
                    default="arch/arm64/boot/dts/mediatek")
    args = ap.parse_args()
    dts_dir = Path(args.dts_dir)
    files = sorted(p for p in dts_dir.glob("*")
                   if p.suffix in (".dts", ".dtsi")) \
        if dts_dir.is_dir() else []
    if not files:
        print(json.dumps({"result": "UNREADABLE",
                          "error": f"sem .dts/.dtsi em {dts_dir}",
                          "authorizes_flip": False}))
        return 2
    texts = {}
    for path in files:
        try:
            texts[path.name] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(json.dumps({"result": "UNREADABLE",
                              "error": f"{path.name}:{exc.__class__.__name__}",
                              "authorizes_flip": False}))
            return 2
    errors = check_texts(texts)
    print(json.dumps({
        "result": "PASS" if not errors else "FAIL",
        "checker": "check-lvts-overlay-forma",
        "files_scanned": len(texts),
        "errors": errors,
        "authorizes_flip": False,
        "hw": "0/190 NAO-FLASHABLE",
    }, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
