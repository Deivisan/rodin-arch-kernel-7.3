#!/usr/bin/env python3
"""Checker fail-closed da lane w9-73-tpm9 (TPM/fTPM via TEE, 7.3).

Exit 0 = matriz honesta no teto bloqueado. PCR com valor, enroll
autorizado, TA/TEE alegado, "false", bool-como-int, negativo, digest
alegado ou gate promovido = exit 1.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tpm9_policy import (BANCOS, BANCOS_ACEITOS, CONTRABANDO, ENROLL,
                         LANE, KERNEL, DEVICE, OPS, OPS_LEITURA,
                         OPS_PROIBIDAS, PLACAR, PROIBIDOS, USO_PCR,
                         VEREDITO_TETO, avaliar_pedido)

TOP = {"lane", "kernel", "device", "flashable", "authorizes", "executar",
       "hw", "veredito", "acoes_agora", "gates_cumpridos", "placar",
       "proibidos", "desenho", "bancos_pcr", "pcrs", "operacoes",
       "gates", "exemplos_sinteticos", "notas"}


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
    if type(m["hw"]) is not int or m["hw"] != 0:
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
        if any(c in _norm(s) for c in CONTRABANDO):
            e.append(f"contrabando em {path}: {s!r}")

    d = m["desenho"]
    if not isinstance(d, dict) or set(d) != {
            "transporte_proposto", "tpm_discreto", "ftpm_ta_presente",
            "tee_tipo", "interface_medida", "enroll", "aplicado",
            "medido"}:
        e.append("desenho: chaves exatas exigidas")
    else:
        if d["transporte_proposto"] != "tee-ta":
            e.append("transporte proposto deve ser tee-ta (desenho)")
        # Null honesto: presenca/tipo/interface nunca alegados sem prova.
        for k in ("tpm_discreto", "ftpm_ta_presente", "tee_tipo",
                  "interface_medida"):
            if d[k] is not None:
                e.append(f"desenho.{k} deve ser null honesto")
        if d["aplicado"] is not False or d["medido"] is not False:
            e.append("desenho aplicado/medido devem ser false")
        if d["enroll"] != ENROLL:  # enroll proibido: 3 travas exatas
            e.append("enroll deve ser proibido (3 travas)")

    bancos = m["bancos_pcr"]
    if (not isinstance(bancos, list)
            or [x.get("banco") for x in bancos if isinstance(x, dict)]
            != sorted(BANCOS)):
        e.append("bancos_pcr: conjunto/ordem divergente")
    else:
        for x in bancos:
            if set(x) != {"banco", "digest_bytes", "aceito_desenho",
                          "valor_pcr", "prova", "lacuna"}:
                e.append(f"banco {x.get('banco')}: chaves exatas")
                continue
            if x["digest_bytes"] != BANCOS[x["banco"]] or \
                    type(x["digest_bytes"]) is not int:
                e.append(f"banco {x['banco']}: digest_bytes divergente")
            if x["aceito_desenho"] is not (x["banco"] in BANCOS_ACEITOS):
                e.append(f"banco {x['banco']}: aceito_desenho divergente")
            if x["valor_pcr"] is not None or x["prova"] is not None:
                e.append(f"banco {x['banco']}: PCR/prova devem ser null")
            if not isinstance(x["lacuna"], str) or not x["lacuna"].strip():
                e.append(f"banco {x['banco']}: lacuna vazia")

    pcrs = m["pcrs"]
    if (not isinstance(pcrs, list) or len(pcrs) != 24
            or [x.get("indice") for x in pcrs if isinstance(x, dict)]
            != list(range(24))):
        e.append("pcrs: indices 0..23 exigidos")
    else:
        for x in pcrs:
            if set(x) != {"indice", "uso_proposto", "valor", "medido"}:
                e.append(f"pcr {x.get('indice')}: chaves exatas")
                continue
            if x["uso_proposto"] != USO_PCR[x["indice"]]:
                e.append(f"pcr {x['indice']}: uso proposto divergente")
            if x["valor"] is not None:  # PCR null, sem excecao
                e.append(f"pcr {x['indice']}: valor deve ser null")
            if x["medido"] is not None:
                e.append(f"pcr {x['indice']}: medido deve ser null")

    ops = m["operacoes"]
    if (not isinstance(ops, list)
            or [x.get("nome") for x in ops if isinstance(x, dict)]
            != list(OPS)):
        e.append("operacoes: conjunto/ordem divergente")
    else:
        for x in ops:
            if set(x) != {"nome", "classe", "autorizado", "executado"}:
                e.append(f"op {x.get('nome')}: chaves exatas")
                continue
            classe = "leitura-desenho" if x["nome"] in OPS_LEITURA \
                else "proibida"
            if x["classe"] != classe:
                e.append(f"op {x['nome']}: classe divergente")
            if x["autorizado"] is not False or x["executado"] is not False:
                e.append(f"op {x['nome']}: autorizado/executado false")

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
    if not isinstance(ex, list) or len(ex) < 6:
        e.append("exemplos_sinteticos: >=6 rotulados")
    else:
        for x in ex:
            if not isinstance(x, dict) or set(x) != {
                    "rotulo", "operacao", "pcr", "banco", "digest_hex",
                    "esperado"} or x.get("rotulo") != "sintetico":
                e.append("exemplo: forma/rotulo sintetico")
                continue
            if x["pcr"] is not None and type(x["pcr"]) is not int:
                e.append("exemplo: pcr bool/nao-int")
            dg = x["digest_hex"]
            if dg is not None and not (isinstance(dg, str)
                                       and re.fullmatch(r"[0-9a-f]+", dg)):
                e.append("exemplo: digest malformado no rotulo")
            if x["esperado"] != avaliar_pedido(
                    x["operacao"], x["pcr"], x["banco"], dg):
                e.append(f"exemplo {x['operacao']}: esperado diverge")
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
