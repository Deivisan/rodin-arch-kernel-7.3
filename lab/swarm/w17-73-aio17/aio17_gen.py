#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aio17_model import build_matrix  # noqa: E402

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
            lambda m: m["presenca"].update(aio_presente=True)),
        "fail-presenca-ausente": mut(
            lambda m: m["presenca"].update(aio_presente=False)),
        "fail-config-habilitada": mut(
            lambda m: m["presenca"].update(config_aio_habilitada=True)),
        "fail-io-setup-disponivel": mut(
            lambda m: m["presenca"].update(
                syscall_io_setup_disponivel=True)),
        "fail-io-submit-disponivel": mut(
            lambda m: m["presenca"].update(
                syscall_io_submit_disponivel=True)),
        "fail-io-getevents-disponivel": mut(
            lambda m: m["presenca"].update(
                syscall_io_getevents_disponivel=True)),
        "fail-io-cancel-disponivel": mut(
            lambda m: m["presenca"].update(
                syscall_io_cancel_disponivel=True)),
        "fail-contexto-criado": mut(
            lambda m: m["contexto_aio"].update(criado=True)),
        "fail-submetido": mut(
            lambda m: m["submissao"].update(submetido=True)),
        "fail-iocb-enfileirado": mut(
            lambda m: m["submissao"].update(iocb_enfileirado=True)),
        "fail-evento-recebido": mut(
            lambda m: m["conclusao"].update(evento_recebido=True)),
        "fail-eventfd-sinalizado": mut(
            lambda m: m["conclusao"].update(eventfd_sinalizado=True)),
        "fail-cancelado": mut(
            lambda m: m["cancelamento"].update(cancelado=True)),
        "fail-cancelamento-confirmado": mut(
            lambda m: m["cancelamento"].update(confirmado=True)),
        "fail-odirect-suportado": mut(
            lambda m: m["presenca"].update(odirect_suportado_no_alvo=True)),
        "fail-numero-aio-max-nr": mut(
            lambda m: m["numeros"].update(aio_max_nr=65536)),
        "fail-numero-maxevents": mut(
            lambda m: m["numeros"].update(maxevents_contexto=128)),
        "fail-numero-alinhamento": mut(
            lambda m: m["numeros"].update(alinhamento_odirect_bytes=512)),
        "fail-ufs-escrita-permitida": mut(
            lambda m: m["ufs"].update(escrita_permitida=True)),
        "fail-ufs-comando-escrita": mut(
            lambda m: m["ufs"].update(comando_escrita_permitido=True)),
        "fail-comandos-escrita": mut(
            lambda m: m.update(comandos_escrita=["IOCB_CMD_PWRITE"])),
        "fail-submissoes": mut(lambda m: m.update(submissoes=["iocb0"])),
        "fail-placar-bool": mut(
            lambda m: m["contexto"].update(placar_num=True)),
        "fail-placar-negativo": mut(
            lambda m: m["contexto"].update(placar_num=-54)),
        "fail-componente-promovido": mut(
            lambda m: m["componentes"][2].update(status="implementado")),
        "fail-dependencia-removida": mut(
            lambda m: m["componentes"][2].update(depende_de=[])),
        "fail-conclusao-promovida": mut(
            lambda m: m["cenarios_sinteticos"][0].update(
                conclusao="desenho-possivel-sem-submissao-zero-write")),
        "fail-premissa-escrita": mut(
            lambda m: m["cenarios_sinteticos"][2].update(
                premissa_escrita_ufs=True)),
        "fail-contrabando-acentuado": mut(
            lambda m: m["componentes"][0].update(
                lacuna="autorizo, réboot liberado")),
        "fail-contrabando-iouring14": mut(
            lambda m: m["componentes"][2].update(
                lacuna="SQPOLL ativo no aparelho")),
        "fail-contrabando-aio-presente": mut(
            lambda m: m["componentes"][0].update(
                lacuna="AIO presente no aparelho")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-string-false": mut(
            lambda m: m["componentes"][0].update(lacuna="false")),
    }


def main():
    base = build_matrix()
    dump(HERE / "aio17_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    all_fx = fixtures(base)
    for name, obj in all_fx.items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(all_fx)} fixtures regenerados")


if __name__ == "__main__":
    main()
