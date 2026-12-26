#!/usr/bin/env python3
"""Extrai bp_table vendor MT6899 -> JSON auditavel. Fail-closed:
qualquer macro/dominio nao parseado aborta (rc!=0), nada e inventado.
Uso: extract_busprot.py <mtk-scpsys-mt6899.c> <saida.json>
"""
import hashlib, json, re, sys
from pathlib import Path

TYPES = {  # enum regmap_type + bus_list, mtk-scpsys-mt6899.c:175-189
    "IFR_TYPE": ("infra-ifrbus-ao-reg-bus", "INFRA", 0x1002C000),
    "EMI_NEMICFG_AO_MEM_PROT_REG_TYPE":
        ("emi-nemicfg-ao-mem-prot-reg-bus", None, 0x10270000),
    "EMI_SEMICFG_AO_MEM_PROT_REG_TYPE":
        ("emi-semicfg-ao-mem-prot-reg-bus", None, 0x1030E000),
    "VLP_TYPE": ("vlpcfg", "VLP", 0x1C00C000),
}  # bases/tamanho 0x1000: mt6899.dts vendor (syscon nodes)

def main() -> int:
    src = Path(sys.argv[1]); raw = src.read_bytes(); text = raw.decode()
    joined = text.replace("\\\n", " ")
    masks = {}
    for m in re.finditer(r"#define\s+(MT6899_\w*PROT\w*)\s+(.+)", joined):
        bits = [int(b) for b in re.findall(r"BIT\((\d+)\)", m.group(2))]
        if not bits or max(bits) > 31:
            raise SystemExit(f"mascara invalida: {m.group(1)}")
        masks[m.group(1)] = bits
    if not masks:
        raise SystemExit("nenhuma mascara PROT encontrada")

    domains, used, ctrl = [], set(), None
    lines = text.splitlines()
    cur = None
    for i, ln in enumerate(lines, 1):
        if "scp_domain_mt6899_spm_data" in ln: ctrl = "spm"
        if "scp_domain_mt6899_hfrp_data" in ln: ctrl = "hfrp"
        m = re.search(r"\[(MT6899_POWER_DOMAIN_\w+)\]\s*=\s*\{", ln)
        if m:
            if ctrl is None: raise SystemExit(f"dominio fora de array L{i}")
            cur = {"controller": ctrl, "id_macro": m.group(1),
                   "name": None, "line": i, "bp": []}
            domains.append(cur); continue
        if cur is None: continue
        m = re.search(r'\.name\s*=\s*"([^"]+)"', ln)
        if m and cur["name"] is None: cur["name"] = m.group(1)
    # bp entries (podem quebrar em 2 linhas)
    flat = [(i + 1, ln) for i, ln in enumerate(lines)]
    dom_by_line = sorted(domains, key=lambda d: d["line"])
    def owner(line):
        cand = [d for d in dom_by_line if d["line"] <= line]
        return cand[-1] if cand else None
    pat = re.compile(
        r"(BUS_PROT_IGN|BUS_PROT)\((\w+),\s*(0x[0-9a-fA-F]+),\s*"
        r"(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+),\s*(0x[0-9a-fA-F]+),\s*"
        r"(MT6899_\w+)\)")
    blob = "\n".join(ln for _, ln in flat)
    for m in pat.finditer(blob):
        line = blob[:m.start()].count("\n") + 1
        kind, typ, seto, clro, eno, stao, mask = m.groups()
        if typ not in TYPES: raise SystemExit(f"tipo desconhecido {typ} L{line}")
        if mask not in masks: raise SystemExit(f"mascara sem define {mask} L{line}")
        d = owner(line)
        if d is None: raise SystemExit(f"bp sem dominio L{line}")
        used.add(mask)
        prop, block, base = TYPES[typ]
        d["bp"].append({
            "step": len(d["bp"]), "vendor_line": line,
            "vendor_macro": kind, "ignore_clr_ack": kind == "BUS_PROT_IGN",
            "type": typ, "dt_property": prop, "regmap_base": hex(base),
            "regmap_size": "0x1000", "upstream_block": block,
            "set_ofs": hex(int(seto, 16)), "clr_ofs": hex(int(clro, 16)),
            "en_ofs": hex(int(eno, 16)), "sta_ofs": hex(int(stao, 16)),
            "mask_macro": mask, "mask_bits": masks[mask],
            "mask": hex(sum(1 << b for b in masks[mask])),
        })
    # fail-closed: toda ocorrencia BUS_PROT( tem que ter casado no regex
    n_raw = len(re.findall(r"BUS_PROT(?:_IGN)?\(", blob))
    n_bp = sum(len(d["bp"]) for d in domains)
    if n_raw != n_bp:
        raise SystemExit(f"BUS_PROT raw={n_raw} parseados={n_bp}")
    for d in domains:
        if not d["name"]: raise SystemExit(f"dominio sem nome {d['id_macro']}")
        if len(d["bp"]) > 7:  # SPM_MAX_BUS_PROT_DATA upstream
            raise SystemExit(f"{d['name']}: {len(d['bp'])} steps > 7 upstream")
        for e in d["bp"]:
            for k in ("set_ofs", "clr_ofs", "en_ofs", "sta_ofs"):
                v = int(e[k], 16)
                if v % 4 or v >= 0x1000:
                    raise SystemExit(f"{d['name']} {k}={e[k]} fora da janela")
            if int(e["set_ofs"], 16) == 0:
                raise SystemExit(f"{d['name']}: set_ofs=0 (en_ofs viraria escrita)")
    out = {
        "schema": 1, "soc": "mt6899", "nao_flashable": True, "hw_proof": 0,
        "vendor_file": "kernel_device_modules-6.6/drivers/soc/mediatek/"
                       "mtk-scpsys-mt6899.c",
        "vendor_sha256": hashlib.sha256(raw).hexdigest(),
        "vendor_lines": len(lines),
        "semantics": "BUS_PROT(_type,set,clr,en,sta,mask): ack_mask=mask, "
                     "ignore_clr_ack=false; BUS_PROT_IGN: true "
                     "(scpsys.h _BUS_PROT). en_ofs so leitura debug "
                     "quando set_ofs!=0 (mtk-scpsys.c bus_prot set/clr).",
        "upstream_map": "BUS_PROT->BUS_PROT_WR(block,mask,set,clr,sta); "
                        "BUS_PROT_IGN->BUS_PROT_WR_IGN(...); EMI nemi/semi "
                        "sem BUS_PROT_BLOCK_* upstream = BLOCKER (md).",
        "domains": domains,
        "domains_without_bp": [d["name"] for d in domains if not d["bp"]],
        "unused_mask_defines": sorted(set(masks) - used),
        "totals": {"domains": len(domains), "bp_steps": n_bp,
                   "by_type": {t: sum(1 for d in domains for e in d["bp"]
                                      if e["type"] == t) for t in TYPES},
                   "max_steps": max(len(d["bp"]) for d in domains)},
    }
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1) + "\n")
    print(f"OK domains={len(domains)} bp_steps={n_bp} "
          f"max_steps={out['totals']['max_steps']} "
          f"sem_bp={out['domains_without_bp']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
