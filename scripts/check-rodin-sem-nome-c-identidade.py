#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate de identidade do 3o SEM-NOME (parcial C) do teto rotulado
162->169 (169 nao ratificado; teto defensavel 166, regra 2).

Invariante: a celula #7 do teto, "SEM-NOME parcial C" (3a das 3 parciais
sem nome da reauditoria vigia-0327/lane3), nao tem cell_id: e 1 das 24
parciais agregadas de 162 provada / 24 parcial / 4 nao = 190. Sem a
decomposicao nominal das 190 (roadmap item 11) ela nao pode creditar.
Renomear o slot com nome inventado + SHA qualquer + auto-auditoria +
veredito ambiguo ("nao promover" contem "promov") NAO basta: credito=1
exige cell_id real presente numa lista nominal de exatamente 24
parciais unicas, distinto dos ids dos SEM-NOME A e B e das 4 nomeadas
(suspend/iommu-smi/gpu/ufs), SHA completo 40 hex, reauditoria com
auditor != autor no mesmo SHA e veredito exatamente "promover", e
prova executada. Fail-closed: ledger malformado = rc=1. HW segue 0;
credito offline nunca vira credito de hardware.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SHA40 = re.compile(r"^[0-9a-f]{40}$")
NOMEADAS_NAO = {"suspend", "iommu-smi", "gpu", "ufs"}
SLOT = "SEM-NOME parcial C"


def fail(msg):
    print(f"FAIL sem-nome-c: {msg}")
    return 1


def check(ledger_path, readme_path=None):
    try:
        data = json.loads(Path(ledger_path).read_text(encoding="utf-8"))
        readme = Path(readme_path).read_text(encoding="utf-8") if readme_path else None
    except Exception as exc:
        return fail(f"ledger/readme ilegivel: {exc}")
    return check_data(data, readme)


def check_data(data, readme=None):
    if not isinstance(data, dict):
        return fail("ledger nao e objeto")
    for k, v in (("total", 190), ("provado_auditado", 162), ("parcial", 24),
                 ("nao", 4), ("teto_rotulado", 169), ("hw", 0)):
        if data.get(k) != v:
            return fail(f"constante {k}={data.get(k)!r} != {v}")
    if 162 + 24 + 4 != 190:
        return fail("aritmetica do placar quebrada")
    cel = data.get("celula")
    if not isinstance(cel, dict) or cel.get("slot") != SLOT:
        return fail(f"slot deve ser exatamente {SLOT!r}")
    if cel.get("ordem_sem_nome") != 3 or cel.get("posicao_teto") != 7:
        return fail("slot C e o 3o SEM-NOME, posicao 7 do teto")
    credito = cel.get("credito")
    if type(credito) is not int or credito not in (0, 1):
        return fail(f"credito invalido (bool nao vale): {credito!r}")
    dec = data.get("decomposicao") or {}
    parcial_ids = dec.get("parcial_ids")
    if parcial_ids is not None:
        if (not isinstance(parcial_ids, list) or len(parcial_ids) != 24
                or len(set(parcial_ids)) != 24
                or any(not isinstance(x, str) or not x for x in parcial_ids)):
            return fail("parcial_ids deve ser lista nominal de 24 ids unicos")
    ids = {"A": dec.get("sem_nome_a_id"), "B": dec.get("sem_nome_b_id"),
           "C": cel.get("cell_id")}
    presentes = [v for v in ids.values() if v]
    if len(set(presentes)) != len(presentes):
        return fail(f"cell_id duplicado entre SEM-NOME A/B/C: {ids}")
    if credito == 1:
        cid = ids["C"]
        if not cid or not isinstance(cid, str) or cid.startswith("SEM-NOME"):
            return fail("credito sem cell_id real (identidade ausente)")
        if cid in NOMEADAS_NAO:
            return fail(f"cell_id {cid!r} e uma das 4 'nao' nomeadas, nao parcial")
        if parcial_ids is None or cid not in parcial_ids:
            return fail("cell_id fora da decomposicao nominal das 24 parciais")
        if not ids["A"] or not ids["B"] or ids["A"] not in parcial_ids \
                or ids["B"] not in parcial_ids:
            return fail("ids de A/B ausentes ou fora das 24: C pode ser A/B recontado")
        sha = cel.get("sha_ci7")
        if not isinstance(sha, str) or not SHA40.match(sha):
            return fail(f"credito sem SHA completo CI 7/7: {sha!r}")
        rea = cel.get("reauditoria") or {}
        if not rea.get("auditor") or rea["auditor"] == data.get("autor"):
            return fail("reauditoria ausente ou auto-auditoria (auditor == autor)")
        if rea.get("sha") != sha:
            return fail("reauditoria em SHA != SHA CI 7/7")
        if str(rea.get("veredito", "")).strip().lower() != "promover":
            return fail(f"veredito nao e exatamente 'promover': {rea.get('veredito')!r}")
        if not cel.get("prova"):
            return fail("credito sem prova executada registrada")
    if readme is not None:
        m = re.search(r"\((\d+) provada / (\d+) parcial / (\d+) n[aã]o\)", readme)
        if m:
            prov, parc, nao = (int(x) for x in m.groups())
            if prov > 162 + credito or parc != 24 - credito or nao != 4:
                return fail(f"README {prov}/{parc}/{nao} incompativel com "
                            f"credito_c={credito} (esperado <={162 + credito}/"
                            f"{24 - credito}/4)")
    print(f"PASS sem-nome-c: slot={SLOT!r} credito={credito} "
          f"provado=162/190 teto_defensavel=166/190 "
          f"teto_rotulado_nao_ratificado=169/190 hw=0")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", default=str(
        Path(__file__).with_name("sem_nome_c_ledger.json")))
    ap.add_argument("--readme", default=None)
    a = ap.parse_args()
    return check(a.ledger, a.readme)


if __name__ == "__main__":
    sys.exit(main())
