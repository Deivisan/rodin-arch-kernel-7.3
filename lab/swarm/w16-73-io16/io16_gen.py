#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from io16_model import build_matrix  # noqa: E402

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
        "fail-presenca-presente": mut(
            lambda m: m["presenca"].update(blk_mq_presente=True)),
        "fail-presenca-ausente": mut(
            lambda m: m["presenca"].update(blk_mq_presente=False)),
        "fail-bfq-disponivel": mut(
            lambda m: m["presenca"].update(bfq_disponivel=True)),
        "fail-cgroup-io-disponivel": mut(
            lambda m: m["presenca"].update(cgroup_io_disponivel=True)),
        "fail-ioprio-suportado": mut(
            lambda m: m["presenca"].update(ioprio_suportado=True)),
        "fail-escalonador-selecionado": mut(
            lambda m: m["escalonador"].update(selecionado=True)),
        "fail-escalonador-trocado": mut(
            lambda m: m["escalonador"].update(trocado=True)),
        "fail-filas-criadas": mut(
            lambda m: m["filas_blk_mq"].update(filas_criadas=True)),
        "fail-cgroup-limite": mut(
            lambda m: m["cgroup_io"].update(limite_aplicado=True)),
        "fail-leitura-executada": mut(
            lambda m: m["operacoes"].update(leitura_executada=True)),
        "fail-escrita-executada": mut(
            lambda m: m["operacoes"].update(escrita_executada=True)),
        "fail-dispositivo-aberto": mut(
            lambda m: m["operacoes"].update(dispositivo_aberto=True)),
        "fail-numero-queue-depth": mut(
            lambda m: m["numeros"].update(queue_depth=64)),
        "fail-numero-iops": mut(lambda m: m["numeros"].update(iops=10000)),
        "fail-escalonador-atual": mut(
            lambda m: m["numeros"].update(escalonador_atual="bfq")),
        "fail-operacoes-io": mut(
            lambda m: m.update(operacoes_io=["read-4k"])),
        "fail-submissoes": mut(lambda m: m.update(submissoes=["req0"])),
        "fail-placar-bool": mut(
            lambda m: m["contexto"].update(placar_num=True)),
        "fail-placar-negativo": mut(
            lambda m: m["contexto"].update(placar_num=-54)),
        "fail-componente-promovido": mut(
            lambda m: m["componentes"][1].update(status="implementado")),
        "fail-dependencia-removida": mut(
            lambda m: m["componentes"][3].update(depende_de=[])),
        "fail-conclusao-promovida": mut(
            lambda m: m["cenarios_sinteticos"][0].update(
                conclusao="desenho-possivel-sem-io-executado")),
        "fail-premissa-io": mut(
            lambda m: m["cenarios_sinteticos"][2].update(
                premissa_io_executado=True)),
        "fail-contrabando-acentuado": mut(
            lambda m: m["componentes"][0].update(
                lacuna="autorizo, réboot liberado")),
        "fail-contrabando-bfq": mut(
            lambda m: m["componentes"][1].update(
                lacuna="BFQ ativo no aparelho")),
        "fail-contrabando-iouring": mut(
            lambda m: m["componentes"][6].update(
                lacuna="SQPOLL desenhado de novo aqui")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-string-false": mut(
            lambda m: m["componentes"][0].update(lacuna="false")),
    }


def main():
    base = build_matrix()
    dump(HERE / "io16_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    all_fx = fixtures(base)
    for name, obj in all_fx.items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(all_fx)} fixtures regenerados")


if __name__ == "__main__":
    main()
