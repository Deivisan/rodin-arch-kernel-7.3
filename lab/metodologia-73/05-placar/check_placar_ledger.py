#!/usr/bin/env python3
"""Checker fail-closed do ledger 190 celulas (NAO-FLASHABLE, HW=0).

rc=0 PASS / rc=3 BLOCKED. Invariantes:
- pin 54/190, pct_x100=2842 recomputado half-up, HW=0, G5 blocked;
- taxonomia exata: 21 subsistemas x 9 dims + boot-dt/image = 190
  cell_ids unicos, cell_id == subsystem/dim;
- decomposed + unattributed == 54, decomposed <= 54 (sem subir %);
- celula atribuida: evidencia checker/test/build-stub com rc=0,
  ref relativa sem .., sha256 completo, kind casa com a dim;
- anti-double-count: uma ref de evidencia prova no maximo 1 celula;
- celula nao creditada: evidence null (sem prova escondida);
- com --repo: arquivo de evidencia existe e sha256 confere.
"""
import hashlib
import json
import pathlib
import re
import sys
from fractions import Fraction

SUBSYSTEMS = [
    "boot-dt", "clocks", "pinctrl", "iommu-smi", "display", "gpu",
    "touch", "audio", "modem-ccci", "wifi-bt", "camera", "sensores",
    "termica-lvts", "charger", "usb", "ufs", "suspend", "opp-cpufreq",
    "nfc", "fingerprint", "gps-connsys",
]
DIMS = ["dt", "driver", "defconfig", "checker", "test", "doc",
        "patch", "binding", "build"]
KIND_FOR_DIM = {"checker": {"checker"}, "test": {"test"},
                "build": {"build-stub"}}
