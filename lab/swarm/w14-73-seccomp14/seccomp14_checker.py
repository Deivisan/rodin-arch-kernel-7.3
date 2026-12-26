#!/usr/bin/env python3
"""Checker fail-closed da lane w14-73-seccomp14 (seccomp, kernel 7.3).

Exit 0 = matriz honesta no teto bloqueado. Qualquer desvio (vazio,
"false", bool-como-int, negativo, sha256 malformado, rc!=0, presenca/
modo/filtro alegados, default allow, syscall perigosa, gate
promovido) = exit 1.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seccomp14_policy import (ACAO_PADRAO_PROPOSTA, ALLOWLIST_PROPOSTA,
                              ARCH_ALVO, CONTRABANDO, GATE_ENFORCING, ITENS,
                              LANE, KERNEL, DEVICE, PLACAR, PROIBIDOS,
                              VEREDITO_TETO, avaliar_filtro)

SHA = re.compile(r"[0-9a-f]{64}\Z")
TOP = {"lane", "kernel", "device", "flashable", "authorizes", "executar",
       "hw", "veredito", "acoes_agora", "gates_cumpridos", "placar",
       "proibidos", "politica", "itens", "gates", "exemplos_sinteticos",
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
            "arch_alvo", "allowlist_proposta", "acao_padrao_proposta",
            "arch_check_obrigatorio", "no_new_privs_obrigatorio",
            "modo_medido", "config_medido", "gate_enforcing",
            "aplicado", "medido"}:
        e.append("politica: chaves exatas exigidas")
    else:
        if pol["arch_alvo"] != ARCH_ALVO:
            e.append("arch_alvo divergente")
        if pol["allowlist_proposta"] != ALLOWLIST_PROPOSTA:
            e.append("allowlist proposta divergente")
        if pol["acao_padrao_proposta"] != ACAO_PADRAO_PROPOSTA:
            e.append("acao padrao proposta divergente (default allow nao)")
        if pol["arch_check_obrigatorio"] is not True \
                or pol["no_new_privs_obrigatorio"] is not True:
            e.append("arch_check/no_new_privs obrigatorios no desenho")
        # Null honesto: nada foi medido, logo nada pode ser alegado.
        if pol["modo_medido"] is not None or pol["config_medido"] is not None:
            e.append("modo/config medidos devem ser null (sem prova)")
        if pol["aplicado"] is not False or pol["medido"] is not False:
            e.append("politica aplicado/medido devem ser false")
        if pol["gate_enforcing"] != GATE_ENFORCING:
            e.append("gate log->enforcing divergente/autorizado")
        g = pol["gate_enforcing"]
        if isinstance(g, dict):
            d = g.get("dias_log_min")
            if type(d) is not int or d < 0:
                e.append("dias_log_min int >= 0")

    itens = m["itens"]
    if not isinstance(itens, list) or [
            (x.get("nome"), x.get("classe")) for x in itens
            if isinstance(x, dict)] != list(ITENS):
        e.append("itens: conjunto/ordem divergente")
    else:
        for x in itens:
            if set(x) != {"nome", "classe", "compilado", "presente",
                          "aplicado", "modo", "filtro_sha256",
                          "carga_rc", "prova", "lacuna"}:
                e.append(f"item {x.get('nome')}: chaves exatas")
                continue
            # Presenca/filtro nunca alegados sem prova: tudo null.
            for k in ("compilado", "presente", "aplicado", "modo",
                      "filtro_sha256", "carga_rc", "prova"):
                if x[k] is not None:
                    e.append(f"item {x['nome']}: {k} deve ser null honesto")
            if not isinstance(x["lacuna"], str) or not x["lacuna"].strip():
                e.append(f"item {x['nome']}: lacuna vazia")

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
                    "rotulo", "allowlist", "acao_padrao", "arch_check",
                    "no_new_privs", "programa_sha256", "carga_rc",
                    "esperado"} or x.get("rotulo") != "sintetico":
                e.append("exemplo: forma/rotulo sintetico")
                continue
            if type(x["arch_check"]) is not bool \
                    or type(x["no_new_privs"]) is not bool:
                e.append("exemplo: arch_check/no_new_privs bool exato")
            sha, rc = x["programa_sha256"], x["carga_rc"]
            if sha is not None and not (isinstance(sha, str) and SHA.match(sha)):
                e.append("exemplo: sha256 malformado")
            if rc is not None and (type(rc) is not int or rc < 0):
                e.append("exemplo: carga_rc bool/negativo")
            if x["esperado"] != avaliar_filtro(
                    x["allowlist"], x["acao_padrao"], x["arch_check"],
                    x["no_new_privs"], sha, rc):
                e.append(f"exemplo {x['acao_padrao']}: esperado diverge")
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
