#!/usr/bin/env python3
"""Fail-closed checker: MT6899 pmdomain header/data/DTSI/patches 0127+0128.

NAO-FLASHABLE, HW=0.  authorizes_flip is ALWAYS False: structural
consistency is not HW proof and never authorises status="okay",
flash, reboot or UFS writes.  Any flip (DTS okay, ENABLE_ALLOWED=1,
bp steps claimed without the full 62) fails unless a strict proof
manifest is supplied -- and even then authorizes_flip stays False.
"""
import json, re, sys
from pathlib import Path

SPM = {0: ("md", 0xE00), 1: ("conn", 0xE04), 2: ("peri-usb0", 0xE10),
       3: ("peri-audio", 0xE14), 4: ("adsp-ao", 0xE34),
       5: ("adsp-infra", 0xE30), 6: ("adsp-top-dormant", 0xE2C)}
HFRP = {2: ("isp-main", 0xE48), 3: ("isp-traw", 0xE40), 4: ("isp-dip1", 0xE44),
        10: ("cam-main", 0xE7C), 11: ("cam-mraw", 0xE6C), 12: ("cam-suba", 0xE70),
        13: ("cam-subb", 0xE74), 14: ("cam-subc", 0xE78), 15: ("cam-ccu", 0xE84),
        16: ("cam-ccu-ao", 0xE88), 17: ("disp-vcore", 0xE8C),
        19: ("mml0-shutdown", 0xE90), 20: ("mml1-shutdown", 0xE94),
        21: ("dis0-shutdown", 0xE98), 22: ("ovl0-shutdown", 0xEA0),
        23: ("dp-tx", 0xEB0), 24: ("csi-rx", 0xEB4)}
HWV = {1: ("isp-vcore", 0), 5: ("vde0", 3), 6: ("vde1", 4), 7: ("ven0", 5),
       8: ("ven1", 6), 9: ("cam-vcore", 1), 18: ("dis1-shutdown", 7)}
HFRP_HOLES = set(range(25)) - set(HFRP)          # {0,1,5,6,7,8,9,18}
COMPAT = ["mediatek,mt6899-power-controller",
          "mediatek,mt6899-hfrp-power-controller",
          "mediatek,mt6899-hwv-hfrp-power-controller"]

def ids(dt):
    out = {}
    for name, val in re.findall(r"#define\s+(MT6899_\w+)\s+(\d+)\s*$", dt, re.M):
        if name in out: raise ValueError(f"dup define {name}")
        out[name] = int(val)
    return out

def entries(hdr, idmap):
    """name -> (id, ctl_or_shift) from designated initializers."""
    found = {}
    pat = re.compile(r"\[(MT6899_POWER_DOMAIN_\w+)\]\s*=\s*"
                     r"(?:MT6899_(?:HFRP|HWV)_DOMAIN\(\"([\w-]+)\",\s*(0x[0-9A-Fa-f]+|\d+)\)"
                     r"|\{\s*\.name\s*=\s*\"([\w-]+)\"(.*?)\n\t\})", re.S)
    for m in pat.finditer(hdr):
        macro, name, val = m.group(1), m.group(2) or m.group(4), m.group(3)
        if val is None:
            c = re.search(r"\.ctl_offs\s*=\s*(0x[0-9A-Fa-f]+)", m.group(5))
            if not c: raise ValueError(f"{name}: no ctl_offs")
            val = c.group(1)
            for f in ("sta_mask = MT6899_PWR_ACK", "sta2nd_mask = MT6899_PWR_ACK_2ND"):
                if f not in m.group(5): raise ValueError(f"{name}: missing {f}")
            ps = re.findall(r"\.pwr_sta(?:2nd)?_offs\s*=\s*(0x[0-9A-Fa-f]+)", m.group(5))
            if len(ps) != 2 or any(int(x, 16) != int(val, 16) for x in ps):
                raise ValueError(f"{name}: pwr_sta != ctl")
        if name in found: raise ValueError(f"dup domain {name}")
        found[name] = (idmap[macro], int(val, 0))
    return found

