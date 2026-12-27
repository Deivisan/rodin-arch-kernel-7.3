#!/usr/bin/env python3
"""Testes negativos fail-closed do gate (timeout 60 no runner)."""
import json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORCH4 = ROOT.parents[2]  # raiz do repo
DTSI = ORCH4 / "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi"
HDR = ORCH4 / "drivers/pmdomain/mediatek/mt6899-pm-domains.h"
CHK = ROOT / "check_busprot_gate.py"
DATA = ROOT / "busprot-vendor.json"

def run(dtsi_text, hdr_text, data=None):
    with tempfile.TemporaryDirectory() as td:
        d, h = Path(td) / "a.dtsi", Path(td) / "a.h"
        d.write_text(dtsi_text); h.write_text(hdr_text)
        args = [sys.executable, str(CHK), str(d), str(h)]
        if data is not None:
            j = Path(td) / "a.json"; j.write_text(json.dumps(data))
            args.append(str(j))
        r = subprocess.run(args, capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr

def main():
    dtsi, hdr = DTSI.read_text(), HDR.read_text()
    data = json.loads(DATA.read_text())
    cases = []
    rc, out = run(dtsi, hdr); cases.append(("atual disabled+sem bp_cfg PASS", rc == 0, out))
    rc, out = run(dtsi.replace('status = "disabled";', 'status = "okay";', 1), hdr)
    cases.append(("flip scpsys okay sem bp_cfg FAIL", rc != 0, out))
    rc, out = run(dtsi.replace('status = "disabled";', '', 1), hdr)
    cases.append(("status ausente=okay implicito FAIL", rc != 0, out))
    rc, out = run(dtsi.replace('status = "disabled";', 'status = "okay";'), hdr)
    cases.append(("flip ambos okay FAIL", rc != 0, out))
    rc, out = run("", hdr); cases.append(("dtsi vazio FAIL", rc != 0, out))
    rc, out = run(dtsi + '\n&scpsys { status = "okay"; };\n', hdr)
    cases.append(("override &scpsys okay FAIL", rc != 0, out))
    bad = json.loads(json.dumps(data)); bad["domains"][0]["bp"][0]["mask"] = "0x0"
    bad["domains"][0]["bp"][0]["mask_bits"] = []
    rc, out = run(dtsi, hdr, bad); cases.append(("mascara zero FAIL", rc != 0, out))
    bad = json.loads(json.dumps(data)); bad["totals"]["bp_steps"] = 0
    rc, out = run(dtsi, hdr, bad); cases.append(("total adulterado FAIL", rc != 0, out))
    bad = json.loads(json.dumps(data))
    bad["domains"][0]["bp"][0]["set_ofs"] = "0x1000"
    rc, out = run(dtsi, hdr, bad); cases.append(("offset fora janela FAIL", rc != 0, out))
    # dados reais: contagens travadas
    assert data["totals"] == {"domains": 32, "bp_steps": 62, "max_steps": 7,
        "by_type": {"IFR_TYPE": 45, "EMI_NEMICFG_AO_MEM_PROT_REG_TYPE": 1,
                    "EMI_SEMICFG_AO_MEM_PROT_REG_TYPE": 1, "VLP_TYPE": 15}}, data["totals"]
    assert len(data["unused_mask_defines"]) == 36
    md = [d for d in data["domains"] if d["name"] == "md"][0]
    assert [e["upstream_block"] for e in md["bp"]] == ["INFRA", None, None]
    assert all(not e["ignore_clr_ack"] for e in md["bp"])  # unico BUS_PROT puro
    others = [e for d in data["domains"] if d["name"] != "md" for e in d["bp"]]
    assert all(e["ignore_clr_ack"] for e in others)
    ok = True
    for name, passed, out in cases:
        print(("PASS " if passed else "FAIL ") + name)
        if not passed: print(out); ok = False
    print("ALL PASS" if ok else "FAILURES")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
