#!/usr/bin/env python3
"""Lane 08 watchdog/RTC/suspend fail-closed (rodin MT6899, 7.3, HW=0).
Valida SO staging path-final + diff allowlist vs worktree (leitura).
Nunca abre /dev/watchdog, /dev/rtc, /sys/power; nunca arma/pet/rtcwake.
PASS = contrato fechado, nunca autorizacao. rc0 pass, rc1 violacao, rc2 uso/IO.
"""
import argparse, difflib, json, pathlib, re, sys
HERE = pathlib.Path(__file__).resolve().parent
DEF_WORKTREE = HERE.parents[1] / "orch4-power2"
CFG = "arch/arm64/configs/rodin_defconfig"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"

# Simbolos que DEVEM estar explicitamente "is not set" no path-final.
OFF = """MEDIATEK_WATCHDOG WATCHDOG XILINX_WATCHDOG XILINX_WINDOW_WATCHDOG
ARM_SP805_WATCHDOG ARM_SBSA_WATCHDOG DW_WATCHDOG ARM_SMC_WATCHDOG
WATCHDOG_NOWAYOUT WATCHDOG_HANDLE_BOOT_ENABLED
HIBERNATION SUSPEND PM_SLEEP PM_USERSPACE_AUTOSLEEP PM_WAKELOCKS
PM_DEBUG PM_ADVANCED_DEBUG SPMI_MTK_PMIF MFD_MT6397 MFD_MT6685
RTC_CLASS RTC_LIB_KUNIT_TEST RTC_DRV_MT6397 RTC_DRV_MT6685
RTC_HCTOSYS RTC_SYSTOHC""".split()
# Qualquer CONFIG_*WATCHDOG* / RTC_DRV_* ligado reprova (exceto WQ_WATCHDOG,
# workqueue hung-task, nao e o WDT de HW; registrado, nao confundir).
# Nos que devem estar disabled nas DUAS camadas (dtsi + board override).
NODES = ["watchdog", "spmi", "mt6685_mfd", "mt6685_rtc",
         "fg_init", "fg_soc", "ext_32k"]
FORBIDDEN_DT = ["wakeup-source", "timeout-sec", "nowayout",
                "wakealarm", "rtc-wakeup"]
ALLOWED_CFG_DELTA = set(OFF) | {"PM_WAKELOCKS_LIMIT", "PM_WAKELOCKS_GC"}


def parse_cfg(text):
    vals, dup = {}, []
    for ln in text.splitlines():
        if re.match(r"#?\s*CONFIG_[A-Z0-9_]+", ln) and not re.match(
                r'(CONFIG_[A-Z0-9_]+=(\S+|"[^"]*")'
                r"|# CONFIG_[A-Z0-9_]+ is not set)$", ln):
            dup.append(f"MALFORMADA:{ln.strip()}")
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.*)$", ln)
        n = re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", ln)
        sym = (m or n).group(1) if (m or n) else None
        if sym:
            if sym in vals:
                dup.append(sym)
            vals[sym] = m.group(2) if m else "n"
    return vals, dup


def strip_comments(t):
    return re.sub(r"//[^\n]*", "",
                  re.sub(r"/\*.*?\*/", "", t, flags=re.S))


def node_blocks(text, label):
    """Todos os blocos `label: ... {}` / overrides `&label {}`."""
    out = []
    for m in re.finditer(
            rf"(?:^|\s)(?:&{label}|{label}\s*:\s*[\w@-]+)\s*{{", text):
        i, depth = m.end(), 1
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append(text[m.start():i])
    return out


def node_block(text, label):
    blks = node_blocks(text, label)
    return blks[0] if blks else None


