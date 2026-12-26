"""Checker fail-closed da lane w17-73-writeback17 (stdlib, offline).

Reprova qualquer presenca nao-null, flush alegado, status fora do
vocabulario/padrao, celula ausente/duplicada/orfa, campo extra,
contrabando textual e alegacao numerica de limite dirty/contador/
thread na evidencia.
"""
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import writeback17_policy as P  # noqa: E402


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s))
                   if not unicodedata.combining(c)).lower()


def _scan_texto(rotulo, valor, erros):
    t = _norm(valor)
    for termo in P.CONTRABANDO:
        if termo in t:
            erros.append(f"contrabando em {rotulo}: {termo}")
    for nome in ("dirty_ratio", "dirty_background_ratio",
                 "dirty_expire_centisecs", "dirty_writeback_centisecs",
                 "dirty_bytes", "dirty_background_bytes",
                 "dirtytime_expire_seconds", "laptop_mode"):
        if re.search(rf"{nome}\s*[:=]\s*\d", t):
            erros.append(f"valor de {nome} alegado em {rotulo}")
    if re.search(r"(nr_dirty|nr_writeback|nr_dirtied|nr_written|"
                 r"nr_dirty_threshold|nr_dirty_background_threshold)"
                 r"\s*[:=]\s*\d", t):
        erros.append(f"contador writeback alegado em {rotulo}")
    if re.search(r"\b(dirty|writeback|writebacktmp)\s*:\s*\d+\s*kb", t):
        erros.append(f"meminfo writeback alegado em {rotulo}")
    if re.search(r"(flusher|wb|writeback)[-_ ]?threads?\s*[:=]\s*\d", t):
        erros.append(f"threads flusher alegadas em {rotulo}")
    if re.search(r"config_[a-z0-9_]+\s*=\s*[ym]\b", t):
        erros.append(f"config alegada em {rotulo}")
    if re.search(r"/proc/sys/vm/[a-z_]*dirty[a-z_]*\s*[:=]\s*\d", t):
        erros.append(f"sysctl dirty alegado em {rotulo}")


def validar(d):
    e = []
    if not isinstance(d, dict):
        return ["raiz nao e objeto"]
    if set(d) != P.TOP_KEYS:
        e.append(f"chaves topo divergem: {sorted(set(d) ^ P.TOP_KEYS)}")
        return e
    if d["lane"] != P.LANE:
        e.append("lane errada")
    if d["kernel"] != P.KERNEL or d["base"] != P.BASE:
        e.append("kernel/base divergem")
    if d["placar"] != P.PLACAR or any(isinstance(x, bool) for x in
                                       d["placar"] if isinstance(d["placar"], list)):
        e.append("placar divergente")
    if d["hw"] != 0 or isinstance(d["hw"], bool):
        e.append("hw deve ser 0")
    for k in ("flashable", "authorizes", "executar", "flush_alegado"):
        if d[k] is not False:
            e.append(f"{k} deve ser false")
    if d["acoes_agora"] != []:
        e.append("acoes_agora deve ser vazia")
    gates = d["gates"]
    if not isinstance(gates, list) or [g.get("id") for g in gates
                                       if isinstance(g, dict)] != P.GATES \
            or len(gates) != len(P.GATES):
        e.append("gates devem ser G0..G4 em ordem")
        gates = [g for g in gates if isinstance(g, dict)] if isinstance(gates, list) else []
    for g in gates:
        if set(g) != P.GATE_KEYS:
            e.append(f"chaves gate {g.get('id')} divergem")
        if g.get("flip") is not False or g.get("flush_real") is not False:
            e.append(f"gate {g.get('id')} com flip/flush_real")
        _scan_texto(f"gate {g.get('id')}", g.get("descricao", ""), e)
    nos = d["nos"]
    esperado = {n[0]: n for n in P.NOS}
    if not isinstance(nos, list) or len(nos) != len(P.NOS):
        e.append("quantidade de nos diverge")
        nos = nos if isinstance(nos, list) else []
    vistos = set()
    for n in nos:
        if not isinstance(n, dict) or set(n) != P.NO_KEYS:
            e.append(f"chaves no {n.get('id') if isinstance(n, dict) else n} divergem")
            continue
        nid = n["id"]
        if nid in vistos:
            e.append(f"no duplicado {nid}")
        vistos.add(nid)
        esp = esperado.get(nid)
        if esp is None:
            e.append(f"no orfao {nid}")
            continue
        if (n["tipo"], n["teto"], n["depende_de"]) != (esp[1], esp[2], esp[3]):
            e.append(f"no {nid} tipo/teto/depende_de diverge")
        for k in ("presenca", "config_presenca", "valor_atual"):
            if n[k] is not None:
                e.append(f"presenca nao-null em {nid}.{k}: deve ser null")
    if vistos != set(esperado):
        e.append("conjunto de nos diverge")
    matriz = d["matriz"]
    if not isinstance(matriz, list):
        return e + ["matriz nao e lista"]
    pares = []
    for c in matriz:
        if not isinstance(c, dict) or set(c) != P.CEL_KEYS:
            e.append("chaves celula divergem")
            continue
        pares.append((c["no"], c["gate"]))
        if c["no"] not in esperado or c["gate"] not in P.GATES:
            e.append(f"celula orfa {c['no']}/{c['gate']}")
            continue
        if c["status"] not in P.STATUS:
            e.append(f"status fora do vocabulario {c['no']}/{c['gate']}: {c['status']}")
            continue
        teto = esperado[c["no"]][2]
        if P.ORDEM[c["status"]] > P.ORDEM[teto]:
            e.append(f"status acima do teto {c['no']}/{c['gate']}")
        if teto == "proibido" and c["status"] != "proibido":
            e.append(f"{c['no']} deve ser proibido em todos os gates")
        padrao = P.PADRAO[teto][P.GATES.index(c["gate"])]
        if c["status"] != padrao:
            e.append(f"padrao violado {c['no']}/{c['gate']}: {c['status']} != {padrao}")
        for k in ("evidencia", "criterio_saida"):
            if not isinstance(c[k], str) or len(c[k].strip()) < 12:
                e.append(f"celula sem {k} {c['no']}/{c['gate']}")
            else:
                _scan_texto(f"{c['no']}/{c['gate']}.{k}", c[k], e)
    todos = {(n[0], g) for n in P.NOS for g in P.GATES}
    if len(pares) != len(set(pares)):
        e.append("celula duplicada")
    if set(pares) != todos:
        faltam = sorted(todos - set(pares))
        e.append(f"celula ausente: {faltam[:3]}" if faltam else "celula extra/orfa")
    return e


def validar_fixture(fx):
    if not isinstance(fx, dict) or set(fx) != {"nome", "esperado", "matriz"}:
        return ["fixture com chaves divergentes"]
    erros = validar(fx["matriz"])
    if fx["esperado"] == "pass" and erros:
        return erros
    if fx["esperado"] == "fail" and not erros:
        return ["fixture fail passou no checker"]
    if fx["esperado"] not in ("pass", "fail"):
        return ["esperado invalido"]
    return erros if fx["esperado"] == "fail" else []


if __name__ == "__main__":
    import json
    alvo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("matriz.json")
    erros = validar(json.loads(alvo.read_text()))
    print("\n".join(erros) if erros else "OK w17-73-writeback17")
    raise SystemExit(1 if erros else 0)
