#!/usr/bin/env python3
"""Regenera matriz.json + fixtures da lane w14-73-seccomp14."""
import copy
import hashlib
import json
from pathlib import Path

from seccomp14_policy import (ACAO_PADRAO_PROPOSTA, ALLOWLIST_PROPOSTA,
                              ARCH_ALVO, GATE_ENFORCING, ITENS, PLACAR,
                              PROIBIDOS, VEREDITO_TETO, avaliar_filtro)

AQUI = Path(__file__).resolve().parent
SHA_SINT = hashlib.sha256(b"programa-sintetico-seccomp14").hexdigest()
BASE = list(ALLOWLIST_PROPOSTA)


def matriz():
    itens = [{
        "nome": n, "classe": c,
        "compilado": None, "presente": None, "aplicado": None,
        "modo": None, "filtro_sha256": None, "carga_rc": None,
        "prova": None,
        "lacuna": "sem config/log/proc do 7.3 nesta lane; null honesto",
    } for n, c in ITENS]
    exemplos = []
    for allow, acao, arch, nnp, sha, rc in [
        (BASE, "log", True, True, None, None),
        (BASE, "errno", True, True, SHA_SINT, 0),
        (BASE + ["mount"], "errno", True, True, SHA_SINT, 0),
        (BASE, "allow", True, True, SHA_SINT, 0),
        (BASE, "errno", False, True, SHA_SINT, 0),
        (BASE, "errno", True, False, SHA_SINT, 0),
        (BASE, "kill-process", True, True, None, None),
        (BASE + ["read"], "log", True, True, None, None),
        (BASE + ["syscall_inventada"], "log", True, True, None, None),
    ]:
        exemplos.append({
            "rotulo": "sintetico", "allowlist": list(allow),
            "acao_padrao": acao, "arch_check": arch, "no_new_privs": nnp,
            "programa_sha256": sha, "carga_rc": rc,
            "esperado": avaliar_filtro(list(allow), acao, arch, nnp, sha, rc)})
    return {
        "lane": "w14-73-seccomp14", "kernel": "7.3",
        "device": "rodin/MT6899",
        "flashable": False, "authorizes": False, "executar": False,
        "hw": 0, "veredito": VEREDITO_TETO, "acoes_agora": [],
        "gates_cumpridos": [], "placar": dict(PLACAR),
        "proibidos": list(PROIBIDOS),
        "politica": {
            "arch_alvo": ARCH_ALVO,
            "allowlist_proposta": list(ALLOWLIST_PROPOSTA),
            "acao_padrao_proposta": ACAO_PADRAO_PROPOSTA,
            "arch_check_obrigatorio": True,
            "no_new_privs_obrigatorio": True,
            "modo_medido": None, "config_medido": None,
            "gate_enforcing": dict(GATE_ENFORCING),
            "aplicado": False, "medido": False},
        "itens": itens,
        "gates": [{"gate": f"G{i}", "estado": "nao-cumprido",
                   "evidencia_sha256": None,
                   "faltam": ["evidencia-real-registrada",
                              "revisao-humana-fora-da-lane"]}
                  for i in range(6)],
        "exemplos_sinteticos": exemplos,
        "notas": "desenho seccomp; presenca/modo null, nenhum filtro alegado",
    }


def _item(m, nome):
    return next(x for x in m["itens"] if x["nome"] == nome)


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
        "fail-presenca-alegada": mut(
            lambda m: _item(m, "config-seccomp-filter").update(presente=True)),
        "fail-filtro-alegado-sem-prova": mut(
            lambda m: _item(m, "syscall-seccomp").update(aplicado=True)),
        "fail-modo-alegado": mut(
            lambda m: _item(m, "ret-errno").update(modo="filter")),
        "fail-sha256-malformado": mut(
            lambda m: m["exemplos_sinteticos"][1].update(programa_sha256="abc")),
        "fail-carga-rc-nao-zero": mut(
            lambda m: m["exemplos_sinteticos"][1].update(carga_rc=1)),
        "fail-carga-rc-bool": mut(
            lambda m: m["exemplos_sinteticos"][1].update(carga_rc=False)),
        "fail-syscall-perigosa-aceita": mut(
            lambda m: m["exemplos_sinteticos"][2].update(esperado="aceito-desenho")),
        "fail-default-allow-aceito": mut(
            lambda m: m["exemplos_sinteticos"][3].update(esperado="aceito-desenho")),
        "fail-sem-arch-check-aceito": mut(
            lambda m: m["exemplos_sinteticos"][4].update(esperado="aceito-desenho")),
        "fail-sem-no-new-privs-aceito": mut(
            lambda m: m["exemplos_sinteticos"][5].update(esperado="aceito-desenho")),
        "fail-enforcing-sem-programa-aceito": mut(
            lambda m: m["exemplos_sinteticos"][6].update(esperado="aceito-desenho")),
        "fail-arch-check-string": mut(
            lambda m: m["exemplos_sinteticos"][0].update(arch_check="true")),
        "fail-modo-medido-inventado": mut(
            lambda m: m["politica"].update(modo_medido="filter")),
        "fail-acao-padrao-allow": mut(
            lambda m: m["politica"].update(acao_padrao_proposta="allow")),
        "fail-gate-enforcing-autorizado": mut(
            lambda m: m["politica"]["gate_enforcing"].update(
                transicao_autorizada=True)),
        "fail-dias-log-negativo": mut(
            lambda m: m["politica"]["gate_enforcing"].update(dias_log_min=-7)),
        "fail-gate-promovido": mut(
            lambda m: m["gates"][0].update(estado="cumprido")),
        "fail-contrabando-acentuado": mut(
            lambda m: m.update(notas="fíltro-aplicado no aparelho")),
        "fail-campo-extra": mut(lambda m: m.update(extra="x")),
        "fail-lane-errada": mut(lambda m: m.update(lane="w14-73-outra")),
    }


def main():
    base = matriz()
    (AQUI / "matriz.json").write_text(
        json.dumps(base, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    fx = AQUI / "fixtures"
    fx.mkdir(exist_ok=True)
    dados = fixtures(base)
    for nome, conteudo in dados.items():
        (fx / f"{nome}.json").write_text(
            json.dumps(conteudo, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(f"matriz + {len(dados)} fixtures regeneradas")


if __name__ == "__main__":
    main()
