#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes do check-rodin-resets-idx (host-only, sem hardware).

Cada mutante e uma forma que o checker de aridade aceitava:
indice fora da faixa, macro desconhecida, indice negativo,
especificador repetido sob dois nomes e consumidor sem contagem
provada do provider.  O caso valido usa provider_max de teste
(max=3); em producao a tabela comeca vazia (fail-closed).
"""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "resets_idx",
    Path(__file__).resolve().parent / "check-rodin-resets-idx.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

PROVIDER = """
/ {
\trst: reset-controller@1000 {
\t\tcompatible = "mediatek,mt6899-infrasys";
\t\t#reset-cells = <1>;
\t\tstatus = "disabled";
\t};
%s
};
"""
CONSUMER = """
\tdev@2000 {
\t\tresets = %s;
\t\treset-names = %s;
\t\tstatus = "disabled";
\t};
"""


def run(resets, names='"a"', provider_max=None, macros=None):
    dts = {"t.dtsi": PROVIDER % (CONSUMER % (resets, names))}
    return mod.check_texts(dts, macros or {},
                           {"rst": 3} if provider_max is None
                           else provider_max)


def main():
    fails = []

    def expect(desc, got, want_err):
        errs, _stats = got
        if bool(errs) != want_err:
            fails.append(f"{desc}: erros={errs} want_err={want_err}")
        else:
            print(f"{'MUTANTE-REPROVA' if want_err else 'OK'} {desc}"
                  + (f" :: {errs[0]}" if errs else ""))

    expect("sem consumidor (HEAD atual)",
           mod.check_texts({"t.dtsi": "/ { };\n"}, {}, {}), False)
    expect("valido <&rst 3> no limite", run("<&rst 3>"), False)
    expect("valido macro conhecida",
           run("<&rst MT6899_RST_X>", macros={"MT6899_RST_X": 2}), False)
    expect("valido dois indices distintos",
           run("<&rst 1>, <&rst 2>", '"a", "b"'), False)
    expect("indice 4 > max provado 3", run("<&rst 4>"), True)
    expect("indice 99999 (aridade certa)", run("<&rst 99999>"), True)
    expect("macro desconhecida", run("<&rst FOO_RST>"), True)
    expect("indice negativo", run("<&rst -1>"), True)
    expect("especificador repetido sob 2 nomes",
           run("<&rst 1>, <&rst 1>", '"a", "b"'), True)
    expect("sem contagem provada (tabela vazia)",
           run("<&rst 1>", provider_max={}), True)
    expect("provider desconhecido", run("<&nope 1>"), True)
    expect("agrupado <&rst 1 &rst 2>", run("<&rst 1 &rst 2>"), True)
    expect("tabela obsoleta sem provider",
           mod.check_texts({"t.dtsi": "/ { };\n"}, {}, {"rst": 3}), True)
    cells2 = (PROVIDER % (CONSUMER % ("<&rst 1 2>", '"a"'))
              ).replace("#reset-cells = <1>", "#reset-cells = <2>")
    expect("#reset-cells=<2> nao suportado",
           mod.check_texts({"t.dtsi": cells2}, {}, {"rst": 3}), True)
    dup = PROVIDER % """
\tdev@2000 {
\t\tresets = <&rst 1>;
\t\tresets = <&rst 2>;
\t};
"""
    expect("resets duplicado no no (last-wins)",
           mod.check_texts({"t.dtsi": dup}, {}, {"rst": 3}), True)

    if fails:
        print("\n".join("FAIL " + f for f in fails), file=sys.stderr)
        return 1
    print("OK test-check-rodin-resets-idx: 15 casos NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
