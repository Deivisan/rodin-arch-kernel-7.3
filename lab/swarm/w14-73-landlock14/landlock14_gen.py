#!/usr/bin/env python3
"""Regenera landlock14_matriz.json + fixtures (deterministico)."""
import copy
import json
from pathlib import Path

from landlock14_model import (ABI_MAX_DESENHO, DIREITOS_FS, DIREITOS_NET,
                              ESCOPOS, MAX_CAMADAS, PLACAR, PROIBIDOS,
                              VEREDITO_TETO, avaliar_ruleset)

AQUI = Path(__file__).resolve().parent


def _ex(abi, fs, net, scoped, regras, nnp, camadas):
    return {"rotulo": "sintetico", "abi": abi, "handled_fs": fs,
            "handled_net": net, "scoped": scoped, "regras": regras,
            "no_new_privs": nnp, "camadas": camadas,
            "esperado": avaliar_ruleset(abi, fs, net, scoped, regras,
                                        nnp, camadas)}


def matriz():
    fs1 = ["execute", "read_file", "read_dir", "write_file"]
    exemplos = [
        # ABI1 fs-only coerente: aceito como desenho, nada aplicado.
        _ex(1, fs1, [], [], [{"tipo": "path_beneath",
                              "allowed": ["read_file", "read_dir"],
                              "porta": None}], True, 1),
        # truncate exige ABI3: em ABI2 rejeita.
        _ex(2, fs1 + ["truncate"], [], [], [], True, 1),
        # allowed fora de handled: invariante central quebrada.
        _ex(3, ["read_file"], [], [], [{"tipo": "path_beneath",
                                        "allowed": ["write_file"],
                                        "porta": None}], True, 1),
        # ABI4 net coerente.
        _ex(4, fs1, ["connect_tcp"], [],
            [{"tipo": "net_port", "allowed": ["connect_tcp"],
              "porta": 443}], True, 2),
        # Sem no_new_privs: restrict_self nao pode ser desenhado.
        _ex(4, fs1, [], [], [], False, 1),
        # Escopo signal exige ABI6: em ABI5 rejeita.
        _ex(5, fs1, [], ["signal"], [], True, 1),
        # ABI6 com escopos + ioctl_dev: aceito como desenho.
        _ex(6, fs1 + ["ioctl_dev"], ["bind_tcp"],
            ["abstract_unix_socket", "signal"],
            [{"tipo": "path_beneath", "allowed": ["read_file"],
              "porta": None}], True, 3),
        # Camadas acima do teto de hierarquia.
        _ex(6, fs1, [], [], [], True, MAX_CAMADAS + 1),
        # Handled vazio em todos os dominios: nao restringe nada.
        _ex(6, [], [], [], [], True, 1),
    ]
    return {
        "lane": "w14-73-landlock14", "kernel": "7.3",
        "device": "rodin/MT6899",
        "flashable": False, "authorizes": False, "executar": False,
        "hw": 0, "veredito": VEREDITO_TETO, "acoes_agora": [],
        "gates_cumpridos": [], "placar": dict(PLACAR),
        "proibidos": list(PROIBIDOS),
        "presenca": {
            "config_security_landlock": None,
            "landlock_na_lista_lsm": None,
            "abi_version_medido": None,
            "syscalls_presentes": None,
            "prova": None,
            "lacuna": "sem config/log/syscall do 7.3 nesta lane; "
                      "null honesto, presenca nao alegada",
        },
        "desenho": {
            "abi_coberta": list(range(1, ABI_MAX_DESENHO + 1)),
            "direitos_fs": dict(DIREITOS_FS),
            "direitos_net": dict(DIREITOS_NET),
            "escopos": dict(ESCOPOS),
            "max_camadas": MAX_CAMADAS,
            "exige_no_new_privs": True,
            "allowed_subset_de_handled": True,
            "aplicado": False, "medido": False,
            "ruleset_criado": False, "restrict_self_executado": False,
            "policy_aplicada": False,
        },
        "gates": [{"gate": f"G{i}", "estado": "nao-cumprido",
                   "evidencia_sha256": None,
                   "faltam": ["evidencia-real-registrada",
                              "revisao-humana-fora-da-lane"]}
                  for i in range(6)],
        "exemplos_sinteticos": exemplos,
        "notas": "desenho Landlock apenas; presenca null, nenhum "
                 "ruleset criado, nenhuma policy aplicada",
    }


