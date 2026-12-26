#!/usr/bin/env python3
"""Lane 28: reavaliacao G0-G5 fail-closed (NAO-FLASHABLE, sem push).

Valida gates28.json contra os pins medidos nas lanes 14-25 e confere o
sha256 dos arquivos de evidencia vizinhos. Qualquer promocao de gate,
evidencia stale creditada ao HEAD atual ou flashable != False reprova.
Exit 0 = avaliacao integra (veredito FAIL-NAO-FLASHABLE); exit 2 = FAIL.
"""
import hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED = {"G0": "PARTIAL", "G1": "FAIL", "G2": "PARTIAL",
            "G3": "STALE", "G4": "PARTIAL", "G5": "BLOCKED"}
MAIN = "f043fc26a842f078d5c65e6bef7a1ed45d8664a6"

def check(d, base=HERE.parents[2]):
    errs = []
    if d.get("marker") != "NAO-FLASHABLE": errs.append("marker")
    if d.get("flashable") is not False: errs.append("flashable")
    if d.get("authorizes_flash") is not False: errs.append("authorizes_flash")
    if d.get("hw_numerator") != 0 or isinstance(d.get("hw_numerator"), bool): errs.append("hw")
    if d.get("main_head") != MAIN: errs.append("main_head")
    if d.get("ci_run") != 51927585484 or d.get("ci_conclusion") != "in_progress": errs.append("ci")
    if d.get("overall") != "FAIL-NAO-FLASHABLE": errs.append("overall")
    if d.get("gates_pass_current_head") != 0: errs.append("pass_count")
    gates = d.get("gates")
    if not isinstance(gates, dict) or set(gates) != set(EXPECTED): errs.append("gates_keys")
    else:
        for g, verdict in EXPECTED.items():
            e = gates[g]
            if e.get("verdict") != verdict: errs.append(f"{g}.verdict")
            if e.get("pass") is not False: errs.append(f"{g}.pass")
            if not e.get("blockers"): errs.append(f"{g}.blockers")
            # evidencia de outro commit nunca credita o HEAD atual
            if e.get("evidence_head") not in (None, MAIN) and not e.get("stale_or_split"):
                errs.append(f"{g}.stale")
    ev = d.get("evidence")
    if not isinstance(ev, dict) or len(ev) < 6: errs.append("evidence_keys")
    else:
        for rel, sha in ev.items():
            p = base / rel
            if not p.is_file(): errs.append(f"missing:{rel}"); continue
            if hashlib.sha256(p.read_bytes()).hexdigest() != sha: errs.append(f"sha:{rel}")
    return errs

def main():
    d = json.loads((HERE / "gates28.json").read_text())
    errs = check(d)
    if errs:
        print("FAIL gates28: " + ",".join(errs), file=sys.stderr); return 2
    print("PASS gates28 integra G0=PARTIAL G1=FAIL G2=PARTIAL G3=STALE G4=PARTIAL "
          "G5=BLOCKED pass=0/6 HW=0 NAO-FLASHABLE")
    return 0

if __name__ == "__main__":
    sys.exit(main())
