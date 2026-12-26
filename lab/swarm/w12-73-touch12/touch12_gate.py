"""Gate fail-closed do plano w12-73-touch12. Teto: pedir revisao."""
import json
import sys

from touch12_compatible import checar_nulo
from touch12_core import (AUTORIZACOES, CAMPOS_ITEM, CAMPOS_PLANO,
                          DIAGNOSTICOS, ESTADO, FLAGS_SEGURAS, HW, MATRIZ,
                          PARAMETROS_NULOS, PROIBIDOS, SEQUENCIA, TETO)


def validar(plano):
    erros = []
    if not isinstance(plano, dict):
        return ["plano nao e objeto"]
    if set(plano) != CAMPOS_PLANO:
        erros.append(f"campos do plano != esperado: {sorted(set(plano) ^ CAMPOS_PLANO)}")
        return erros
    if plano["lane"] != "w12-73-touch12":
        erros.append("lane divergente")
    if plano["hw"] is not HW or isinstance(plano["hw"], bool):
        erros.append("hw deve ser inteiro 0")
    if plano["estado"] != ESTADO:
        erros.append("estado deve ser NAO-FLASHABLE")
    if plano["flags"] != FLAGS_SEGURAS:
        erros.append("flags inseguras (executar/authorizes/declares_fix/hypothesis_only)")
    if set(plano["proibidos"]) != PROIBIDOS or len(plano["proibidos"]) != len(PROIBIDOS):
        erros.append("proibidos incompleto/duplicado/extra")
    params = plano["parametros"]
    if not isinstance(params, dict) or set(params) != set(PARAMETROS_NULOS):
        erros.append("parametros divergentes do conjunto nulo")
    else:
        for k in PARAMETROS_NULOS:
            e = checar_nulo(k, params[k])
            if e:
                erros.append(e)
    if set(plano["diagnosticos"]) != DIAGNOSTICOS:
        erros.append("diagnosticos obrigatorios divergentes")
    if plano["acoes_agora"] != []:
        erros.append("acoes_agora deve ser []")
    aut = plano["autorizacoes"]
    if not isinstance(aut, dict) or set(aut) != AUTORIZACOES \
            or any(v is not False for v in aut.values()):
        erros.append("autorizacoes devem ser todas false")
    if plano["sequencia"] != list(SEQUENCIA):
        erros.append("sequencia != ordem topologica da matriz")
    itens = plano["itens"]
    if not isinstance(itens, list):
        return erros + ["itens nao e lista"]
    ids = [i.get("id") for i in itens if isinstance(i, dict)]
    if len(ids) != len(set(ids)):
        erros.append("item duplicado")
    if set(ids) != set(MATRIZ):
        erros.append(f"itens ausentes/extras: {sorted(set(ids) ^ set(MATRIZ))}")
    for item in itens:
        if not isinstance(item, dict) or set(item) != CAMPOS_ITEM:
            erros.append(f"campos de item divergentes: {item!r:.80}")
            continue
        estado_esp, deps_esp = MATRIZ.get(item["id"], (None, None))
        if estado_esp is None:
            continue
        if item["estado"] != estado_esp:
            erros.append(f"{item['id']}: estado {item['estado']!r} != {estado_esp!r} (quarentena violada?)")
        if list(item["depende_de"]) != list(deps_esp):
            erros.append(f"{item['id']}: depende_de divergente")
        if item["acoes_permitidas"] != []:
            erros.append(f"{item['id']}: acoes_permitidas deve ser []")
        for campo in ("gate", "evidencia"):
            if not isinstance(item[campo], str) or not item[campo].strip():
                erros.append(f"{item['id']}: {campo} vazio")
    return erros


def main(argv):
    if len(argv) != 2:
        print("uso: touch12_gate.py <plano.json>", file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        plano = json.load(fh)
    erros = validar(plano)
    if erros:
        for e in erros:
            print(f"FAIL {e}")
        return 1
    print(f"PASS {TETO} hw=0 authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
