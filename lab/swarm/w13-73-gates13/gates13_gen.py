#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gates13_model import build_matrix  # noqa: E402

HERE = Path(__file__).resolve().parent


def dump(p, obj):
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
                 encoding="utf-8")


def fixtures(base):
    def mut(fn):
        m = copy.deepcopy(base)
        fn(m)
        return m
    return {
        "fail-authorizes-true": mut(lambda m: m.update(authorizes=True)),
        "fail-authorizes-string": mut(lambda m: m.update(authorizes="false")),
        "fail-authorizes-zero": mut(lambda m: m.update(authorizes=0)),
        "fail-flashable-true": mut(lambda m: m.update(flashable=True)),
        "fail-hw-bool": mut(lambda m: m.update(hw=False)),
        "fail-hw-negativo": mut(lambda m: m.update(hw=-1)),
        "fail-hw-um": mut(lambda m: m.update(hw=1)),
        "fail-gate-promovido": mut(
            lambda m: m["gates"][0].update(status="cumprido")),
        "fail-gates-cumpridos": mut(lambda m: m.update(gates_cumpridos=["G0"])),
        "fail-dag-enfraquecido": mut(
            lambda m: m["gates"][5].update(depende_de=["G3"])),
        "fail-dag-aresta-extra": mut(
            lambda m: m["gates"][3].update(depende_de=["G1", "G2"])),
        "fail-afetados-subestimado": mut(
            lambda m: m["cenarios_sinteticos"][0].update(afetados=["G1"])),
        "fail-preservado-invalido": mut(
            lambda m: m["cenarios_sinteticos"][0].update(preservados=["G5"])),
        "fail-alterado-desconhecido": mut(
            lambda m: m["cenarios_sinteticos"][0].update(alterados=["G6"])),
        "fail-cobertura-incompleta": mut(
            lambda m: m.update(cenarios_sinteticos=m["cenarios_sinteticos"][:1])),
        "fail-rotulo-ausente": mut(
            lambda m: m["cenarios_sinteticos"][0].update(rotulo="evidencia")),
        "fail-politica-aplicada": mut(
            lambda m: m["politica"].update(aplicado=True)),
        "fail-contrabando-acentuado": mut(
            lambda m: m["gates"][0].update(lacuna="autorizo gravar, réboot")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-kernel-66": mut(lambda m: m.update(kernel_version="6.6")),
    }


def main():
    base = build_matrix()
    dump(HERE / "gates13_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    for name, obj in fixtures(base).items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(fixtures(base))} fixtures regenerados")


if __name__ == "__main__":
    main()
