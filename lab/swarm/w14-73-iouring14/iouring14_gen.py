#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iouring14_model import build_matrix  # noqa: E402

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
            lambda m: m["presenca"].update(iouring_presente=True)),
        "fail-presenca-ausente": mut(
            lambda m: m["presenca"].update(iouring_presente=False)),
        "fail-config-habilitada": mut(
            lambda m: m["presenca"].update(config_habilitada=True)),
        "fail-syscall-disponivel": mut(
            lambda m: m["presenca"].update(syscall_disponivel=True)),
        "fail-ring-criado": mut(
            lambda m: m["presenca"].update(ring_criado=True)),
        "fail-sqpoll-disponivel": mut(
            lambda m: m["presenca"].update(sqpoll_disponivel=True)),
        "fail-sqpoll-ativo": mut(lambda m: m["sqpoll"].update(ativo=True)),
        "fail-sqpoll-thread": mut(
            lambda m: m["sqpoll"].update(thread_criada=True)),
        "fail-fixed-suportados": mut(
            lambda m: m["presenca"].update(fixed_buffers_suportados=True)),
        "fail-fixed-registrados": mut(
            lambda m: m["fixed_buffers"].update(registrados=True)),
        "fail-fixed-pinados": mut(
            lambda m: m["fixed_buffers"].update(pinados=True)),
        "fail-numero-sq-entries": mut(
            lambda m: m["numeros"].update(sq_entries=128)),
        "fail-numero-fixed-count": mut(
            lambda m: m["numeros"].update(fixed_buffer_count=4)),
        "fail-ufs-escrita-permitida": mut(
            lambda m: m["ufs"].update(escrita_permitida=True)),
        "fail-ufs-opcode-escrita": mut(
            lambda m: m["ufs"].update(opcode_escrita_permitido=True)),
        "fail-opcodes-escrita": mut(
            lambda m: m.update(opcodes_escrita=["WRITE"])),
        "fail-submissoes": mut(lambda m: m.update(submissoes=["sqe0"])),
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
                conclusao="desenho-possivel-sem-sqpoll-fixed-zero-write")),
        "fail-premissa-escrita": mut(
            lambda m: m["cenarios_sinteticos"][2].update(
                premissa_escrita_ufs=True)),
        "fail-contrabando-acentuado": mut(
            lambda m: m["componentes"][0].update(
                lacuna="autorizo, réboot liberado")),
        "fail-contrabando-sqpoll": mut(
            lambda m: m["componentes"][2].update(
                lacuna="SQPOLL ativo no aparelho")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-string-false": mut(
            lambda m: m["componentes"][0].update(lacuna="false")),
    }


def main():
    base = build_matrix()
    dump(HERE / "iouring14_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    all_fx = fixtures(base)
    for name, obj in all_fx.items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(all_fx)} fixtures regenerados")


if __name__ == "__main__":
    main()
