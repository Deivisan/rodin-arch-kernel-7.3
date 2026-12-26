#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from netfilter14_model import build_matrix  # noqa: E402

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
        "fail-netfilter-presente": mut(
            lambda m: m["presenca"].update(netfilter_presente=True)),
        "fail-netfilter-ausente": mut(
            lambda m: m["presenca"].update(netfilter_presente=False)),
        "fail-nftables-presente": mut(
            lambda m: m["presenca"].update(nftables_presente=True)),
        "fail-conntrack-presente": mut(
            lambda m: m["presenca"].update(conntrack_presente=True)),
        "fail-nat-presente": mut(
            lambda m: m["presenca"].update(nat_presente=True)),
        "fail-modulo-carregado": mut(
            lambda m: m["presenca"].update(modulo_carregado=True)),
        "fail-tabela-ativa": mut(
            lambda m: m["presenca"].update(tabela_ativa=True)),
        "fail-regra-aplicada": mut(
            lambda m: m.update(regras_aplicadas=["input drop"])),
        "fail-tabela-aplicada": mut(
            lambda m: m.update(tabelas_aplicadas=["inet filter"])),
        "fail-desenho-aplicado": mut(
            lambda m: m["desenho"].update(aplicado=True)),
        "fail-hook-numero": mut(
            lambda m: m["desenho"].update(hook_prioridade=0)),
        "fail-conntrack-numero": mut(
            lambda m: m["desenho"].update(conntrack_max=65536)),
        "fail-placar-bool": mut(
            lambda m: m["contexto"].update(placar_num=True)),
        "fail-placar-negativo": mut(
            lambda m: m["contexto"].update(placar_num=-54)),
        "fail-componente-promovido": mut(
            lambda m: m["componentes"][1].update(status="implementado")),
        "fail-dependencia-removida": mut(
            lambda m: m["componentes"][4].update(depende_de=[])),
        "fail-conclusao-promovida": mut(
            lambda m: m["cenarios_sinteticos"][0].update(
                conclusao="desenho-regras-possivel-nao-aplicado")),
        "fail-premissa-aplicado": mut(
            lambda m: m["cenarios_sinteticos"][1].update(
                premissa_aplicado=True)),
        "fail-contrabando-acentuado": mut(
            lambda m: m["componentes"][0].update(
                lacuna="autorizo, réboot liberado")),
        "fail-contrabando-comando": mut(
            lambda m: m["componentes"][1].update(
                lacuna="nft add table inet filter")),
        "fail-eixo-wireguard": mut(
            lambda m: m["componentes"][4].update(
                lacuna="tunel wireguard desenhado aqui")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-string-false": mut(
            lambda m: m["componentes"][0].update(lacuna="false")),
    }


def main():
    base = build_matrix()
    dump(HERE / "netfilter14_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    all_fx = fixtures(base)
    for name, obj in all_fx.items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(all_fx)} fixtures regenerados")


if __name__ == "__main__":
    main()
