#!/usr/bin/env python3
"""Fail-closed: ledger placar 7.3 54/190=28,42% HW0, credito novo 0.

Sem prova integrada (cell_id+evidencia) nada itemiza: decomposicao honesta
e 0 nomeadas + 54 opacas / 190 nao-alocadas. rc=0 PASS, rc=3 BLOCKED.
Uso: check_ledger.py [ledger.json] [--repo RAIZ]  (--repo confere sha256 fontes)

Snapshot pinado em HEAD: schema/kernel/device/soc, chaves exatas em todos
os niveis (campo extra = BLOCKED), ids de subsistemas/gates, refs+sha256
das fontes e textos de nota/unlock sao constantes; tipo errado (bool/float
no lugar de int, nao-objeto) e BLOCKED, nunca crash nem PASS.
"""
import hashlib
import json
import pathlib
import re
import sys
from fractions import Fraction

HEAD = "2cab468788ebbfae67cf09967f7ef2d257c3a947"
TOP_KEYS = {"schema", "kernel", "device", "soc", "repo_head", "verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "credit_cells_this_lane", "deltas_recorded", "score",
            "decomposition", "subsystems", "gates", "not_cells", "sources",
            "unlock_delta_honesto"}
SCORE_KEYS = {"denominator", "offline_numerator", "offline_percent_2dp",
              "hw_numerator", "hw_percent_2dp", "complement_cells",
              "complement_percent_2dp", "one_cell_pp_2dp"}
SUB_IDS = ["boot-dt", "clocks", "pinctrl", "iommu-smi", "display", "gpu",
           "touch", "audio", "modem-ccci", "wifi-bt", "camera", "sensores",
           "termica-lvts", "charger", "usb", "ufs", "suspend",
           "opp-cpufreq", "nfc", "fingerprint", "gps-connsys"]
SUB_KEYS = {"id", "status", "allocated_cells", "credited_offline_cells",
            "credited_hw_cells", "evidence"}
GATES = [("G0", "pass-offline"), ("G1", "pending"), ("G2", "pending"),
         ("G3", "pending"), ("G4", "pending"), ("G5", "blocked")]
NOT_CELLS = {"docs_swarm_md": 296, "lab_swarm_dirs": 298, "tests_files": 372,
             "patches_rodin_patch_files": 127, "stagings_preserved_claimed": 277,
             "note": "artefato nao e celula; converter 1:1 seria "
                     "double-count/inflacao; contagens remedidas em 2cab468"}
SOURCES = [
    ("README.md",
     "a77102fdb73f9b9b273b0f6a35ee165fe100518678b4e8f78ba3bb55996bdf27"),
    ("docs/swarm/w1-73-placar.md",
     "386fdf9e193ee40fd3846b3eba08a38ed2205cd56fc46ec69163802ea7db012a"),
    ("docs/swarm/w3-73-placar3.md",
     "fffe69495ed13745e41a41717dd5411f462fa13e705577938a13c218c2875cce"),
    ("docs/swarm/w5-73-placar5.md",
     "553b7e744135917b0bd0e0342462c1e2226b7b6d4de0b42eaa5b1073dde13654"),
    ("docs/swarm/w8-73-placar8.md",
     "5c70683e805e953f2af5899485655cf59ef4881f3a00c31896e805d8f5447ebb"),
    ("docs/swarm/w12-73-placar12.md",
     "2a70292100fbaff035367fa8f83fc8132342555ca78f6d3e3f457bb3dd574e05"),
    ("lab/swarm/w1-73-placar/manifest.json",
     "f7930732c06bddcecdbd25ad209f0962375aeb229f411bb54d8dff68daa1d1a5"),
    ("lab/swarm/w3-73-placar3/manifest.json",
     "cde9154ad03c8d3784a88534e8c9dde2c51483eab71ee6db8457b250ef1cb172"),
]
DECOMP_NOTES = {
    "denominator": "nenhuma fonte estreita aloca celulas por subsistema; "
                   "21 subsistemas sem peso",
    "offline_numerator": "54=0 nomeadas+54 agregado opaco "
                         "(preserved-7.3-staging-inventory, 277 stagings); "
                         "sem prova integrada nova, credito novo 0",
}
UNLOCK = [
    "1-definir taxonomia celula (subsistema x tipo-de-prova) e alocar 190 "
    "com cell_id unicos antes de creditar",
    "2-reauditar as 54 opacas: cell_id+evidencia(rc=0,sha256 completo,ref "
    "relativa)+lane-fonte!=reauditor, ou retracao com motivo (placar pode cair)",
    "3-so entao delta: +1=55/190=28,95% (+0,53pp); +3=57/190=30,00%; HW 0 "
    "ate prova no aparelho+G5/OK Deivison",
    "4-atualizar baseline+score+ledger(w3)+hash-chain(w8) juntos; nunca so "
    "o percentual",
]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def pct_x100(n, d=190):
    """Percentual x100 half-up exato via Fraction (2842 == 28,42%)."""
    v = Fraction(10000 * n, d)
    return v.numerator // v.denominator + (1 if v - v.numerator // v.denominator >= Fraction(1, 2) else 0)


