#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from directio17_model import build_matrix  # noqa: E402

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
            lambda m: m["presenca"].update(o_direct_suportado=True)),
        "fail-presenca-ausente": mut(
            lambda m: m["presenca"].update(o_direct_suportado=False)),
        "fail-iomap-dio-presente": mut(
            lambda m: m["presenca"].update(iomap_dio_presente=True)),
        "fail-fs-f2fs-dio": mut(
            lambda m: m["presenca"].update(fs_f2fs_dio_suportado=True)),
        "fail-bypass-disponivel": mut(
            lambda m: m["presenca"].update(
                bypass_pagecache_disponivel=True)),
        "fail-arquivo-aberto": mut(
            lambda m: m["abertura"].update(arquivo_aberto=True)),
        "fail-flag-aplicada": mut(
            lambda m: m["abertura"].update(flag_aplicada=True)),
        "fail-alinhamento-validado": mut(
            lambda m: m["alinhamento"].update(validado=True)),
        "fail-buffer-alocado": mut(
            lambda m: m["alinhamento"].update(buffer_alocado=True)),
        "fail-dio-submetido": mut(
            lambda m: m["caminho_dio"].update(submetido=True)),
        "fail-fallback-observado": mut(
            lambda m: m["caminho_dio"].update(fallback_observado=True)),
        "fail-leitura-direta": mut(
            lambda m: m["operacoes"].update(
                leitura_direta_executada=True)),
        "fail-escrita-direta": mut(
            lambda m: m["operacoes"].update(
                escrita_direta_executada=True)),
        "fail-dispositivo-aberto": mut(
            lambda m: m["operacoes"].update(dispositivo_aberto=True)),
        "fail-numero-alinhamento": mut(
            lambda m: m["numeros"].update(alinhamento_buffer_bytes=512)),
        "fail-numero-bloco-logico": mut(
            lambda m: m["numeros"].update(
                tamanho_bloco_logico_bytes=4096)),
        "fail-numero-iops": mut(lambda m: m["numeros"].update(iops=10000)),
        "fail-operacoes-io": mut(
            lambda m: m.update(operacoes_io=["dio-read-4k"])),
        "fail-submissoes": mut(lambda m: m.update(submissoes=["dio0"])),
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
        "fail-contrabando-o-direct": mut(
            lambda m: m["componentes"][1].update(
                lacuna="O_DIRECT ativo no aparelho")),
        "fail-contrabando-dd": mut(
            lambda m: m["componentes"][6].update(
                lacuna="dd if=/dev/zero oflag=direct rodado")),
        "fail-contrabando-iouring": mut(
            lambda m: m["componentes"][6].update(
                lacuna="SQPOLL desenhado de novo aqui")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-string-false": mut(
            lambda m: m["componentes"][0].update(lacuna="false")),
    }


def main():
    base = build_matrix()
    dump(HERE / "directio17_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    all_fx = fixtures(base)
    for name, obj in all_fx.items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(all_fx)} fixtures regenerados")


if __name__ == "__main__":
    main()
