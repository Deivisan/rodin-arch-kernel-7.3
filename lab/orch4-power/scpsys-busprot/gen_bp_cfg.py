#!/usr/bin/env python3
"""Gera proposta .bp_cfg upstream a partir de busprot-vendor.json.
EMI (md) sai comentada como BLOCKER: nao existe BUS_PROT_BLOCK_EMI_*
upstream; inventar bloco reusando INFRA/SMI seria errado.
Uso: gen_bp_cfg.py [busprot-vendor.json] > bp-cfg-proposal.inc
"""
import json, sys
from pathlib import Path

data = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else
                       Path(__file__).with_name("busprot-vendor.json")
                       ).read_text())
print("/* PROPOSTA staging NAO-FLASHABLE HW=0 - nao incluir sem")
print(" * BUS_PROT_BLOCK_EMI_NEMI/SEMI + access-controllers + prova HW.")
print(f" * Fonte vendor sha256={data['vendor_sha256']} */")
for d in data["domains"]:
    if not d["bp"]:
        print(f"/* {d['controller']} {d['name']}: vendor sem bp_table "
              f"(HWV/sem protecao) - bp_cfg vazio e o dado real */")
        continue
    print(f"\t/* {d['controller']} {d['name']} "
          f"({len(d['bp'])} steps) */")
    print("\t.bp_cfg = {")
    for e in d["bp"]:
        macro = "BUS_PROT_WR_IGN" if e["ignore_clr_ack"] else "BUS_PROT_WR"
        bits = " | ".join(f"BIT({b})" for b in e["mask_bits"])
        line = (f"\t\t{macro}({e['upstream_block']}, {bits}, "
                f"{e['set_ofs']}, {e['clr_ofs']}, {e['sta_ofs']}),"
                f" /* vendor L{e['vendor_line']} en={e['en_ofs']} */")
        if e["upstream_block"] is None:
            line = (f"\t\t/* BLOCKER EMI {e['dt_property']} "
                    f"base={e['regmap_base']}: {macro}(EMI_?, {bits}, "
                    f"{e['set_ofs']}, {e['clr_ofs']}, {e['sta_ofs']}) "
                    f"vendor L{e['vendor_line']} */")
        print(line)
    print("\t},")