def _is_int(v):
    return type(v) is int


def check(m, repo=None):
    errs = []

    def chk(c, msg):
        if not c:
            errs.append(msg)

    if not isinstance(m, dict):
        return ["ledger nao-objeto"]
    chk(set(m) == TOP_KEYS, "chaves topo exatas (extra/ausente=BLOCKED)")
    chk((m.get("schema"), m.get("kernel"), m.get("device"), m.get("soc")) ==
        ("rodin-73-placar-ledger/v2", "7.3", "rodin", "MT6899"),
        "schema/kernel/device/soc pinados")
    s, d = m.get("score"), m.get("decomposition")
    if not isinstance(s, dict) or not isinstance(d, dict):
        return errs + ["score/decomposition nao-objeto"]
    chk(set(s) == SCORE_KEYS, "chaves score exatas")
    chk(set(d) == {"denominator", "offline_numerator", "complement", "hw"},
        "chaves decomposition exatas")
    chk(m.get("repo_head") == HEAD, "head")
    chk(m.get("verdict") == "NAO-FLASHABLE" and m.get("flashable") is False
        and m.get("authorizes_flash") is False and m.get("executes_hardware") is False, "travas")
    chk(_is_int(m.get("credit_cells_this_lane")) and m.get("credit_cells_this_lane") == 0
        and _is_int(m.get("deltas_recorded")) and m.get("deltas_recorded") == 0,
        "credito!=0 sem prova integrada")
    chk((s.get("denominator"), s.get("offline_numerator"), s.get("hw_numerator"),
         s.get("complement_cells")) == (190, 54, 0, 136), "score pin 54/190 HW0")
    chk(all(_is_int(s.get(k)) for k in
            ("denominator", "offline_numerator", "hw_numerator", "complement_cells")), "bool!=int")
    chk(pct_x100(54) == 2842 and s.get("offline_percent_2dp") == 28.42
        and type(s.get("offline_percent_2dp")) is float, "pct offline 28,42")
    chk(pct_x100(136) == 7158 and s.get("complement_percent_2dp") == 71.58
        and type(s.get("complement_percent_2dp")) is float, "pct complemento")
    chk(pct_x100(0) == 0 and s.get("hw_percent_2dp") == 0.0
        and type(s.get("hw_percent_2dp")) is float, "pct HW")
    chk(s.get("one_cell_pp_2dp") == 0.53
        and type(s.get("one_cell_pp_2dp")) is float, "pct 1 celula 0,53")
    chk(54 + 136 == 190, "54+136!=190")
    for k, total in (("denominator", 190), ("offline_numerator", 54),
                     ("complement", 136), ("hw", 0)):
        e = d.get(k)
        if not isinstance(e, dict):
            errs.append(f"decomp {k} nao-objeto")
            continue
        item_key = "itemized_cells" if k == "denominator" else "itemized_cell_ids"
        op_key = "unallocated_opaque" if k == "denominator" else "opaque_aggregate"
        want = {"total", item_key, op_key} | ({"note"} if k in DECOMP_NOTES else set())
        chk(set(e) == want, f"decomp {k}: chaves exatas")
        item, op = e.get(item_key), e.get(op_key)
        chk(_is_int(e.get("total")) and e.get("total") == total
            and _is_int(item) and _is_int(op) and item + op == total,
            f"decomp {k}: {item}+{op}!={total}")
        chk(item == 0, f"decomp {k}: itemizado sem prova nesta lane")
        if k in DECOMP_NOTES:
            chk(e.get("note") == DECOMP_NOTES[k], f"decomp {k}: nota pinada")
    subs = m.get("subsystems")
    if not isinstance(subs, list) or not all(isinstance(x, dict) for x in subs):
        errs.append("subsystems nao-lista-de-objetos")
        subs = []
    chk([x.get("id") for x in subs] == SUB_IDS, "21 subsistemas ids pinados")
    chk(all(set(x) == SUB_KEYS and x.get("status") == "not-reaudited"
            and x.get("allocated_cells") is None
            and x.get("credited_offline_cells") is None
            and _is_int(x.get("credited_hw_cells"))
            and x.get("credited_hw_cells") == 0 and x.get("evidence") == []
            for x in subs),
        "subsistema com alocacao/credito inventado")
    gates = m.get("gates")
    if not isinstance(gates, list) or not all(isinstance(g, dict) for g in gates):
        errs.append("gates nao-lista-de-objetos")
        gates = []
    chk([(g.get("id"), g.get("status")) for g in gates] == GATES
        and all(set(g) == {"id", "status"} for g in gates), "gates G0-G5 pinados")
    chk(m.get("not_cells") == NOT_CELLS
        and isinstance(m.get("not_cells"), dict)
        and all(_is_int(v) for k, v in m["not_cells"].items() if k != "note"),
        "not_cells pinado (artefato nao e celula)")
    chk(m.get("unlock_delta_honesto") == UNLOCK, "unlock pinado")
    src = m.get("sources")
    if not isinstance(src, list) or not all(isinstance(x, dict) for x in src):
        errs.append("sources nao-lista-de-objetos")
        src = []
    chk([(x.get("ref"), x.get("sha256")) for x in src] == SOURCES
        and all(set(x) == {"ref", "sha256"} and HEX64.match(x.get("sha256", ""))
                for x in src), "fontes ref+sha256 pinadas")
    if repo is not None:
        raiz = pathlib.Path(repo).resolve()
        for ref, sha in SOURCES:
            p = (raiz / ref).resolve()
            got = (hashlib.sha256(p.read_bytes()).hexdigest()
                   if p.is_file() and raiz in p.parents else "AUSENTE")
            chk(got == sha, f"fonte divergiu: {ref}")
    return errs


