#!/usr/bin/env python3
"""Checker fail-closed desenho KASAN/debug (w14-73-kasan14, 7.3 rodin).

NAO-FLASHABLE, HW=0, authorizes=false. Eixo: desenho KASAN/debug sem
nenhuma alegacao de fato. Invariantes duras:
- presenca null em TODA feature: true/false/"y"/"m"/"n"/0/1 reprovam
  (nem presente nem ausente e afirmado sem fonte primaria/HW).
- sem relatorio alegado: claim_report=false, report_count=null
  (0 reprova: alegaria "nenhum relatorio observado"), last_report=null,
  report_claimed=false por feature.
- custo RAM null: shadow/overhead bytes e percent null (0 reprova:
  alegaria custo zero), claim_ram_cost=false, ram_cost_bytes=null por
  feature. dt_total_gib=12 e declarado, nao medido, e nao deriva custo.
- features exatamente as 8 da matriz, config exato por feature;
  relacoes exatamente os 6 pares must-not-coenable (modos KASAN entre
  si, KCSAN x modos KASAN). Par ausente na matriz nao alega compat.
Descritor/fixtures sinteticos: nada aqui e fato medido do MT6899.
Duvida de tipo/chave/regra => FAIL (fail-closed). Stdlib, sem rede.
Uso: kasan14_checker.py check --manifest doc.json | matriz
Exit: 0 = PASS desenho, 2 = FAIL.
"""
import argparse
import json
import sys
from pathlib import Path

TOP = {"lane", "kernel", "soc", "device", "flashable", "authorizes",
       "hw_evidence", "verdict", "report", "ram_cost", "features",
       "relations"}
REPORT = {"claim_report", "report_count", "last_report", "source"}
RAM_COST = {"dt_total_gib", "shadow_bytes", "overhead_bytes",
            "overhead_percent", "claim_ram_cost", "source"}
FEATURE = {"name", "config", "presence", "status", "ram_cost_bytes",
           "report_claimed"}
RELATION = {"from", "to", "kind"}
FEATURES = {
    "kasan-generic": "CONFIG_KASAN_GENERIC",
    "kasan-sw-tags": "CONFIG_KASAN_SW_TAGS",
    "kasan-hw-tags": "CONFIG_KASAN_HW_TAGS",
    "kfence": "CONFIG_KFENCE",
    "kcsan": "CONFIG_KCSAN",
    "ubsan": "CONFIG_UBSAN",
    "debug-info": "CONFIG_DEBUG_INFO",
    "lockdep": "CONFIG_PROVE_LOCKING",
}
STATUSES = {"unknown", "candidate"}
REQUIRED_PAIRS = frozenset({
    frozenset(("kasan-generic", "kasan-sw-tags")),
    frozenset(("kasan-generic", "kasan-hw-tags")),
    frozenset(("kcsan", "kasan-generic")),
    frozenset(("kcsan", "kasan-hw-tags")),
    frozenset(("kcsan", "kasan-sw-tags")),
    frozenset(("kasan-sw-tags", "kasan-hw-tags")),
})
FORBIDDEN_TEXT = ("fastboot", "boot.img", "/dev/block", "bug: kasan",
                  "kasan: ", "report observed", "relatorio observado",
                  "shadow medido", "custo medido", "flash ")


def _exact(obj, keys, where, errs):
    if type(obj) is not dict:
        errs.append(f"{where}: deve ser objeto")
        return False
    if set(obj) != keys:
        errs.append(f"{where}: chaves {sorted(set(obj))} != {sorted(keys)}")
        return False
    return True


def _scan(value, where, errs):
    if type(value) is str:
        low = value.lower()
        for tok in FORBIDDEN_TEXT:
            if tok in low:
                errs.append(f"{where}: texto proibido {tok!r}")
    elif type(value) is dict:
        for k, v in value.items():
            _scan(v, f"{where}.{k}", errs)
    elif type(value) is list:
        for i, v in enumerate(value):
            _scan(v, f"{where}[{i}]", errs)


