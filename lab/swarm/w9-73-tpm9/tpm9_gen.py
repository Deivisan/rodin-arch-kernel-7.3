#!/usr/bin/env python3
"""Regenera matriz.json + fixtures da lane w9-73-tpm9 (deterministico)."""
import copy
import json
from pathlib import Path

from tpm9_policy import (BANCOS, BANCOS_ACEITOS, ENROLL, OPS, OPS_LEITURA,
                         PLACAR, PROIBIDOS, USO_PCR, VEREDITO_TETO,
                         avaliar_pedido)

AQUI = Path(__file__).resolve().parent
DIGEST_SINT = "ab" * 32  # sintetico de forma; alegar valor reprova


def matriz():
    exemplos = []
    for op, pcr, banco, dg in [
        ("get-capability", None, None, None),
        ("pcr-read", 7, "sha256", None),
        ("pcr-read", 4, "sha384", None),
        ("pcr-read", 7, "sha1", None),
        ("pcr-read", 24, "sha256", None),
        ("pcr-read", 7, "sha256", DIGEST_SINT),
        ("enroll", None, None, None),
        ("quote", None, None, None),
        ("pcr-extend", 8, "sha256", DIGEST_SINT),
    ]:
        exemplos.append({
            "rotulo": "sintetico", "operacao": op, "pcr": pcr,
            "banco": banco, "digest_hex": dg,
            "esperado": avaliar_pedido(op, pcr, banco, dg)})
    return {
        "lane": "w9-73-tpm9", "kernel": "7.3", "device": "rodin/MT6899",
        "flashable": False, "authorizes": False, "executar": False,
        "hw": 0, "veredito": VEREDITO_TETO, "acoes_agora": [],
        "gates_cumpridos": [], "placar": dict(PLACAR),
        "proibidos": list(PROIBIDOS),
        "desenho": {
            "transporte_proposto": "tee-ta", "tpm_discreto": None,
            "ftpm_ta_presente": None, "tee_tipo": None,
            "interface_medida": None, "enroll": dict(ENROLL),
            "aplicado": False, "medido": False},
        "bancos_pcr": [{
            "banco": b, "digest_bytes": BANCOS[b],
            "aceito_desenho": b in BANCOS_ACEITOS,
            "valor_pcr": None, "prova": None,
            "lacuna": "sem TA/interface medidos nesta lane; PCR null",
        } for b in sorted(BANCOS)],
        "pcrs": [{"indice": i, "uso_proposto": USO_PCR[i],
                  "valor": None, "medido": None} for i in range(24)],
        "operacoes": [{
            "nome": n,
            "classe": "leitura-desenho" if n in OPS_LEITURA else "proibida",
            "autorizado": False, "executado": False} for n in OPS],
        "gates": [{"gate": f"G{i}", "estado": "nao-cumprido",
                   "evidencia_sha256": None,
                   "faltam": ["evidencia-real-registrada",
                              "revisao-humana-fora-da-lane"]}
                  for i in range(6)],
        "exemplos_sinteticos": exemplos,
        "notas": "desenho fTPM via TEE; PCR null, enroll proibido",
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
        "fail-pcr-valor-alegado": mut(
            lambda m: m["pcrs"][7].update(valor=DIGEST_SINT)),
        "fail-pcr-medido-alegado": mut(
            lambda m: m["pcrs"][0].update(medido=True)),
        "fail-banco-valor-alegado": mut(
            lambda m: m["bancos_pcr"][1].update(valor_pcr=DIGEST_SINT)),
        "fail-sha1-aceito": mut(
            lambda m: m["bancos_pcr"][0].update(aceito_desenho=True)),
        "fail-digest-bytes-errado": mut(
            lambda m: m["bancos_pcr"][1].update(digest_bytes=20)),
        "fail-enroll-autorizado": mut(
            lambda m: m["desenho"]["enroll"].update(autorizado=True)),
        "fail-enroll-sem-ok": mut(
            lambda m: m["desenho"]["enroll"].update(
                requer_ok_explicito=False)),
        "fail-enroll-na-maquina": mut(
            lambda m: m["desenho"]["enroll"].update(
                estado_na_maquina=True)),
        "fail-ftpm-ta-alegado": mut(
            lambda m: m["desenho"].update(ftpm_ta_presente=True)),
        "fail-tee-tipo-alegado": mut(
            lambda m: m["desenho"].update(tee_tipo="optee")),
        "fail-tpm-discreto-alegado": mut(
            lambda m: m["desenho"].update(tpm_discreto=False)),
        "fail-op-enroll-autorizada": mut(
            lambda m: next(x for x in m["operacoes"]
                           if x["nome"] == "enroll").update(
                               autorizado=True)),
        "fail-op-classe-trocada": mut(
            lambda m: next(x for x in m["operacoes"]
                           if x["nome"] == "quote").update(
                               classe="leitura-desenho")),
        "fail-exemplo-enroll-aceito": mut(
            lambda m: m["exemplos_sinteticos"][6].update(
                esperado="aceito-desenho")),
        "fail-exemplo-sha1-aceito": mut(
            lambda m: m["exemplos_sinteticos"][3].update(
                esperado="aceito-desenho")),
        "fail-exemplo-pcr-bool": mut(
            lambda m: m["exemplos_sinteticos"][1].update(pcr=True)),
        "fail-gate-promovido": mut(
            lambda m: m["gates"][0].update(estado="cumprido")),
        "fail-contrabando-acentuado": mut(
            lambda m: m.update(notas="tpm-átivo no aparelho")),
        "fail-campo-extra": mut(lambda m: m.update(extra="x")),
        "fail-lane-errada": mut(lambda m: m.update(lane="w9-73-outra")),
    }


def main():
    base = matriz()
    (AQUI / "matriz.json").write_text(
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
