"""Checker fail-closed timer16. PASS = matriz coerente e ainda NO_GO."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timer16_model as m  # noqa: E402

TOP = {"schema", "lane", "verdict", "nao_flashable", "authorizes",
       "authorizes_flash", "authorizes_hw_write", "prova_hw", "hw",
       "latencia", "matriz", "cobertura_categorias", "cobertura_fontes",
       "ordem_topologica", "prontidao", "fora_de_escopo", "gates",
       "proibido"}
LINHA_KEYS = {"id", "categoria", "presenca", "provado", "fonte_esperada",
              "gate", "consequencia_ausencia", "depende_de"}


def _keys(obj, esperado, onde, erros):
    if type(obj) is not dict:
        erros.append(f"{onde}: nao e dict")
        return False
    if set(obj) != esperado:
        erros.append(f"{onde}: chaves {sorted(set(obj) ^ esperado)}")
        return False
    return True


def _false(obj, campo, onde, erros):
    if obj.get(campo) is not False:
        erros.append(f"{onde}.{campo}: deve ser false booleano")


def validar(spec):
    erros = []
    if not _keys(spec, TOP, "spec", erros):
        return erros
    if spec["schema"] != "w16-73-timer16/v1":
        erros.append("schema divergente")
    if spec["lane"] != "w16-73-timer16":
        erros.append("lane divergente")
    if spec["verdict"] != "NO_GO_PRESENCA_TIMER_HRTIMER":
        erros.append("verdict nao e NO_GO")
    if spec["nao_flashable"] is not True:
        erros.append("nao_flashable deve ser true booleano")
    for campo in ("authorizes", "authorizes_flash", "authorizes_hw_write"):
        _false(spec, campo, "spec", erros)
    for campo in ("prova_hw", "hw"):
        v = spec[campo]
        if not m.eh_int(v) or v != 0:
            erros.append(f"spec.{campo}: deve ser int 0 (HW=0)")

    # Latencia: nada alegado. Qualquer numero/string aqui reprova.
    lat = spec["latencia"]
    if _keys(lat, {"alegada", "valor", "fonte"}, "latencia", erros):
        _false(lat, "alegada", "latencia", erros)
        if lat["valor"] is not None:
            erros.append("latencia.valor deve ser null (sem alegacao)")
        if lat["fonte"] is not None:
            erros.append("latencia.fonte deve ser null (sem medicao)")

    esperado = m.montar_spec()
    matriz = spec["matriz"]
    if type(matriz) is not list or len(matriz) != len(m.LINHAS):
        erros.append("matriz: tamanho divergente")
        matriz = matriz if type(matriz) is list else []
    ids_vistos = []
    for linha, esp in zip(matriz, esperado["matriz"]):
        if not _keys(linha, LINHA_KEYS, "matriz[]", erros):
            continue
        # Presenca null e o coracao da lane: true/false/0/"presente"
        # sao todos afirmacao sem fonte e reprovam.
        if linha["presenca"] is not None:
            erros.append(f"{linha.get('id')}: presenca deve ser null")
        _false(linha, "provado", str(linha.get("id")), erros)
        if linha["categoria"] not in m.CATEGORIAS:
            erros.append(f"{linha.get('id')}: categoria desconhecida")
        if linha["fonte_esperada"] not in m.FONTES:
            erros.append(f"{linha.get('id')}: fonte_esperada desconhecida")
        if linha["gate"] not in m.GATES:
            erros.append(f"{linha.get('id')}: gate fora da lista")
        if type(linha["depende_de"]) is not list or not all(
                type(d) is str for d in linha["depende_de"]):
            erros.append(f"{linha.get('id')}: depende_de deve ser lista str")
        # Nao duplicar timer12: token dela em id de linha reprova.
        if type(linha["id"]) is str:
            ids_vistos.append(linha["id"])
            for tok in m.TOKENS_TIMER12:
                if tok in linha["id"]:
                    erros.append(
                        f"{linha['id']}: token timer12 '{tok}' (duplicacao)")
        if linha != esp:
            erros.append(f"linha divergente do desenho: {linha.get('id')}")
    if len(set(ids_vistos)) != len(ids_vistos):
        erros.append("matriz: ids duplicados")

    # Coberturas / ordem / prontidao recomputam do modelo, nao da spec.
    if spec["cobertura_categorias"] != m.cobertura_categorias():
        erros.append("cobertura_categorias nao recomputa")
    if spec["cobertura_fontes"] != m.cobertura_fontes():
        erros.append("cobertura_fontes nao recomputa")
    try:
        if spec["ordem_topologica"] != m.ordem_topologica():
            erros.append("ordem_topologica nao recomputa")
    except ValueError as exc:
        erros.append(f"ordem_topologica: {exc}")
    if spec["prontidao"] != m.prontidao():
        erros.append("prontidao nao recomputa (null != pronto)")
    else:
        p = spec["prontidao"]
        if any(not m.eh_int(p[k]) for k in p):
            erros.append("prontidao: valores devem ser int estrito")

    if spec["fora_de_escopo"] != list(m.FORA_DE_ESCOPO):
        erros.append("fora_de_escopo divergente (timer12 nao duplicar)")

    gates = spec["gates"]
    if type(gates) is not list or len(gates) != len(m.GATES) or \
            [g.get("id") for g in gates if type(g) is dict] != list(m.GATES):
        erros.append("gates: conjunto/ordem divergente")
    else:
        for g in gates:
            if not _keys(g, {"id", "status", "fecha_offline"}, "gate", erros):
                continue
            if g["status"] != "pendente":
                erros.append(f"gate {g['id']}: status nao e pendente")
            _false(g, "fecha_offline", "gate", erros)
        # Todo gate de linha existe; gate orfao de desenho tambem nao.
        gates_linha = {l[3] for l in m.LINHAS}
        if not gates_linha.issubset(set(m.GATES)):
            erros.append("gate de linha fora de GATES")

    if spec["proibido"] != list(m.PROIBIDO):
        erros.append("proibido divergente")
    return erros


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", default=None)
    args = ap.parse_args(argv)
    base = Path(__file__).resolve().parent
    caminho = Path(args.fixture) if args.fixture else base / "timer16_spec.json"
    try:
        spec = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed: ilegivel reprova
        print(f"FAIL timer16: {exc}")
        return 1
    erros = validar(spec)
    if erros:
        for e in erros:
            print(f"FAIL timer16: {e}")
        return 1
    print("PASS timer16 NO_GO_PRESENCA_TIMER_HRTIMER NAO-FLASHABLE HW=0 "
          "authorizes=false presenca=null latencia=nao-alegada")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
