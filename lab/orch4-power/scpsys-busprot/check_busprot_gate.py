#!/usr/bin/env python3
"""Gate fail-closed: scpsys/hfrpsys so pode virar okay com bp_cfg
completo (contagem vendor por dominio), blocos declarados e
access-controllers no DTS. Estado atual esperado: disabled + bp_cfg
vazio = PASS (gate segura). Flip okay sem bp_cfg = FAIL rc=1.
Uso: check_busprot_gate.py <mt6899-scpsys.dtsi> <mt6899-pm-domains.h>
     [busprot-vendor.json]
"""
import json, re, sys
from pathlib import Path

def fail(msg):
    print(f"FAIL: {msg}"); return 1

def strip(t):
    return re.sub(r"//[^\n]*","",re.sub(r"/\*.*?\*/","",t,flags=re.S))

def main() -> int:
    if len(sys.argv) < 3:
        return fail("uso: check_busprot_gate.py <dtsi> <hdr> [json]")
    try:
        dtsi = strip(Path(sys.argv[1]).read_text())
        hdr = strip(Path(sys.argv[2]).read_text())
    except OSError as e:
        return fail(f"entrada ilegivel: {e}")
    data = json.loads(Path(sys.argv[3] if len(sys.argv) > 3
                             else Path(__file__).with_name(
                                 "busprot-vendor.json")).read_text())
    if data.get("nao_flashable") is not True or data.get("hw_proof") != 0:
        return fail("json sem nao_flashable/hw_proof=0")
    # integridade dos dados reais
    total = 0
    for d in data["domains"]:
        if len(d["bp"]) > 7:
            return fail(f"{d['name']}: steps>SPM_MAX_BUS_PROT_DATA(7)")
        for e in d["bp"]:
            total += 1
            if int(e["mask"], 16) == 0 or not e["mask_bits"]:
                return fail(f"{d['name']}: mascara zero")
            if bool(e["ignore_clr_ack"]) is not e["ignore_clr_ack"]:
                return fail(f"{d['name']}: ignore_clr_ack nao-bool")
            for k in ("set_ofs", "clr_ofs", "en_ofs", "sta_ofs"):
                v = int(e[k], 16)
                if v % 4 or v >= 0x1000:
                    return fail(f"{d['name']} {k} fora da janela 0x1000")
    if total != data["totals"]["bp_steps"] or total == 0:
        return fail("total bp_steps inconsistente/vazio")

    # status dos controladores no fragmento (ausente = okay implicito)
    status = {}
    for label in ("scpsys", "hfrpsys"):
        m = re.search(rf"\b{label}:\s*power-controller@\w+\s*\{{(.*?)\n\}};",
                      dtsi, re.S)
        if not m:
            return fail(f"no {label} nao encontrado no dtsi")
        s = re.search(r'status\s*=\s*"([^"]+)"', m.group(1))
        status[label] = s.group(1) if s else "okay(implicito)"
        # Override &label posterior vence a definicao (fail-open).
        for ov in re.finditer(rf"&{label}\s*\{{(.*?)\}};", dtsi, re.S):
            for st in re.findall(r'status\s*=\s*"([^"]+)"', ov.group(1)):
                if st != "disabled":
                    status[label] = st
    # bp_cfg presente no header, por nome de dominio
    bp_names = set(re.findall(
        r'\.name\s*=\s*"([^"]+)"[^}]*?\.bp_cfg\s*=\s*\{', hdr, re.S))
    n_bp_entries = len(re.findall(r"BUS_PROT_WR(?:_IGN)?\(", hdr))
    has_blocks = "bus_prot_blocks" in hdr and "num_bus_prot_blocks" in hdr
    has_ac = "access-controllers" in dtsi
    emi_block = bool(re.search(r"BUS_PROT_BLOCK_EMI", hdr))

    # Syscons bus-prot (infra/emi/vlp) tambem sao gate: okay neles
    # sem bp_cfg completo e o mesmo flip proibido.
    for label in ("infra_ifrbus_ao","emi_nemicfg_ao","emi_semicfg_ao","vlpcfg"):
        m = re.search(rf"\b{label}:\s*syscon@\w+\s*\{{(.*?)\n\}};", dtsi, re.S)
        if not m:
            return fail(f"syscon {label} nao encontrado no dtsi")
        s = re.search(r'status\s*=\s*"([^"]+)"', m.group(1))
        status[label] = s.group(1) if s else "okay(implicito)"
        for ov in re.finditer(rf"&{label}\s*\{{(.*?)\}};", dtsi, re.S):
            for st in re.findall(r'status\s*=\s*"([^"]+)"', ov.group(1)):
                if st != "disabled":
                    status[label] = st
    print(f"status={status} bp_cfg_domains={sorted(bp_names)} "
          f"bp_entries={n_bp_entries} blocks={has_blocks} "
          f"access-controllers={has_ac} emi_block={emi_block}")
    if all(v == "disabled" for v in status.values()):
        print("PASS: disabled; gate segura flip sem bp_cfg "
              f"(vendor exige {total} steps em "
              f"{sum(1 for d in data['domains'] if d['bp'])} dominios)")
        return 0
    # algum okay: exige tudo
    need = {d["name"]: len(d["bp"]) for d in data["domains"] if d["bp"]}
    missing = sorted(set(need) - bp_names)
    if missing:
        return fail(f"okay sem bp_cfg em: {missing}")
    if n_bp_entries != total:
        return fail(f"okay com {n_bp_entries} entries, vendor exige {total}")
    if not has_blocks:
        return fail("okay sem bus_prot_blocks/num_bus_prot_blocks no soc_data")
    if not has_ac:
        return fail("okay sem access-controllers no DTS")
    if not emi_block:
        return fail("okay sem BUS_PROT_BLOCK_EMI_* (md EMI nemi/semi)")
    print("PASS: okay com bp_cfg completo (ainda exige prova HW)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
