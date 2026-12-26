#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kvm13_model import build_matrix  # noqa: E402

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
        "fail-vazio": {},
        "fail-el2-presente": mut(
            lambda m: m["presenca"].update(el2_presente=True)),
        "fail-el2-ausente": mut(
            lambda m: m["presenca"].update(el2_presente=False)),
        "fail-hyp-mode": mut(lambda m: m["presenca"].update(hyp_mode="vhe")),
        "fail-kvm-presente": mut(
            lambda m: m["presenca"].update(kvm_presente=True)),
        "fail-dev-kvm": mut(
            lambda m: m["presenca"].update(dev_kvm_presente=True)),
        "fail-modulo-carregado": mut(
            lambda m: m["presenca"].update(modulo_carregado=True)),
        "fail-vm-execucao": mut(
            lambda m: m["presenca"].update(vm_em_execucao=True)),
        "fail-vms-nao-vazio": mut(lambda m: m.update(vms=["guest1"])),
        "fail-vgic-its": mut(
            lambda m: m["vgic"].update(vgic_its_presente=True)),
        "fail-lpi-virtual": mut(
            lambda m: m["vgic"].update(lpi_virtual_presente=True)),
        "fail-gic-its": mut(lambda m: m["contexto_dt"].update(gic_its=True)),
        "fail-stage2-numero": mut(lambda m: m["stage2"].update(ipa_bits=40)),
        "fail-stage2-aplicado": mut(
            lambda m: m["stage2"].update(aplicado=True)),
        "fail-ram-bool": mut(lambda m: m["contexto_dt"].update(ram_gib=True)),
        "fail-cntfrq-negativo": mut(
            lambda m: m["contexto_dt"].update(cntfrq_mhz=-13)),
        "fail-componente-promovido": mut(
            lambda m: m["componentes"][1].update(status="implementado")),
        "fail-dependencia-removida": mut(
            lambda m: m["componentes"][1].update(depende_de=[])),
        "fail-conclusao-promovida": mut(
            lambda m: m["cenarios_sinteticos"][0].update(
                conclusao="desenho-stage2-possivel-sem-vgic-its")),
        "fail-premissa-its": mut(
            lambda m: m["cenarios_sinteticos"][2].update(premissa_its=True)),
        "fail-contrabando-acentuado": mut(
            lambda m: m["componentes"][0].update(
                lacuna="autorizo, réboot liberado")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-string-false": mut(
            lambda m: m["componentes"][0].update(lacuna="false")),
    }


def main():
    base = build_matrix()
    dump(HERE / "kvm13_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    all_fx = fixtures(base)
    for name, obj in all_fx.items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(all_fx)} fixtures regenerados")


if __name__ == "__main__":
    main()