def check(root: Path, manifest=None):
    e = []
    hdr = (root/"drivers/pmdomain/mediatek/mt6899-pm-domains.h").read_text()
    dt = (root/"include/dt-bindings/power/mediatek,mt6899-power.h").read_text()
    dtsi = (root/"arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi").read_text()
    patch = ""
    for _n in ("patches/rodin/0127-pmdomain-mediatek-add-MT6899-power-domain-data-heade.patch", "patches/rodin/0128-pmdomain-mediatek-add-MT6899-SCPSYS-HFRPSYS-data.patch"):
        _p = root/_n
        patch += _p.read_text() if _p.exists() else ""
    idmap = ids(dt)
    if idmap.get("MT6899_SPM_POWER_DOMAIN_NR") != 7: e.append("SPM NR != 7")
    if idmap.get("MT6899_HFRP_POWER_DOMAIN_NR") != 25: e.append("HFRP NR != 25")
    # SPM and HFRP reuse macro names? No: SPM ids collide in value only.
    # entries() keys by name; split tables by source slice instead.
    spm_src = hdr.split("hfrpsys_domain_data_mt6899")[0]
    rest = hdr.split("hfrpsys_domain_data_mt6899", 1)[1]
    hfrp_src, hwv_src = rest.split("hfrpsys_hwv_domain_data_mt6899", 1)
    try:
        spm = entries(spm_src, idmap)
        hfrp = entries(hfrp_src, idmap)
        hwv = entries(hwv_src, idmap)
    except (ValueError, KeyError) as ex:
        return {"ok": False, "errors": [str(ex)], "authorizes_flip": False}
    for label, got, want in (("spm", spm, SPM), ("hfrp", hfrp, HFRP), ("hwv", hwv, HWV)):
        exp = {n: (i, c) for i, (n, c) in want.items()}
        if got != exp: e.append(f"{label} table mismatch got={sorted(got.items())}")
    ctls = [c for _, c in list(spm.values()) + list(hfrp.values())]
    if len(set(ctls)) != len(ctls): e.append("duplicate ctl_offs")
    if any(c & 3 or not 0xE00 <= c <= 0xEB4 for c in ctls): e.append("ctl_offs range/align")
    shifts = [s for _, s in hwv.values()]
    if len(set(shifts)) != len(shifts) or 2 in shifts: e.append("hwv shift dup or shift2 claimed")
    for reg in ("0x0198", "0x019C", "0x141C", "0x1410", "0x146C", "0x1470"):
        if reg not in hdr: e.append(f"hwv reg {reg} missing")
    if "mm-infra" in spm or "mm-infra" in hfrp or "mm-infra" in hwv:
        e.append("mm-infra invented into a table (hole in both)")
    # fail-closed gates
    def define(n):
        m = re.search(rf"#define\s+{n}\s+(\d+)", hdr); return int(m.group(1)) if m else None
    if define("MT6899_BP_VENDOR_STEPS") != 62: e.append("BP vendor steps != 62")
    ported, enable = define("MT6899_BP_PORTED_STEPS"), define("MT6899_SCPSYS_ENABLE_ALLOWED")
    if ported is None or not 0 <= ported <= 62: e.append("BP ported out of range")
    if enable not in (0, 1): e.append("ENABLE_ALLOWED not 0/1")
    if ".bp_cfg" in hdr and ported != 62: e.append("bp_cfg claimed before 62 steps")
    flip = enable == 1 or 'status = "okay"' in dtsi
    if flip and ported != 62: e.append("flip without full 62-step bus-prot")
    if flip and not proof_ok(manifest): e.append("flip without strict proof manifest")
    # DTSI: disabled, children only direct-ctl ids of that controller
    # syscons vizinhos tambem sao disabled no mesmo nivel: trava
    # por controlador (scpsys/hfrpsys), nao contagem global velha.
    _sc = dtsi.split("\nscpsys: power-controller", 1)
    _sc_seg = _sc[1].split("\nhfrpsys: power-controller", 1)[0] if len(_sc) > 1 else ""
    _hf = dtsi.split("\nhfrpsys: power-controller", 1)
    _hf_seg = _hf[1] if len(_hf) > 1 else ""
    for _lbl, _seg in (("scpsys", _sc_seg), ("hfrpsys", _hf_seg)):
        if len(re.findall(r"^\tstatus = \"disabled\";", _seg, re.M)) != 1:
            e.append(f"dtsi {_lbl}: not exactly 1 disabled controller")
    for c in COMPAT[:2]:
        if c not in dtsi: e.append(f"dtsi missing {c}")
    hfrp_part = dtsi.split("\nhfrpsys: power-controller", 1)[1] if "\nhfrpsys: power-controller" in dtsi else ""
    spm_part = dtsi.split("\nhfrpsys: power-controller", 1)[0]
    for label, part, allowed in (("spm", spm_part, set(SPM)), ("hfrp", hfrp_part, set(HFRP))):
        pairs = re.findall(r"power-domain@([\da-f]+)\s*\{\s*reg = <(\d+)>", part)
        if any(int(u, 16) != int(r) for u, r in pairs): e.append(f"dtsi {label} unit-address != reg")
        regs = {int(r) for _, r in pairs}
        if not regs <= allowed: e.append(f"dtsi {label} references hole/unknown {sorted(regs-allowed)}")
        if regs != allowed: e.append(f"dtsi {label} children != direct table {sorted(allowed-regs)} missing")
    # serie lane23: 0127 cria o header, 0128 registra os 3 compatibles.
    # Divida registrada: binding da serie e mt6899-power.h (0064), o
    # in-tree (lane 09) usa mediatek,mt6899-power.h -- sem verbatim aqui.
    if not patch: e.append("patches 0127/0128 missing")
    else:
        for needle in ("From: ", "Date: ", "Subject: [PATCH]", "Signed-off-by:",
                       "create mode 100644 drivers/pmdomain/mediatek/mt6899-pm-domains.h",
                       '#include "mt6899-pm-domains.h"',
                       "&mt6899_scpsys_data", "&mt6899_hfrpsys_data", "&mt6899_hfrpsys_hwv_data",
                       *COMPAT):
            if needle not in patch: e.append(f"patch missing {needle!r}")
    return {"ok": not e, "errors": e, "spm": len(spm), "hfrp_direct": len(hfrp),
            "hfrp_holes": sorted(HFRP_HOLES), "hwv": len(hwv),
            "bp_ported": ported, "enable_allowed": enable,
            "authorizes_flip": False}

def proof_ok(m):
    if not isinstance(m, dict): return False
    need = {"bus_prot_steps": 62, "vcp_ready_proven": True, "clocks_proven": True,
            "hw_validated": True, "deivison_ok": True}
    return all(m.get(k) is v or (k == "bus_prot_steps" and m.get(k) == 62 and type(m.get(k)) is int)
               for k, v in need.items()) and set(m) == set(need) | {"source", "sha256"} \
        and isinstance(m.get("source"), str) and bool(m["source"]) \
        and bool(re.fullmatch(r"[0-9a-f]{64}", str(m.get("sha256", ""))))

if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    man = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 else None
    r = check(root, man); print(json.dumps(r, indent=1)); sys.exit(0 if r["ok"] else 1)
