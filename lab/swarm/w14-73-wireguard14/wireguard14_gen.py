#!/usr/bin/env python3
"""Regenera matriz + fixtures fail (>=12) de forma deterministica.

Fixtures usam apenas marcadores sinteticos sem formato real: nenhum
IP, hostname ou chave (nem de mentira com formato real) entra na lane.
"""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wireguard14_model import build_matrix  # noqa: E402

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
        "fail-hw-um": mut(lambda m: m.update(hw=1)),
        "fail-kernel-66": mut(lambda m: m.update(kernel_version="6.6")),
        "fail-chave-extra": mut(lambda m: m.update(extra="x")),
        "fail-interface-alegada": mut(
            lambda m: m["presenca"].update(interface="interface-sintetica")),
        "fail-chave-privada-alegada": mut(
            lambda m: m["presenca"].update(chave_privada="material-sintetico")),
        "fail-chave-publica-alegada": mut(
            lambda m: m["presenca"].update(chave_publica="material-sintetico")),
        "fail-peer-alegado": mut(
            lambda m: m["presenca"].update(peer="peer-sintetico")),
        "fail-endpoint-alegado": mut(
            lambda m: m["presenca"].update(endpoint="endpoint-sintetico")),
        "fail-allowed-ips-alegado": mut(
            lambda m: m["presenca"].update(allowed_ips=["rede-sintetica"])),
        "fail-porta-alegada": mut(
            lambda m: m["presenca"].update(porta_escuta=0)),
        "fail-handshake-alegado": mut(
            lambda m: m["presenca"].update(handshake="instante-sintetico")),
        "fail-config-alegada": mut(
            lambda m: m["presenca"].update(arquivo_config="config-sintetica")),
        "fail-presenca-false": mut(
            lambda m: m["presenca"].update(modulo_carregado=False)),
        "fail-presenca-ausente": mut(
            lambda m: m["presenca"].pop("rota_tunel")),
        "fail-tunel-ativo": mut(
            lambda m: m["estado"].update(tunel="tunel ativo")),
        "fail-peer-conectado-acentuado": mut(
            lambda m: m["estado"].update(peer="peer conectádo")),
        "fail-politica-gerar-chave": mut(
            lambda m: m["politica"].update(gerar_chave=True)),
        "fail-privacidade-registrada": mut(
            lambda m: m["privacidade"].update(ip_real_registrado=True)),
        "fail-cobertura-incompleta": mut(
            lambda m: m.update(
                alegacoes_sinteticas=m["alegacoes_sinteticas"][:-1])),
        "fail-veredito-aprovado": mut(
            lambda m: m["alegacoes_sinteticas"][0].update(veredito="aprovada")),
        "fail-gates-cumpridos": mut(lambda m: m.update(gates_cumpridos=["G0"])),
        "fail-acoes-agora": mut(lambda m: m.update(acoes_agora=["conectar"])),
        "fail-teto-promovido": mut(lambda m: m.update(teto="liberado")),
    }


def main():
    base = build_matrix()
    dump(HERE / "wireguard14_matrix.json", base)
    fx = HERE / "fixtures"
    fx.mkdir(exist_ok=True)
    for name, obj in fixtures(base).items():
        dump(fx / f"{name}.json", obj)
    print(f"matriz + {len(fixtures(base))} fixtures regenerados")


if __name__ == "__main__":
    main()
