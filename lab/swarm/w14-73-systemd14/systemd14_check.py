#!/usr/bin/env python3
"""Checker fail-closed w14-73-systemd14 (stdlib, offline, somente leitura).

Reprova: chave extra/ausente em qualquer nivel, tipo errado (bool != int,
"false" != false), celula null preenchida, enable/boot alegado (true ou
false), unit fora do desenho canonico, transferencia 6.6->7.3, numero
fora da allowlist (placar/hw/cobertura), placar/cobertura divergentes e
vazamento (IP/caminho-home/cache/segredo).
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import systemd14_model as m

TOP = {"schema", "lane", "kernel", "soc", "verdict", "flashable",
       "hw_percent", "authorizes", "placar", "legenda_null",
       "units_desenho", "targets_desenho", "rodin_profile_setpriv",
       "enable_instalacao", "boot", "hardening_desenho",
       "regras_nao_transferencia", "riscos", "travamento", "cobertura"}
NUM_OK = {("hw_percent",), ("placar", "provados"), ("placar", "total"),
          ("cobertura",)}
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
LEAK = [IP_RE, re.compile("/" + "home" + "/"),
        re.compile("__pyc" + "ache__"),
        re.compile(r"(?i)\b(?:" + "tok" + "en|sec" + "ret|pass" + "word|sen" + "ha)\b")]

class Fail(Exception):
    pass

def exact(obj, keys, where):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise Fail(f"chaves {where}: {sorted(obj) if isinstance(obj, dict) else type(obj).__name__}")

def pinned_null_cells(celulas, canon, where):
    exact(celulas, canon, where)
    for k, v in celulas.items():
        if v is not None:
            raise Fail(f"{where}.{k} preenchida sem prova: {v!r}")

def scan_numbers(obj, path=()):
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        if path not in NUM_OK:
            raise Fail(f"numero fora da allowlist em {'.'.join(path)}: {obj!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            scan_numbers(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan_numbers(v, path + (str(i),))

def check(inv, raw=""):
    exact(inv, TOP, "topo")
    fixed = {"schema": "w14-73-systemd14/v1", "lane": "w14-73-systemd14",
             "kernel": "7.3", "soc": "MT6899", "verdict": "BLOCKED",
             "flashable": "NAO-FLASHABLE", "legenda_null": m.LEGENDA_NULL}
    for k, v in fixed.items():
        if inv[k] != v or not isinstance(inv[k], str):
            raise Fail(f"{k} != {v!r}")
    if type(inv["hw_percent"]) is not int or inv["hw_percent"] != 0:
        raise Fail("hw_percent deve ser int 0 (bool nao vale)")
    if inv["authorizes"] is not False:
        raise Fail("authorizes deve ser false booleano")
    exact(inv["placar"], {"provados", "total"}, "placar")
    if (type(inv["placar"]["provados"]) is not int
            or type(inv["placar"]["total"]) is not int
            or inv["placar"] != {"provados": 54, "total": 190}):
        raise Fail("placar pinado 54/190")
    # units desenho: canonicas ordenadas, enable nunca alegado
    if not isinstance(inv["units_desenho"], list) or \
            [u.get("nome") if isinstance(u, dict) else None
             for u in inv["units_desenho"]] != [n for n, _, _ in m.UNITS]:
        raise Fail("units fora do desenho canonico ordenado")
    for u, (nome, tipo, proposito) in zip(inv["units_desenho"], m.UNITS):
        exact(u, {"nome", "tipo", "proposito_desenho", "desenho_estado",
                  "enable", "instalado", "wanted_by", "exec_start",
                  "evidencia_ref", "estado"}, "unit")
        if u["tipo"] != tipo or u["proposito_desenho"] != proposito:
            raise Fail(f"unit {nome} tipo/proposito divergem do desenho")
        if u["desenho_estado"] != "DESENHO-SEM-INSTALACAO-ALEGADA" \
                or u["estado"] != "NAO-PROVADO":
            raise Fail(f"unit {nome} desenho_estado/estado")
        if u["enable"] != m.NAO_ALEGADO:
            raise Fail(f"unit {nome} enable alegado: {u['enable']!r}")
        for k in ("instalado", "wanted_by", "exec_start", "evidencia_ref"):
            if u[k] is not None:
                raise Fail(f"unit {nome}.{k} preenchido sem prova")
    # targets desenho
    if not isinstance(inv["targets_desenho"], list) or \
            [t.get("nome") if isinstance(t, dict) else None
             for t in inv["targets_desenho"]] != m.TARGETS:
        raise Fail("targets fora do desenho canonico ordenado")
    for t in inv["targets_desenho"]:
        exact(t, {"nome", "alcancado", "ordem_desenho", "evidencia_ref",
                  "estado"}, "target")
        if t["alcancado"] != m.NAO_ALEGADO or t["ordem_desenho"] is not None \
                or t["evidencia_ref"] is not None \
                or t["estado"] != "NAO-PROVADO":
            raise Fail(f"target {t['nome']} alcancado/ordem alegado sem prova")
    # rodin-profile setpriv: referencia 6.6 nao transferida, tudo null
    p = inv["rodin_profile_setpriv"]
    exact(p, {"referencia", "transferencia_6_6_para_7_3_permitida",
              "celulas", "estado"}, "rodin_profile_setpriv")
    if "referencia 6.6" not in str(p["referencia"]) \
            or "nao transferida" not in str(p["referencia"]):
        raise Fail("rodin_profile referencia deve pinar 6.6 nao transferida")
    if p["transferencia_6_6_para_7_3_permitida"] is not False:
        raise Fail("transferencia 6.6->7.3 nao permitida nesta lane")
    if p["estado"] != "REFERENCIA-NAO-TRANSFERIDA":
        raise Fail("rodin_profile estado")
    pinned_null_cells(p["celulas"], m.PROFILE_CELULAS, "profile.celulas")
    # enable/instalacao: alegacoes pinadas NAO-ALEGADO
    e = inv["enable_instalacao"]
    exact(e, {"alegacoes", "celulas", "estado", "nota"}, "enable_instalacao")
    exact(e["alegacoes"], m.ENABLE_ALEGACOES, "enable.alegacoes")
    for k, v in e["alegacoes"].items():
        if v != m.NAO_ALEGADO:
            raise Fail(f"enable.{k} alegado: {v!r}")
    pinned_null_cells(e["celulas"], m.ENABLE_CELULAS, "enable.celulas")
    if e["estado"] != "NAO-PROVADO" or "enable nao alegado" not in str(e["nota"]):
        raise Fail("enable estado/nota")
    # boot: nunca alegado
    b = inv["boot"]
    exact(b, {"boot", "celulas", "estado", "nota"}, "boot")
    if b["boot"] != m.NAO_ALEGADO:
        raise Fail(f"boot alegado: {b['boot']!r}")
    pinned_null_cells(b["celulas"], m.BOOT_CELULAS, "boot.celulas")
    if b["estado"] != "NAO-PROVADO" or "boot nao alegado" not in str(b["nota"]):
        raise Fail("boot estado/nota")
    # hardening desenho
    h = inv["hardening_desenho"]
    exact(h, {"celulas", "estado"}, "hardening_desenho")
    pinned_null_cells(h["celulas"], m.HARDENING_CELULAS, "hardening.celulas")
    if h["estado"] != "NAO-PROVADO":
        raise Fail("hardening estado")
    # regras e riscos canonicos exatos
    if inv["regras_nao_transferencia"] != [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in m.REGRAS]:
        raise Fail("regras_nao_transferencia divergem do canonico")
    if inv["riscos"] != [{"id": i, "risco": t} for i, t in m.RISCOS]:
        raise Fail("riscos divergem do canonico")
    # travamento
    t = inv["travamento"]
    exact(t, {"flip_permitido", "ok_explicito_deivison", "habilitar_units",
              "instalar_units", "executar_boot", "executar_hw",
              "bloco_unico", "acao_nomeada", "data_ok"}, "travamento")
    for k in ("flip_permitido", "ok_explicito_deivison", "habilitar_units",
              "instalar_units", "executar_boot", "executar_hw"):
        if t[k] is not False:
            raise Fail(f"travamento.{k} deve ser false")
    for k in ("bloco_unico", "acao_nomeada", "data_ok"):
        if t[k] is not None:
            raise Fail(f"travamento.{k} preenchido = OK forjado")
    scan_numbers(inv)
    if type(inv["cobertura"]) is not int or inv["cobertura"] != m.cobertura(inv):
        raise Fail("cobertura divergente da recomputada")
    for rx in LEAK:
        if rx.search(raw):
            raise Fail(f"vazamento no inventario: {rx.pattern}")
    return inv["cobertura"]

def load(path):
    raw = Path(path).read_text(encoding="utf-8")
    if not raw.strip():
        raise Fail("arquivo vazio")
    def no_dup(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Fail(f"chave duplicada: {k}")
            obj[k] = v
        return obj
    inv = json.loads(raw, object_pairs_hook=no_dup)
    if not isinstance(inv, dict):
        raise Fail("topo nao e objeto")
    return inv, raw

def main(argv):
    if len(argv) != 2:
        print("uso: systemd14_check.py <inventario.json>", file=sys.stderr)
        return 2
    try:
        inv, raw = load(argv[1])
        n = check(inv, raw)
    except Exception as e:  # fail-closed: qualquer erro reprova
        print(f"FAIL {e}")
        return 1
    print(f"PASS BLOCKED cobertura={n} NAO-FLASHABLE HW=0 authorizes=false")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