def check(root, worktree):
    errs = []
    try:
        cfg_t = (root / "path-final" / CFG).read_text()
        dtsi_t = (root / "path-final" / DTSI).read_text()
        rodin_t = (root / "path-final" / RODIN).read_text()
        contract = json.loads((root / "contract.json").read_text())
    except (OSError, ValueError) as e:
        return [f"IO:{e}"], 2
    cfg, dup = parse_cfg(cfg_t)
    if dup:
        errs.append(f"CFG_DUPLICADO:{dup}")
    for s in OFF:
        if cfg.get(s) != "n":
            errs.append(f"CFG_NAO_DESLIGADO:{s}={cfg.get(s)}")
    for s, v in cfg.items():
        if v in ("y", "m") and (s.startswith("RTC_DRV_") or
                                s.endswith("_WDT") or
                                ("WATCHDOG" in s and s != "WQ_WATCHDOG")):
            errs.append(f"CFG_DRIVER_LIGADO:{s}={v}")
    if "PM_WAKELOCKS_LIMIT" in cfg or "PM_WAKELOCKS_GC" in cfg:
        errs.append("CFG_WAKELOCKS_RESIDUO")
    if cfg.get("LOCALVERSION") != '"-rodin-7.3-nao-flashable"':
        errs.append("CFG_LOCALVERSION")

    dtsi, rodin = strip_comments(dtsi_t), strip_comments(rodin_t)
    for label in NODES:
        for name, text in (("dtsi", dtsi), ("rodin", rodin)):
            blks = node_blocks(text, label)
            if not blks:
                errs.append(f"DT_AUSENTE:{name}:{label}")
            for blk in blks:
                # Every block/override, any spacing: a later
                # &watchdog{status="okay";} merges over disabled.
                if not re.search(r'\bstatus\s*=\s*"disabled"\s*;', blk):
                    errs.append(f"DT_NAO_DISABLED:{name}:{label}")
                if re.search(r'\bstatus\s*=\s*"okay"\s*;', blk):
                    errs.append(f"DT_OKAY:{name}:{label}")
    for name, text in (("dtsi", dtsi), ("rodin", rodin)):
        for bad in ("/delete-property/", "/delete-node/"):
            if bad in text:
                errs.append(f"DT_DELETE:{name}:{bad}")
    # Identidade/reg/base/IRQ exatos (drift = reauditar, nao aceitar).
    for frag in ('compatible = "mediatek,mt6899-wdt"',
                 "reg = <0 0x1c00b000 0 0x100>",
                 'compatible = "mediatek,mt6685-rtc"', "base = <0x580>",
                 "interrupts = <0x9 0>"):
        if frag not in dtsi:
            errs.append(f"DT_IDENTIDADE:{frag}")
    for name, text in (("dtsi", dtsi), ("rodin", rodin)):
        for bad in FORBIDDEN_DT:
            if bad in text:
                errs.append(f"DT_PROIBIDO:{name}:{bad}")
    # Unico okay do board = uart0; dtsi sem nenhum okay.
    if re.search(r'\bstatus\s*=\s*"okay"\s*;', dtsi):
        errs.append("DT_DTSI_OKAY")
    if len(re.findall(r'\bstatus\s*=\s*"okay"\s*;', rodin)) != 1:
        errs.append(f"DT_RODIN_OKAY_COUNT:{rodin.count(chr(34)+'okay'+chr(34))}")
    uart = node_block(rodin, "uart0")
    if not uart or 'status = "okay"' not in uart:
        errs.append("DT_UART0_NAO_OKAY")
    # s2idle cpu-idle != suspend: residency UINT_MAX o mantem inselecionavel.
    s2 = node_block(dtsi, "s2idle")
    if not s2 or "min-residency-us = <4294967295>" not in s2 \
            or "arm,psci-suspend-param = <0x020180ff>" not in s2:
        errs.append("DT_S2IDLE_GUARDA")
    for name, text in (("dtsi", dtsi), ("rodin", rodin)):
        for blk in node_blocks(text, "s2idle"):
            for val in re.findall(r"min-residency-us\s*=\s*<(\d+)>", blk):
                if val != "4294967295":
                    errs.append(f"DT_S2IDLE_RESIDENCY:{name}:{val}")

    # Contrato: tipos estritos (bool nao e int, "false" nao e False).
    for k in ("flashable", "authorizes", "authorizes_flash",
              "authorizes_probe", "authorizes_write", "wdt_armado",
              "wdt_pet", "rtc_wake", "suspend_provado"):
        if contract.get(k) is not False:
            errs.append(f"CONTRATO:{k}")
    if type(contract.get("prova_hw")) is not int or contract["prova_hw"] != 0:
        errs.append("CONTRATO:prova_hw")
    for k in ("timeout_s", "pretimeout_s", "nowayout", "bootloader_handoff"):
        if contract.get(k) is not None:
            errs.append(f"CONTRATO_INVENTADO:{k}")
    if (contract.get("rotulo"), contract.get("kernel"), contract.get("soc"),
            contract.get("base_main")) != ("NAO-FLASHABLE", "7.3",
                                            "MT6899", "cce2bc1"):
        errs.append("CONTRATO_IDENTIDADE")
    for k, v in contract.items():
        if v is True and ("authoriz" in k or "flash" in k):
            errs.append(f"CONTRATO_TRUE:{k}")
    for a in ("armar-wdt", "pet-wdt", "rtcwake", "suspend", "flash"):
        if a not in contract.get("proibidas", []):
            errs.append(f"CONTRATO_PROIBIDA_AUSENTE:{a}")

    # Diff allowlist vs worktree: so delta config aprovado + linhas DT
    # status-disabled/override/comentario. Qualquer outro drift reprova.
    if worktree is not None:
        try:
            base_cfg, _ = parse_cfg((worktree / CFG).read_text())
            base_dtsi = (worktree / DTSI).read_text()
            base_rodin = (worktree / RODIN).read_text()
        except OSError as e:
            return errs + [f"IO_WORKTREE:{e}"], 2
        for s in sorted(set(base_cfg) | set(cfg)):
            if base_cfg.get(s) != cfg.get(s) and s not in ALLOWED_CFG_DELTA \
                    and not s.startswith("RTC_DRV_"):
                errs.append(f"DELTA_CFG_FORA_ALLOWLIST:{s}")
        for name, base, new in (("dtsi", base_dtsi, dtsi_t),
                                ("rodin", base_rodin, rodin_t)):
            for ln in difflib.unified_diff(base.splitlines(),
                                           new.splitlines(), lineterm=""):
                if ln.startswith(("---", "+++", "@@")):
                    continue
                if ln.startswith("-"):
                    errs.append(f"DELTA_DT_REMOCAO:{name}:{ln[1:].strip()}")
                elif ln.startswith("+"):
                    body = ln[1:].strip()
                    if not re.fullmatch(
                            r'(status = "disabled";|&(?:fg_init|fg_soc|'
                            r'ext_32k) \{|\};|/\*.*|\*.*|\*/|)', body):
                        errs.append(f"DELTA_DT_FORA_ALLOWLIST:{name}:{body}")
    return errs, (1 if errs else 0)


