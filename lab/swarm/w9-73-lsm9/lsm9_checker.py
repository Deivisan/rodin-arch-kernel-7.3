#!/usr/bin/env python3
"""Checker fail-closed da lane w9-73-lsm9 (LSM Arch ARM, kernel 7.3).

Exit 0 = matriz honesta no teto bloqueado. Qualquer desvio (vazio,
"false", bool-como-int, negativo, sha256 malformado, rc!=0, politica
alegada sem prova, major duplo, gate promovido) = exit 1.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lsm9_policy import (CONHECIDOS, CONTRABANDO, GATE_ENFORCING, LANE,
                         KERNEL, DEVICE, MAJOR, ORDEM_PROPOSTA, PLACAR,
                         PROIBIDOS, VEREDITO_TETO, avaliar_stacking)

SHA = re.compile(r"[0-9a-f]{64}\Z")
TOP = {"lane", "kernel", "device", "flashable", "authorizes", "executar",
       "hw", "veredito", "acoes_agora", "gates_cumpridos", "placar",
       "proibidos", "politica", "lsms", "gates", "exemplos_sinteticos",
       "notas"}


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore") \
        .decode().lower()


def _strings(obj, path=""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _strings(v, f"{path}[{i}]")


def validar(m):
    e = []
    if not isinstance(m, dict) or set(m) != TOP:
        return ["topo: chaves exatas exigidas"]
    if m["lane"] != LANE or m["kernel"] != KERNEL or m["device"] != DEVICE:
        e.append("identidade lane/kernel/device")
    for k in ("flashable", "authorizes", "executar"):
        if m[k] is not False:  # rejeita "false", 0, None, True
            e.append(f"{k} deve ser false booleano")
    if type(m["hw"]) is not int or m["hw"] != 0:  # bool != int
        e.append("hw deve ser int 0")
    if m["veredito"] != VEREDITO_TETO:
        e.append("veredito acima do teto bloqueado")
    if m["acoes_agora"] != [] or m["gates_cumpridos"] != []:
        e.append("acoes_agora/gates_cumpridos devem ser []")
    p = m["placar"]
    if (not isinstance(p, dict) or set(p) != {"cumpridos", "total"}
            or any(type(p[k]) is not int or p[k] < 0 for k in p)
            or p != PLACAR):
        e.append("placar deve ser 54/190 (ints, sem bool/negativo)")
    if m["proibidos"] != PROIBIDOS:
        e.append("proibidos divergente/incompleto")
    for path, s in _strings(m):
        if path.startswith(".proibidos"):
            continue
        if not s.strip():
            e.append(f"string vazia em {path}")
        n = _norm(s)
        if any(c in n for c in CONTRABANDO):
            e.append(f"contrabando em {path}: {s!r}")

    pol = m["politica"]
    if not isinstance(pol, dict) or set(pol) != {
            "ordem_stacking_proposta", "ordem_medida", "config_lsm_medido",
            "gate_enforcing", "aplicado", "medido"}:
        e.append("politica: chaves exatas exigidas")
    else:
        if pol["ordem_stacking_proposta"] != ORDEM_PROPOSTA:
            e.append("ordem de stacking proposta divergente")
        # Null honesto: nada foi medido, logo nada pode ser alegado.
        if pol["ordem_medida"] is not None or pol["config_lsm_medido"] is not None:
            e.append("ordem/config medidos devem ser null (sem prova)")
        if pol["aplicado"] is not False or pol["medido"] is not False:
            e.append("politica aplicado/medido devem ser false")
        if pol["gate_enforcing"] != GATE_ENFORCING:
            e.append("gate permissive->enforcing divergente/autorizado")
        g = pol["gate_enforcing"]
        if isinstance(g, dict):
            d = g.get("dias_permissive_min")
            if type(d) is not int or d < 0:
                e.append("dias_permissive_min int >= 0")

    lsms = m["lsms"]
    if not isinstance(lsms, list) or [x.get("nome") for x in lsms
                                      if isinstance(x, dict)] != \
            sorted(CONHECIDOS, key=lambda n: (n not in MAJOR, n)):
        e.append("lsms: conjunto/ordem divergente")
    else:
        for x in lsms:
            if set(x) != {"nome", "classe", "compilado", "ativo", "modo",
                          "politica_carregada", "politica_sha256",
                          "carga_rc", "prova", "lacuna"}:
                e.append(f"lsm {x.get('nome')}: chaves exatas")
                continue
            if x["classe"] != ("major" if x["nome"] in MAJOR else "minor"):
                e.append(f"lsm {x['nome']}: classe errada")
            # Politica nunca alegada carregada sem prova: tudo null.
            for k in ("compilado", "ativo", "modo", "politica_carregada",
                      "politica_sha256", "carga_rc", "prova"):
                if x[k] is not None:
                    e.append(f"lsm {x['nome']}: {k} deve ser null honesto")
            if not isinstance(x["lacuna"], str) or not x["lacuna"].strip():
                e.append(f"lsm {x['nome']}: lacuna vazia")

    gates = m["gates"]
    if not isinstance(gates, list) or len(gates) != 6:
        e.append("gates: G0-G5 exigidos")
    else:
        for i, g in enumerate(gates):
            if (not isinstance(g, dict) or g.get("gate") != f"G{i}"
                    or g.get("estado") != "nao-cumprido"
                    or g.get("evidencia_sha256") is not None
                    or not g.get("faltam")):
                e.append(f"gate G{i} promovido/sem lacuna")

    ex = m["exemplos_sinteticos"]
    if not isinstance(ex, list) or len(ex) < 4:
        e.append("exemplos_sinteticos: >=4 rotulados")
    else:
        for x in ex:
            if not isinstance(x, dict) or set(x) != {
                    "rotulo", "ordem", "modo", "politica_sha256",
                    "carga_rc", "esperado"} or x.get("rotulo") != "sintetico":
                e.append("exemplo: forma/rotulo sintetico")
                continue
            sha, rc = x["politica_sha256"], x["carga_rc"]
            if sha is not None and not (isinstance(sha, str) and SHA.match(sha)):
                e.append("exemplo: sha256 malformado")
            if rc is not None and (type(rc) is not int or rc < 0):
                e.append("exemplo: carga_rc bool/negativo")
            if x["esperado"] != avaliar_stacking(x["ordem"], x["modo"], sha, rc):
                e.append(f"exemplo {x['ordem']}/{x['modo']}: esperado diverge")
    if not isinstance(m["notas"], str) or not m["notas"].strip():
        e.append("notas vazias")
    return e


def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent / "matriz.json"
    try:
        m = json.loads(alvo.read_text(encoding="utf-8"))
    except Exception as exc:  # vazio/ilegivel = fail-closed
        print(f"BLOQUEADO: leitura {exc}")
        return 1
    erros = validar(m)
    if erros:
        for x in erros:
            print(f"BLOQUEADO: {x}")
        return 1
    print(f"OK teto: {VEREDITO_TETO} (NAO-FLASHABLE HW=0 authorizes=false)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