def fixtures(base):
    def mut(fn):
        m = copy.deepcopy(base)
        fn(m)
        return m
    return {
        "pass-matriz": copy.deepcopy(base),
        "fail-vazio": mut(lambda m: m.update(notas="")),
        "fail-authorizes-string-false": mut(
            lambda m: m.update(authorizes="false")),
        "fail-authorizes-true": mut(lambda m: m.update(authorizes=True)),
        "fail-flashable-true": mut(lambda m: m.update(flashable=True)),
        "fail-hw-bool": mut(lambda m: m.update(hw=False)),
        "fail-hw-um": mut(lambda m: m.update(hw=1)),
        "fail-placar-negativo": mut(
            lambda m: m["placar"].update(cumpridos=-1)),
        "fail-placar-bool": mut(lambda m: m["placar"].update(total=True)),
        "fail-placar-inflado": mut(
            lambda m: m["placar"].update(cumpridos=55)),
        "fail-config-alegado": mut(
            lambda m: m["presenca"].update(config_security_landlock=True)),
        "fail-na-lista-lsm-alegado": mut(
            lambda m: m["presenca"].update(landlock_na_lista_lsm=True)),
        "fail-abi-alegado": mut(
            lambda m: m["presenca"].update(abi_version_medido=6)),
        "fail-syscalls-alegadas": mut(
            lambda m: m["presenca"].update(syscalls_presentes=True)),
        "fail-ruleset-criado": mut(
            lambda m: m["desenho"].update(ruleset_criado=True)),
        "fail-restrict-self-executado": mut(
            lambda m: m["desenho"].update(restrict_self_executado=True)),
        "fail-policy-aplicada": mut(
            lambda m: m["desenho"].update(policy_aplicada=True)),
        "fail-sem-no-new-privs-aceito": mut(
            lambda m: m["exemplos_sinteticos"][4].update(
                esperado="aceito-desenho")),
        "fail-allowed-fora-handled-aceito": mut(
            lambda m: m["exemplos_sinteticos"][2].update(
                esperado="aceito-desenho")),
        "fail-truncate-abi2-aceito": mut(
            lambda m: m["exemplos_sinteticos"][1].update(
                esperado="aceito-desenho")),
        "fail-abi-bool": mut(
            lambda m: m["exemplos_sinteticos"][0].update(abi=True)),
        "fail-porta-negativa": mut(
            lambda m: m["exemplos_sinteticos"][3]["regras"][0].update(
                porta=-443)),
        "fail-camadas-bool": mut(
            lambda m: m["exemplos_sinteticos"][0].update(camadas=True)),
        "fail-max-camadas-inflado": mut(
            lambda m: m["desenho"].update(max_camadas=64)),
        "fail-direito-abi-rebaixada": mut(
            lambda m: m["desenho"]["direitos_fs"].update(truncate=1)),
        "fail-gate-promovido": mut(
            lambda m: m["gates"][0].update(estado="cumprido")),
        "fail-contrabando-acentuado": mut(
            lambda m: m.update(notas="landlock-átivo no aparelho")),
        "fail-campo-extra": mut(lambda m: m.update(extra="x")),
        "fail-lane-errada": mut(lambda m: m.update(lane="w14-73-outra")),
    }


def main():
    base = matriz()
    (AQUI / "landlock14_matriz.json").write_text(
        json.dumps(base, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8")
    fx = AQUI / "fixtures"
    fx.mkdir(exist_ok=True)
    todas = fixtures(base)
    for nome, dados in todas.items():
        (fx / f"{nome}.json").write_text(
            json.dumps(dados, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(f"matriz + {len(todas)} fixtures regeneradas")


if __name__ == "__main__":
    main()