def audit(worktree):
    cfg, _ = parse_cfg((worktree / CFG).read_text())
    hot = [f"{s}={cfg[s]}" for s in OFF if cfg.get(s) in ("y", "m")]
    absent = [s for s in ("SUSPEND", "PM_SLEEP") if s not in cfg]
    print(f"AUDIT base cce2bc1: {len(hot)} simbolos perigosos ligados: "
          + ", ".join(hot))
    print(f"AUDIT ausentes no savedefconfig (default omitido != desligado): "
          + ", ".join(absent))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=pathlib.Path, default=HERE)
    ap.add_argument("--worktree", type=pathlib.Path, default=DEF_WORKTREE)
    ap.add_argument("--no-worktree", action="store_true")
    ap.add_argument("--audit", action="store_true")
    a = ap.parse_args(argv)
    if a.audit:
        return audit(a.worktree)
    errs, rc = check(a.root, None if a.no_worktree else a.worktree)
    if rc == 0:
        print("PASS watchdog-rtc-suspend: NO_GO mantido (WDT/RTC/SPMI "
              "disabled 2+ camadas, drivers fora, suspend bloqueado, "
              "sem wake inventado, HW=0, nada armado)")
    else:
        print("FAIL " + "; ".join(errs))
    return rc


if __name__ == "__main__":
    sys.exit(main())