def check(doc):
    """Lista de erros; vazia = PASS desenho (nunca autoriza nada)."""
    errs = []
    if type(doc) is not dict or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) != TOP:
        errs.append(f"chaves topo {sorted(set(doc))} != {sorted(TOP)}")
        if TOP - set(doc):
            return errs
    _scan(doc, "doc", errs)
    for key, want in (("lane", "w14-73-kasan14"), ("kernel", "7.3"),
                      ("soc", "MT6899"), ("device", "rodin"),
                      ("verdict", "NO_GO_KASAN14")):
        if doc.get(key) != want:
            errs.append(f"{key} != {want!r}")
    if doc.get("flashable") is not False:
        errs.append("flashable deve ser false (bool)")
    if doc.get("authorizes") is not False:
        errs.append("authorizes deve ser false (bool)")
    if type(doc.get("hw_evidence")) is not int or doc["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser inteiro 0")

    rep = doc.get("report")
    if _exact(rep, REPORT, "report", errs):
        if rep["claim_report"] is not False:
            errs.append("report.claim_report deve ser false (bool)")
        for key in ("report_count", "last_report", "source"):
            if rep[key] is not None:
                errs.append(f"report.{key} deve ser null "
                            "(sem relatorio alegado; 0 tambem alega)")

    ram = doc.get("ram_cost")
    if _exact(ram, RAM_COST, "ram_cost", errs):
        if type(ram["dt_total_gib"]) is not int or ram["dt_total_gib"] != 12:
            errs.append("ram_cost.dt_total_gib deve ser inteiro 12 (DT)")
        for key in ("shadow_bytes", "overhead_bytes",
                    "overhead_percent", "source"):
            if ram[key] is not None:
                errs.append(f"ram_cost.{key} deve ser null "
                            "(custo RAM nao alegado; 0 tambem alega)")
        if ram["claim_ram_cost"] is not False:
            errs.append("ram_cost.claim_ram_cost deve ser false (bool)")

    names = []
    raw = doc.get("features")
    if type(raw) is not list or not raw:
        errs.append("features deve ser lista nao-vazia")
        raw = []
    for i, f in enumerate(raw):
        where = f"features[{i}]"
        if not _exact(f, FEATURE, where, errs):
            continue
        name = f["name"]
        if type(name) is not str or name not in FEATURES:
            errs.append(f"{where}.name desconhecida: {name!r}")
            continue
        names.append(name)
        if f["config"] != FEATURES[name]:
            errs.append(f"{where}.config != {FEATURES[name]!r} p/ {name}")
        if f["presence"] is not None:
            errs.append(f"{where}.presence deve ser null "
                        "(presenca nao afirmada nem negada)")
        if f["status"] not in STATUSES:
            errs.append(f"{where}.status fora de {sorted(STATUSES)}")
        if f["ram_cost_bytes"] is not None:
            errs.append(f"{where}.ram_cost_bytes deve ser null")
        if f["report_claimed"] is not False:
            errs.append(f"{where}.report_claimed deve ser false (bool)")
    if sorted(names) != sorted(FEATURES):
        errs.append(f"features {sorted(names)} != matriz "
                    f"{sorted(FEATURES)} (sem falta/extra/duplicada)")

    pairs = []
    raw = doc.get("relations")
    if type(raw) is not list or not raw:
        errs.append("relations deve ser lista nao-vazia")
        raw = []
    for i, r in enumerate(raw):
        where = f"relations[{i}]"
        if not _exact(r, RELATION, where, errs):
            continue
        a, b = r["from"], r["to"]
        if r["kind"] != "must-not-coenable":
            errs.append(f"{where}.kind deve ser must-not-coenable")
        if a not in FEATURES or b not in FEATURES:
            errs.append(f"{where}: endpoint fora da matriz: {a!r}/{b!r}")
            continue
        if a == b:
            errs.append(f"{where}: auto-relacao proibida")
            continue
        pairs.append(frozenset((a, b)))
    if len(pairs) != len(set(pairs)):
        errs.append("relations duplicadas")
    if set(pairs) != set(REQUIRED_PAIRS):
        errs.append("relations devem ser exatamente os 6 pares "
                    "must-not-coenable da matriz")
    return errs


def load(path):
    p = Path(path)
    if not p.is_file() or p.is_symlink():
        return None, [f"manifesto ausente/nao-regular: {p}"]
    try:
        return json.loads(p.read_text(encoding="utf-8")), []
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return None, [f"manifesto ilegivel/JSON invalido: {e}"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="KASAN/debug desenho "
                                     "NAO-FLASHABLE fail-closed")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--manifest", required=True)
    sub.add_parser("matriz")
    args = ap.parse_args(argv)
    if args.cmd == "matriz":
        print(json.dumps({"features": FEATURES,
                          "must_not_coenable": sorted(
                              sorted(p) for p in REQUIRED_PAIRS),
                          "presence": None, "report_count": None,
                          "ram_cost": None, "authorizes": False,
                          "hw_evidence": 0}, indent=2))
        return 0
    doc, errs = load(args.manifest)
    if not errs:
        errs = check(doc)
    if errs:
        for e in errs:
            print(f"FAIL NAO-FLASHABLE: {e}", file=sys.stderr)
        return 2
    print(json.dumps({"verdict": "PASS-DESENHO-NAO-FLASHABLE",
                      "lane": "w14-73-kasan14", "authorizes": False,
                      "hw_evidence": 0, "presence": None,
                      "report_claimed": False, "ram_cost": None},
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
