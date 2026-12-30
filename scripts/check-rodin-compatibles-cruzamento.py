#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate G1: cruzamento compatibles x bindings x drivers (issue #5).

NAO-FLASHABLE, HW=0/190. Complementa o ratchet de 1a posicao
(scripts/ci/check-rodin-compatible-ratchet.py), que nao ve fallback,
binding orfao nem match de driver:

- todo compatible (qualquer posicao, incl. shape DTS) tem binding
  declarado no overlay, schema upstream pinado
  (scripts/ci/rodin-compatible-upstream-schema.tsv), baseline
  sem-schema (dtschema: shared-dma-pool/simple-bus) ou e fallback
  conhecido que nunca pode ser o 1o da lista;
- mediatek,mt6991-pcie exige o fallback mediatek,mt8196-pcie:
  o binding upstream pci/mediatek-pcie-gen3.yaml declara
  items [enum mt6991-pcie, const mt8196-pcie], sem alternativa
  single. Sem o fallback o dtbs_check reprova os dois hosts;
- genericos vendor mediatek,wifi/bt/gpio/connfem (sem SoC/chip no
  nome, verbatim do vendor) ficam singleton: um segundo no com o
  mesmo compatible casaria o driver mt6899 no bloco errado;
- binding declarado sem no e match de driver sem no sao conjuntos
  exatos (allowlist abaixo): orfao novo = FAIL, orfao resolvido
  sem apagar a linha = FAIL. Match via macro (.compatible = MACRO
  com #define MACRO "compativel") conta igual ao literal; macro
  sem define unico de string no overlay = FAIL (fail-closed).
"""
import argparse
import pathlib
import re
import sys
from collections import Counter

import yaml

# Fallback legitimo (2a+ posicao), sem binding local proprio:
# syscon/simple-mfd sao genericos de barramento/mfd; mt6589-wdt,
# mtu3, xsphy e mali-valhall-csf sao o fallback upstream declarado
# nos bindings locais do no; mt8196-pcie e o fallback obrigatorio
# do mt6991-pcie (ver docstring).
FALLBACK_ONLY = {"syscon", "simple-mfd", "mediatek,mt6589-wdt",
                 "mediatek,mtu3", "mediatek,xsphy",
                 "arm,mali-valhall-csf", "mediatek,mt8196-pcie"}
GENERIC_SINGLETON = ["mediatek,wifi", "mediatek,bt",
                     "mediatek,gpio", "mediatek,connfem"]
# Binding sem no no DT (shape DTS conta como no): touch focaltech
# ainda nao descrito (no usa xiaomi,touch-spi), geniezone sem no,
# charger mt6363 sem filho no DT, camera agregadora sem no e a
# variante de painel o10-36 nao usada (shape usa a o10-42).
BINDING_ORFAO = {"focaltech,ft3683g", "goodix,gt9916r",
                 "mediatek,geniezone-hyp", "mediatek,mt6363-charger",
                 "mediatek,mt6363-codec-rodin",
                 "mediatek,mt6899-mt6363-audio-rodin",
                 "mediatek,mt6899-rodin-camera",
                 "xiaomi,rodin-o10-36-02-0b"}
# Match de driver sem no: skeletons/alternativos fail-closed que
# nao podem ganhar no sem binding+status revisados no gate G1.
# Inclui a camera agregadora, cujo match e via macro
# RODIN_CAMERA_COMPAT (invisivel p/ regex de literal).
DRIVER_SEM_NO = {"focaltech,ft3683g", "goodix,gt9916r",
                 "mediatek,cpufreq-hw", "mediatek,mt6363-charger",
                 "mediatek,mt6363-codec-rodin",
                 "mediatek,mt6899-camsys", "mediatek,mt6899-gnss",
                 "mediatek,mt6899-mali-gpu-skeleton",
                 "mediatek,mt6899-mt6363-audio-rodin",
                 "mediatek,mt6899-rodin-camera",
                 "mediatek,mt6899-rodin-sensors",
                 "mediatek,mt6899-rodin-usb",
                 "mediatek,mt8196-cpufreq-hw", "xiaomi,rodin-camera",
                 "xiaomi,rodin-connsys-wifi-bt", "xiaomi,rodin-gnss"}
COMPAT_LIST_RE = re.compile(r"(?<![\w-])compatible\s*=\s*([^;]*);", re.S)
# Parenteses em volta do literal/macro sao C valido no
# of_device_id e escapavam das duas regex: .compatible = (MACRO)
# criava match de driver invisivel p/ o cruzamento (fail-open).
DRIVER_RE = re.compile(r'\.compatible\s*=\s*\(?\s*"([^"]+)"')
# .compatible = MACRO, (entrada de of_device_id via macro): o valor
# vem do #define de string; sem isso o match some do cruzamento.
DRIVER_MACRO_RE = re.compile(
    r"\.compatible\s*=\s*\(?\s*([A-Za-z_]\w*)\s*\)?\s*[,}]")
DEFINE_STR_RE = re.compile(
    r'^\s*#\s*define\s+([A-Za-z_]\w*)\s+\(?\s*"([^"]+)"\s*\)?'
    r'\s*(?:(?://|/\*).*)?$', re.M)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def dts_lists(root):
    """[(arquivo, linha, [compatibles])] de todos os *.dts* (recursivo).

    Nao restringir a mt6899*: um .dtsi incluido com outro prefixo
    (ex.: rodin-*.dtsi de board) escaparia de todas as checagens.
    """
    dts = root / "arch/arm64/boot/dts/mediatek"
    out = []
    for f in sorted(dts.rglob("*.dts*")):
        if not f.is_file():
            continue
        body = strip_comments(f.read_text(errors="strict"))
        for m in COMPAT_LIST_RE.finditer(body):
            comps = re.findall(r'"([^"]*)"', m.group(1))
            out.append((str(f.relative_to(dts)), body[:m.start()].count("\n") + 1, comps))
    return out


def _const_enum(node, vals):
    if isinstance(node, dict):
        if isinstance(node.get("const"), str):
            vals.append(node["const"])
        vals += [v for v in node.get("enum", []) if isinstance(v, str)]
        for v in node.values():
            _const_enum(v, vals)
    elif isinstance(node, list):
        for v in node:
            _const_enum(v, vals)


def binding_declared(root):
    """Compatibles declarados (qualquer profundidade, sem examples)."""
    vals = set()

    def collect(node):
        if isinstance(node, dict):
            if "compatible" in node:
                got = []
                _const_enum(node["compatible"], got)
                vals.update(got)
            for v in node.values():
                collect(v)
        elif isinstance(node, list):
            for v in node:
                collect(v)

    bind = root / "Documentation/devicetree/bindings"
    for f in sorted(bind.rglob("*.yaml")):
        data = yaml.safe_load(f.read_text())
        if isinstance(data, dict):
            collect({k: v for k, v in data.items() if k != "examples"})
    return vals


def driver_compats(root):
    texts = []
    for base in ("drivers", "sound"):
        for f in sorted((root / base).rglob("*")):
            if f.suffix in (".c", ".h"):
                texts.append(f.read_text(errors="replace"))
    defines = {}
    for text in texts:
        for name, val in DEFINE_STR_RE.findall(text):
            defines.setdefault(name, set()).add(val)
    vals = set()
    for text in texts:
        vals.update(DRIVER_RE.findall(text))
        for name in DRIVER_MACRO_RE.findall(text):
            got = defines.get(name, set())
            if len(got) == 1:
                vals.update(got)
            else:
                # Fail-closed: macro sem define unico de string no
                # overlay nao pode sumir do cruzamento; a sentinela
                # reprova no conjunto exato driver-sem-no.
                vals.add(f"macro-compativel-nao-resolvida:{name}")
    return vals


def tsv_first_column(path):
    vals = set()
    for raw in pathlib.Path(path).read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            vals.add(line.split("\t")[0])
    return vals


def audit(lists, declared, drivers, upstream, baseline):
    """Retorna lista de erros (vazia = PASS). Puro, p/ mutantes."""
    errs = []
    covered = declared | upstream | baseline | FALLBACK_ONLY
    counts = Counter(c for _, _, comps in lists for c in comps)
    for fname, line, comps in lists:
        if not comps:
            errs.append(f"{fname}:{line}: compatible vazio")
            continue
        if comps[0] in FALLBACK_ONLY:
            errs.append(f"{fname}:{line}: fallback {comps[0]} em "
                        "1a posicao (sem compatible especifico)")
        for c in comps:
            if c not in covered:
                errs.append(f"{fname}:{line}: {c} sem binding local, "
                            "upstream pinado nem baseline")
        if "mediatek,mt6991-pcie" in comps and comps != [
                "mediatek,mt6991-pcie", "mediatek,mt8196-pcie"]:
            errs.append(f"{fname}:{line}: mt6991-pcie sem fallback "
                        f"mt8196-pcie obrigatorio upstream: {comps}")
    if counts["mediatek,mt6991-pcie"] != 2:
        errs.append(f"mt6991-pcie x{counts['mediatek,mt6991-pcie']} "
                    "!= 2 hosts (pcie0/pcie1)")
    for c in GENERIC_SINGLETON:
        if counts[c] != 1:
            errs.append(f"generico {c} x{counts[c]} != 1 "
                        "(singleton vendor, ver docstring)")
    orfao = declared - set(counts)
    if orfao != BINDING_ORFAO:
        errs.append(f"binding orfao {sorted(orfao)} != allowlist "
                    f"{sorted(BINDING_ORFAO)}")
    sem_no = drivers - set(counts)
    if sem_no != DRIVER_SEM_NO:
        errs.append(f"driver sem no {sorted(sem_no)} != allowlist "
                    f"{sorted(DRIVER_SEM_NO)}")
    return errs


def gather(root):
    ci = root / "scripts/ci"
    return (dts_lists(root), binding_declared(root),
            driver_compats(root),
            tsv_first_column(ci / "rodin-compatible-upstream-schema.tsv"),
            tsv_first_column(ci / "rodin-compatible-sem-schema.tsv"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    lists, declared, drivers, upstream, baseline = gather(root)
    errs = audit(lists, declared, drivers, upstream, baseline)
    uniq = {c for _, _, comps in lists for c in comps}
    print(f"cruzamento compatibles: nos={len(lists)} unicos={len(uniq)} "
          f"binding-declarado={len(declared)} driver-match={len(drivers)} "
          f"upstream={len(upstream)} baseline={len(baseline)}")
    for err in errs:
        print(f"FAIL {err}", file=sys.stderr)
    if errs:
        return 1
    print("cruzamento compatibles OK (fallback, orfaos e genericos "
          "pinados) NAO-FLASHABLE HW=0/190")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
