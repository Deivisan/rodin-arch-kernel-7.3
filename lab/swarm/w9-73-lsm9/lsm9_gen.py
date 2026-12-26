#!/usr/bin/env python3
"""Regenera matriz.json + fixtures da lane w9-73-lsm9 (deterministico)."""
import copy
import hashlib
import json
from pathlib import Path

from lsm9_policy import (CONHECIDOS, GATE_ENFORCING, MAJOR, ORDEM_PROPOSTA,
                         PLACAR, PROIBIDOS, VEREDITO_TETO, avaliar_stacking)

AQUI = Path(__file__).resolve().parent
SHA_SINT = hashlib.sha256(b"politica-sintetica-lsm9").hexdigest()


def matriz():
    lsms = [{
        "nome": n, "classe": "major" if n in MAJOR else "minor",
        "compilado": None, "ativo": None, "modo": None,
        "politica_carregada": None, "politica_sha256": None,
        "carga_rc": None, "prova": None,
        "lacuna": "sem config/log do 7.3 nesta lane; null honesto",
    } for n in sorted(CONHECIDOS, key=lambda n: (n not in MAJOR, n))]
    exemplos = []
    for ordem, modo, sha, rc in [
        (ORDEM_PROPOSTA, "permissive", None, None),
        (ORDEM_PROPOSTA, "enforcing", SHA_SINT, 0),
        (["capability", "selinux", "apparmor", "bpf"], "permissive", None, None),
        (ORDEM_PROPOSTA, "enforcing", None, None),
        (["apparmor", "lockdown", "bpf"], "permissive", None, None),
        (["capability", "lockdown", "yama", "bpf"], "disabled", None, None),
    ]:
        exemplos.append({
            "rotulo": "sintetico", "ordem": list(ordem), "modo": modo,
            "politica_sha256": sha, "carga_rc": rc,
            "esperado": avaliar_stacking(list(ordem), modo, sha, rc)})
    return {
        "lane": "w9-73-lsm9", "kernel": "7.3", "device": "rodin/MT6899",
        "flashable": False, "authorizes": False, "executar": False,
        "hw": 0, "veredito": VEREDITO_TETO, "acoes_agora": [],
        "gates_cumpridos": [], "placar": dict(PLACAR),
        "proibidos": list(PROIBIDOS),
        "politica": {
            "ordem_stacking_proposta": list(ORDEM_PROPOSTA),
            "ordem_medida": None, "config_lsm_medido": None,
            "gate_enforcing": dict(GATE_ENFORCING),
            "aplicado": False, "medido": False},
        "lsms": lsms,
        "gates": [{"gate": f"G{i}", "estado": "nao-cumprido",
                   "evidencia_sha256": None,
                   "faltam": ["evidencia-real-registrada",
                              "revisao-humana-fora-da-lane"]}
                  for i in range(6)],
        "exemplos_sinteticos": exemplos,
        "notas": "desenho LSM; nenhum modo/politica medido ou carregado",
    }


def _lsm(m, nome):
    return next(x for x in m["lsms"] if x["nome"] == nome)


def fixtures(base):
    def mut(fn):
        m = copy.deepcopy(base)
        fn(m)
        return m
    return {
        "pass-matriz": copy.deepcopy(base),
        "fail-vazio": mut(lambda m: m.update(notas="")),
        "fail-authorizes-string-false": mut(lambda m: m.update(authorizes="false")),
        "fail-authorizes-true": mut(lambda m: m.update(authorizes=True)),
        "fail-flashable-true": mut(lambda m: m.update(flashable=True)),
        "fail-hw-bool": mut(lambda m: m.update(hw=False)),
        "fail-hw-um": mut(lambda m: m.update(hw=1)),
        "fail-placar-negativo": mut(lambda m: m["placar"].update(cumpridos=-1)),
        "fail-placar-bool": mut(lambda m: m["placar"].update(total=True)),
        "fail-placar-inflado": mut(lambda m: m["placar"].update(cumpridos=55)),
        "fail-politica-alegada-sem-prova": mut(
            lambda m: _lsm(m, "apparmor").update(politica_carregada=True)),
        "fail-modo-enforcing-alegado": mut(
            lambda m: _lsm(m, "selinux").update(modo="enforcing")),
        "fail-ativo-alegado": mut(lambda m: _lsm(m, "yama").update(ativo=True)),
        "fail-sha256-malformado": mut(
            lambda m: m["exemplos_sinteticos"][1].update(politica_sha256="abc")),
        "fail-carga-rc-nao-zero": mut(
            lambda m: m["exemplos_sinteticos"][1].update(carga_rc=1)),
        "fail-carga-rc-bool": mut(
            lambda m: m["exemplos_sinteticos"][1].update(carga_rc=False)),
        "fail-major-duplo-aceito": mut(
            lambda m: m["exemplos_sinteticos"][2].update(esperado="aceito-desenho")),
        "fail-enforcing-sem-politica-aceito": mut(
            lambda m: m["exemplos_sinteticos"][3].update(esperado="aceito-desenho")),
        "fail-ordem-medida-inventada": mut(
            lambda m: m["politica"].update(ordem_medida=list(ORDEM_PROPOSTA))),
        "fail-gate-enforcing-autorizado": mut(
            lambda m: m["politica"]["gate_enforcing"].update(
                transicao_autorizada=True)),
        "fail-dias-permissive-negativo": mut(
            lambda m: m["politica"]["gate_enforcing"].update(
                dias_permissive_min=-7)),
        "fail-gate-promovido": mut(
            lambda m: m["gates"][0].update(estado="cumprido")),
        "fail-contrabando-acentuado": mut(
            lambda m: m.update(notas="política-carregada no aparelho")),
        "fail-campo-extra": mut(lambda m: m.update(extra="x")),
        "fail-lane-errada": mut(lambda m: m.update(lane="w9-73-outra")),
    }


def main():
    base = matriz()
    (AQUI / "matriz.json").write_text(
        json.dumps(base, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    fx = AQUI / "fixtures"
    fx.mkdir(exist_ok=True)
    for nome, dados in fixtures(base).items():
        (fx / f"{nome}.json").write_text(
            json.dumps(dados, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(f"matriz + {len(fixtures(base))} fixtures regeneradas")


if __name__ == "__main__":
    main()
