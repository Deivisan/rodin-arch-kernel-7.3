#!/usr/bin/env python3
"""Checker offline w11-73-socinfo11. Scan de higiene SO nesta lane.

Uso: python3 socinfo11_check.py [--json]   (rc!=0 se algo reprovar)
NAO-FLASHABLE HW=0 authorizes=false: nao le sysfs/efuse/DT reais.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import socinfo11_model as m

HERE = pathlib.Path(__file__).resolve().parent
TREE = HERE.parents[2]  # tree/


def load(name):
    return json.loads((HERE / name).read_text())


def lane_files():
    """Arquivos proprios da lane (scan restrito, nunca workspace inteiro)."""
    files = [p for p in HERE.rglob("*") if p.is_file()
             and "__pycache__" not in p.parts]
    files.append(TREE / "docs/swarm/w11-73-socinfo11.md")
    files.append(TREE / "tests/test_swarm_w11_73_socinfo11.py")
    return [p for p in files if p.exists()]


def run():
    errs = []
    inv, fx, mx = load("inventory.json"), load("fixtures.json"), load("matrix.json")
    errs += [f"inventory: {e}" for e in m.validate_design(
        {k: v for k, v in inv.items() if k != "notes"})]
    if inv.get("attributes") and any(a["present"] for a in inv["attributes"]):
        errs.append("inventory: atributo presente sem gate satisfeito")
    # matrix coerente com o modelo
    if mx.get("lane") != m.LANE or mx.get("flashable") is not False \
            or mx.get("authorizes") is not False or mx.get("hw") != 0 \
            or type(mx.get("hw")) is not int:
        errs.append("matrix: topo deve ser lane/NAO-FLASHABLE/HW=0/authorizes=false")
    for row in mx.get("rows", []):
        if row["name"] in m.FORBIDDEN_ATTRS:
            if row["class"] != "unique_identifier_forbidden" \
                    or row["present"] is not False or row["value"] is not None \
                    or row["mode"] is not None:
                errs.append(f"matrix: proibido mal classificado {row['name']}")
        elif row["name"] in m.ATTRS:
            if row["present"] is not False or row["value"] is not None \
                    or row["mode"] != 0o444:
                errs.append(f"matrix: candidato deve estar ausente/null/0444 {row['name']}")
        else:
            errs.append(f"matrix: linha desconhecida {row['name']}")
    if {r["name"] for r in mx.get("rows", [])} != set(m.ATTRS) | {
            "serial_number", "imei", "chip_uid"}:
        errs.append("matrix: linhas devem cobrir candidatos + 3 proibidos")
    # fixtures
    results = {}
    for f in fx.get("fixtures", []):
        got = m.classify(f["design"])
        results[f["id"]] = got
        if got != f["expected"]:
            errs.append(f"fixture {f['id']}: esperado {f['expected']} veio {got} "
                        f"{m.validate_design(f['design'])}")
    neg = sum(1 for f in fx["fixtures"] if f["expected"] == "refused")
    if neg < 12:
        errs.append(f"fixtures negativas {neg} < 12")
    # higiene: texto dos arquivos da lane (sem .pyc, sem sair da lane)
    for p in lane_files():
        if p.suffix == ".pyc":
            errs.append(f"hygiene: .pyc na lane {p.name}")
            continue
        m.hygiene(p.read_text(errors="replace"), errs, p.name)
    return errs, {"fixtures": len(fx["fixtures"]), "negativas": neg,
                  "pass": sum(1 for v in results.values() if v == "pass"),
                  "arquivos_scan": len(lane_files())}


if __name__ == "__main__":
    errs, stats = run()
    if "--json" in sys.argv:
        print(json.dumps({"lane": m.LANE, "ok": not errs, "erros": errs,
                          **stats, "flashable": False, "hw": 0,
                          "authorizes": False}, ensure_ascii=False))
    else:
        print(f"{m.LANE}: {'OK' if not errs else 'FAIL'} {stats} "
              f"NAO-FLASHABLE HW=0 authorizes=false")
        for e in errs:
            print(" -", e)
    sys.exit(1 if errs else 0)
