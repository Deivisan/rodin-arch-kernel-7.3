#!/usr/bin/env python3
"""Checker fail-closed da lane w14-73-landlock14 (Landlock, kernel 7.3).

Exit 0 = matriz honesta no teto bloqueado: presenca null, nenhuma
policy aplicada, nenhum ruleset criado. Qualquer desvio (vazio,
"false", bool-como-int, negativo, presenca/ABI alegados, policy
aplicada, exemplo sintetico divergente, gate promovido) = exit 1.
"""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from landlock14_model import (ABI_MAX_DESENHO, CONTRABANDO, DEVICE,
                              DIREITOS_FS, DIREITOS_NET, ESCOPOS, KERNEL,
                              LANE, MAX_CAMADAS, PLACAR, PROIBIDOS,
                              VEREDITO_TETO, avaliar_ruleset)

TOP = {"lane", "kernel", "device", "flashable", "authorizes", "executar",
       "hw", "veredito", "acoes_agora", "gates_cumpridos", "placar",
       "proibidos", "presenca", "desenho", "gates",
       "exemplos_sinteticos", "notas"}
PRESENCA_NULL = ("config_security_landlock", "landlock_na_lista_lsm",
                 "abi_version_medido", "syscalls_presentes", "prova")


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

    pres = m["presenca"]
    if not isinstance(pres, dict) or set(pres) != set(PRESENCA_NULL) | {"lacuna"}:
        e.append("presenca: chaves exatas exigidas")
    else:
        # Presenca null honesto: sem config/log/syscall do 7.3 nesta
        # lane, compilar/estar-na-lista/ABI/syscalls nao se alegam.
        for k in PRESENCA_NULL:
            if pres[k] is not None:
                e.append(f"presenca.{k} deve ser null honesto")
        if not isinstance(pres["lacuna"], str) or not pres["lacuna"].strip():
            e.append("presenca.lacuna vazia")

    d = m["desenho"]
    if not isinstance(d, dict) or set(d) != {
            "abi_coberta", "direitos_fs", "direitos_net", "escopos",
            "max_camadas", "exige_no_new_privs",
            "allowed_subset_de_handled", "aplicado", "medido",
            "ruleset_criado", "restrict_self_executado",
            "policy_aplicada"}:
        e.append("desenho: chaves exatas exigidas")
    else:
        if d["abi_coberta"] != list(range(1, ABI_MAX_DESENHO + 1)):
            e.append("desenho.abi_coberta divergente")
        for campo, tabela in (("direitos_fs", DIREITOS_FS),
                              ("direitos_net", DIREITOS_NET),
                              ("escopos", ESCOPOS)):
            if d[campo] != tabela:
                e.append(f"desenho.{campo} divergente da tabela ABI")
        if type(d["max_camadas"]) is not int or d["max_camadas"] != MAX_CAMADAS:
            e.append("desenho.max_camadas divergente/bool")
        if d["exige_no_new_privs"] is not True:
            e.append("desenho deve exigir no_new_privs")
        if d["allowed_subset_de_handled"] is not True:
            e.append("desenho deve exigir allowed subset de handled")
        # Sem policy aplicada: nada criado/executado/aplicado/medido.
        for k in ("aplicado", "medido", "ruleset_criado",
                  "restrict_self_executado", "policy_aplicada"):
            if d[k] is not False:
                e.append(f"desenho.{k} deve ser false booleano")

    gates = m["gates"]
    if not isinstance(gates, list) or len(gates) != 6:
        e.append("gates: G0-G5 exigidos")
    else:
        for i, g in enumerate(gates):
            if (not isinstance(g, dict)
                    or set(g) != {"gate", "estado", "evidencia_sha256",
                                  "faltam"}
                    or g.get("gate") != f"G{i}"
                    or g.get("estado") != "nao-cumprido"
                    or g.get("evidencia_sha256") is not None
                    or not g.get("faltam")):
                e.append(f"gate G{i} promovido/sem lacuna")

    ex = m["exemplos_sinteticos"]
    if not isinstance(ex, list) or len(ex) < 6:
        e.append("exemplos_sinteticos: >=6 rotulados")
    else:
        for x in ex:
            if not isinstance(x, dict) or set(x) != {
                    "rotulo", "abi", "handled_fs", "handled_net", "scoped",
                    "regras", "no_new_privs", "camadas", "esperado"} \
                    or x.get("rotulo") != "sintetico":
                e.append("exemplo: forma/rotulo sintetico")
                continue
            esperado = avaliar_ruleset(
                x["abi"], x["handled_fs"], x["handled_net"], x["scoped"],
                x["regras"], x["no_new_privs"], x["camadas"])
            if x["esperado"] != esperado:
                e.append(f"exemplo abi={x['abi']!r}: esperado diverge "
                         f"({x['esperado']!r} != {esperado!r})")
    if not isinstance(m["notas"], str) or not m["notas"].strip():
        e.append("notas vazias")
    return e


def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent / "landlock14_matriz.json"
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