TOP_KEYS = {
    "lane", "kernel_target", "device", "soc", "claimed_verdict",
    "flashable", "authorizes_flash", "executes_hardware",
    "forbidden_actions", "score", "legacy_pool", "decomposed",
    "unattributed", "subsystems", "dims", "extra_cells",
    "subsystems_not_reaudited", "gates", "taxonomy_note", "proof_rule",
    "rejected_attempts", "cells",
}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validate(led, repo=None):
    errs = []
    if not isinstance(led, dict):
        return ["ledger nao e objeto"]
    if set(led) != TOP_KEYS:
        errs.append(f"chaves topo divergem: {sorted(set(led) ^ TOP_KEYS)}")
        return errs
    if led["claimed_verdict"] != "NAO-FLASHABLE":
        errs.append("verdict != NAO-FLASHABLE")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        if led[k] is not False:
            errs.append(f"{k} != false")
    if led["kernel_target"] != "7.3" or led["device"] != "rodin":
        errs.append("kernel/device divergem")
    if led["forbidden_actions"] != ["flash", "reboot", "ufs-write",
                                     "gpt-write", "dl0-playback"]:
        errs.append("travas divergem")
    score = led["score"]
    if not isinstance(score, dict) or set(score) != {
            "offline_numerator", "denominator", "pct_x100", "hw_numerator"}:
        errs.append("score chaves divergem")
        score = {}
    for k, want in (("offline_numerator", 54), ("denominator", 190),
                    ("hw_numerator", 0)):
        if not is_int(score.get(k)) or score.get(k) != want:
            errs.append(f"score.{k} != {want} (pin)")
    if is_int(score.get("offline_numerator")) and is_int(score.get("denominator")) \
            and score["denominator"]:
        pct = Fraction(10000 * score["offline_numerator"],
                       score["denominator"])
        half_up = int(pct + Fraction(1, 2))
        if score.get("pct_x100") != half_up or half_up != 2842:
            errs.append("pct_x100 nao recomputa 2842")
    if not is_int(led["legacy_pool"]) or led["legacy_pool"] != 54:
        errs.append("legacy_pool != 54")
    if led["subsystems"] != SUBSYSTEMS:
        errs.append("subsistemas divergem dos 21")
    if led["dims"] != DIMS:
        errs.append("dims divergem")
    if led["extra_cells"] != ["boot-dt/image"]:
        errs.append("extra_cells divergem")
    if led["subsystems_not_reaudited"] != SUBSYSTEMS:
        errs.append("not-reaudited != 21 subsistemas")
    if led["gates"] != {"G0": "pass-offline", "G1": "pending",
                         "G2": "pending", "G3": "pending",
                         "G4": "pending", "G5": "blocked"}:
        errs.append("gates divergem (G5 tem que ser blocked)")

    expected = {f"{s}/{d}" for s in SUBSYSTEMS for d in DIMS}
    expected.add("boot-dt/image")
    cells = led["cells"]
    if not isinstance(cells, list) or len(cells) != 190:
        errs.append("cells != 190")
        cells = cells if isinstance(cells, list) else []
    seen_ids, seen_refs, decomposed = set(), set(), 0
    for c in cells:
        if not isinstance(c, dict) or set(c) != {
                "cell_id", "subsystem", "dim", "status", "evidence"}:
            errs.append(f"celula chaves divergem: {c!r:.80}")
            continue
        cid = c["cell_id"]
        if cid in seen_ids:
            errs.append(f"cell_id duplicado: {cid}")
        seen_ids.add(cid)
        if cid != f"{c['subsystem']}/{c['dim']}":
            errs.append(f"cell_id nao casa subsystem/dim: {cid}")
        if c["status"] == "attributed-legacy":
            decomposed += 1
            ev = c["evidence"]
            if not isinstance(ev, dict) or set(ev) != {
                    "kind", "ref", "rc", "command", "sha256"}:
                errs.append(f"{cid}: evidencia chaves divergem")
                continue
            if ev["kind"] not in KIND_FOR_DIM.get(c["dim"], set()):
                errs.append(f"{cid}: kind {ev['kind']} nao prova dim {c['dim']}")
            if not is_int(ev["rc"]) or ev["rc"] != 0:
                errs.append(f"{cid}: rc != 0")
            ref = ev["ref"]
            if not isinstance(ref, str) or not ref or ref.startswith("/") \
                    or ".." in ref.split("/") or "://" in ref:
                errs.append(f"{cid}: ref invalida {ref!r}")
            elif ref in seen_refs:
                errs.append(f"double-count: ref repetida {ref}")
            seen_refs.add(ref)
            if not isinstance(ev["sha256"], str) \
                    or not SHA_RE.match(ev["sha256"]):
                errs.append(f"{cid}: sha256 invalido")
            elif repo is not None and isinstance(ref, str):
                p = pathlib.Path(repo) / ref
                if not p.is_file():
                    errs.append(f"{cid}: evidencia ausente no repo {ref}")
                elif hashlib.sha256(p.read_bytes()).hexdigest() != ev["sha256"]:
                    errs.append(f"{cid}: sha256 diverge do repo {ref}")
            if not isinstance(ev["command"], str) or not ev["command"]:
                errs.append(f"{cid}: command vazio")
            elif isinstance(ref, str) and ref \
                    and pathlib.Path(ref).stem not in ev["command"] \
                    and ref not in ev["command"]:
                errs.append(f"{cid}: command nao cita a evidencia {ref}")
            if isinstance(ref, str) and (ref.startswith(
                    ("lab/swarm/", "docs/swarm/", "tests/test_swarm_"))):
                errs.append(f"{cid}: evidencia de papel (swarm) {ref}")
        elif c["status"] == "not-credited":
            if c["evidence"] is not None:
                errs.append(f"{cid}: not-credited com evidencia escondida")
        else:
            errs.append(f"{cid}: status desconhecido {c['status']!r}")
    if seen_ids != expected:
        errs.append(f"taxonomia diverge: faltam {sorted(expected-seen_ids)} "
                    f"sobram {sorted(seen_ids-expected)}")
    if not is_int(led["decomposed"]) or led["decomposed"] != decomposed:
        errs.append("decomposed nao casa contagem de atribuidas")
    if decomposed > 54:
        errs.append("decomposed > 54 (inflacao do pool legado)")
    if not is_int(led["unattributed"]) \
            or led["unattributed"] != 54 - decomposed:
        errs.append("invariante decomposed+unattributed=54 quebrado")
    rej = led["rejected_attempts"]
    if not isinstance(rej, list) or not rej or len(set(rej)) != len(rej) \
            or not all(isinstance(x, str) and x for x in rej):
        errs.append("rejected_attempts invalido (lista nao-vazia unica)")
    for k in ("lane", "soc", "taxonomy_note", "proof_rule"):
        if not isinstance(led[k], str) or not led[k]:
            errs.append(f"{k} vazio/nao-string")
    blob = json.dumps(led)
    if "/home/" in blob or re.search(r"\b100\.\d+\.\d+\.\d+\b", blob):
        errs.append("caminho-home/IP no ledger")
    return errs


def main(argv):
    here = pathlib.Path(__file__).parent
    path = here / "ledger.json"
    repo = None
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--repo":
            repo = args.pop(0)
        elif a == "--ledger":
            path = pathlib.Path(args.pop(0))
        else:
            print(f"BLOCKED: arg desconhecido {a}")
            return 3
    try:
        led = json.loads(path.read_text())
    except Exception as e:  # fail-closed
        print(f"BLOCKED: ledger ilegivel: {e}")
        return 3
    errs = validate(led, repo=repo)
    if errs:
        for e in errs:
            print(f"BLOCKED: {e}")
        return 3
    print(f"PASS placar ledger: 54/190=28,42% offline HW=0 "
          f"decomposed={led['decomposed']} "
          f"unattributed={led['unattributed']} cells=190 "
          f"NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