def _sem_duplicadas(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"chave duplicada: {k}")
        obj[k] = v
    return obj


def _constante_proibida(nome):
    raise ValueError(f"constante JSON proibida: {nome}")


def main(argv):
    repo, args, i = None, [], 0
    while i < len(argv):
        if argv[i] == "--repo":
            if i + 1 >= len(argv) or repo is not None:
                print("BLOCKED --repo sem valor/duplicado")
                return 3
            repo, i = argv[i + 1], i + 2
        elif argv[i].startswith("--"):
            print(f"BLOCKED flag desconhecida {argv[i]}")
            return 3
        else:
            args.append(argv[i])
            i += 1
    if len(args) > 1:
        print("BLOCKED argumentos posicionais extras")
        return 3
    p = pathlib.Path(args[0]) if args else pathlib.Path(__file__).with_name("ledger.json")
    try:
        m = json.loads(p.read_text(), object_pairs_hook=_sem_duplicadas,
                       parse_constant=_constante_proibida)
    except Exception as e:  # noqa: BLE001
        print(f"BLOCKED parse {e}")
        return 3
    errs = check(m, repo)
    if errs:
        print("BLOCKED")
        for e in errs:
            print(" -", e)
        return 3
    print("PASS ledger 54/190=28,42% offline HW0/190 itemized=0 opaque=54/190 "
          "complement=136 subs=21 credit=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
