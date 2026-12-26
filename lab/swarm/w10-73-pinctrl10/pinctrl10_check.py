#!/usr/bin/env python3
"""Checker fail-closed de proveniencia de defines pinfunc (w10-73-pinctrl10).

NAO-FLASHABLE, HW=0, authorizes=false. Eixo novo: gramatica do nome do
define x pino x mux x citacao da fonte primaria citada
(mt6899-pinfunc.h, fora do corpus). Nao cobre estados/config eletrica
(w1-73-pinctrl), contrato gpiod (w1-73-gpio) nem tempo (w7-73-gpio7).
Sem o header vendor, funcao alternativa nao existe neste corpus:
mux>0 ou funcao != 'gpio' e invencao. Qualquer duvida => FAIL.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pinctrl10_model as model  # noqa: E402

TOP = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
       "source", "defines", "claimed", "actions_taken"}
SOURCE_KEYS = {"header", "in_corpus", "citation_required"}
DEFINE_KEYS = {"name", "pin", "mux", "function", "status", "citation"}
CLAIMED_KEYS = {"total", "proven_mux0", "unknown", "alt_functions",
                "complete_proven_set"}


def is_int(x):
    return type(x) is int  # bool rejeitado


def exact_keys(obj, keys, label, errs):
    if type(obj) is not dict or set(obj) != keys:
        errs.append(f"{label}: chaves devem ser exatamente {sorted(keys)}")
        return False
    return True


def check(doc):
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if not exact_keys(doc, TOP, "topo", errs):
        return errs
    if doc["lane"] != "w10-73-pinctrl10":
        errs.append("lane != w10-73-pinctrl10")
    if doc["kernel"] != "7.3":
        errs.append("kernel != 7.3")
    if doc["flashable"] is not False:
        errs.append("flashable deve ser false (bool)")
    if doc["authorizes"] is not False:
        errs.append("authorizes deve ser false (bool)")
    if not is_int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")
    if doc["actions_taken"] != []:
        errs.append("actions_taken deve ser [] (zero escrita no aparelho)")

    src = doc["source"]
    if exact_keys(src, SOURCE_KEYS, "source", errs):
        if src["header"] != model.HEADER:
            errs.append(f"source.header deve ser {model.HEADER} (fonte citada)")
        # Header vendor fora do corpus (w1-73-pinctrl): alegar presenca
        # sem prova e proveniencia inventada.
        if src["in_corpus"] is not False:
            errs.append("source.in_corpus deve ser false (header fora do corpus)")
        if src["citation_required"] is not True:
            errs.append("source.citation_required deve ser true")

    defines = doc["defines"]
    if type(defines) is not list or not 1 <= len(defines) <= 235:
        errs.append("defines: lista de 1..235 entradas")
        defines = defines if type(defines) is list else []
    prev_pin = None
    for e in defines:
        if not exact_keys(e, DEFINE_KEYS, "define", errs):
            continue
        pin, mux = e["pin"], e["mux"]
        if not is_int(pin) or not model.PIN_MIN <= pin <= model.PIN_MAX:
            errs.append(f"pin inteiro em [{model.PIN_MIN},{model.PIN_MAX}]: {pin!r}")
            continue
        # Nome canonico e consistente com o pino: GPIO021 / GPIO21 pin=22
        # escondem duplicado/conflito e reprovam.
        if model.parse_name(e["name"]) != pin or e["name"] != model.canonical_name(pin):
            errs.append(f"name deve ser exatamente GPIO{pin}: {e['name']!r}")
        if prev_pin is not None and pin <= prev_pin:
            errs.append("defines: pin estritamente crescente (sem duplicado)")
        prev_pin = pin
        if mux is not None and not is_int(mux):
            errs.append(f"mux deve ser inteiro ou null: {mux!r}")
        elif is_int(mux) and mux != 0:
            errs.append("mux != 0: funcao alternativa inventada (sem header vendor)")
        if e["status"] == "proven-mux0":
            if pin not in model.PROVEN_MUX0:
                errs.append(f"GPIO{pin}: proven-mux0 fora dos 17 provados (0064)")
            if mux != 0 or not is_int(mux):
                errs.append(f"GPIO{pin}: proven-mux0 exige mux inteiro 0")
            if e["function"] != "gpio":
                errs.append(f"GPIO{pin}: funcao provada e so 'gpio': {e['function']!r}")
            if e["citation"] != model.CITATION:
                errs.append(f"GPIO{pin}: citation deve ser {model.CITATION!r}")
        elif e["status"] == "unknown":
            # Desconhecido honesto nao carrega mux/funcao/citacao: qualquer
            # um dos tres seria fato inventado sobre o header ausente.
            if mux is not None or e["function"] is not None or e["citation"] is not None:
                errs.append(f"GPIO{pin}: unknown exige mux/function/citation null")
        else:
            errs.append(f"status invalido: {e['status']!r}")

    claimed = doc["claimed"]
    if exact_keys(claimed, CLAIMED_KEYS, "claimed", errs):
        for k in ("total", "proven_mux0", "unknown", "alt_functions"):
            if not is_int(claimed[k]) or claimed[k] < 0:
                errs.append(f"claimed.{k} deve ser inteiro >= 0")
        if type(claimed["complete_proven_set"]) is not bool:
            errs.append("claimed.complete_proven_set deve ser bool")
        expected = model.recount(defines)
        if claimed != expected:
            errs.append(f"claimed diverge do recalculo: {claimed!r} != {expected!r}")
        if expected["alt_functions"] != 0:
            errs.append("alt_functions deve ser 0 (nenhuma funcao alt provada)")
    return errs


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    fixtures_mode = argv == ["--fixtures"]
    if fixtures_mode:
        paths = sorted(glob.glob(os.path.join(here, "fixtures", "*.json")))
        if not paths:
            print("FAIL: nenhuma fixture")
            return 1
    elif len(argv) == 1 and not argv[0].startswith("-"):
        paths = argv
    else:
        print("uso: pinctrl10_check.py --fixtures | <arquivo.json>")
        return 2
    rc = 0
    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as exc:
            print(f"FAIL {os.path.basename(path)}: {exc}")
            rc = 1
            continue
        errs = check(doc)
        name = os.path.basename(path)
        # --fixtures: convencao pass-/fail-; arquivo avulso: rc = validade.
        if fixtures_mode and name.startswith("fail-"):
            ok = bool(errs)
        else:
            ok = not errs
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f": {errs}" if errs else ""))
        if not ok:
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
