#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fonte unica power: rodin MT6899 Linux 7.3, NAO-FLASHABLE, HW=0.

O checker anterior (check-rodin-defconfig-power.py) rebaixava a WARN
toda divergencia fragmento-vs-defconfig fora da lista HARD_OFF e
ignorava simbolo power ausente no defconfig. Resultado medido na
base consolidada: PASS com governadores cpufreq de atuacao =y,
MTK_THERMAL/GENERIC_ADC_THERMAL=m e THERMAL_NETLINK divergente.
WARN nao e fonte unica: ordem de merge nao pode decidir atuacao.

Contrato desta lane (sem bypass, sem allowlist de prova):
  * Familia power = classificacao fechada abaixo. Simbolo power
    =y/=m fora do canonico e FAIL, inclusive membro novo
    (CHARGER_*/REGULATOR_*/MFD_* de amanha e atuacao ate prova).
  * Fragmento vs fragmento: conflito em qualquer simbolo = FAIL.
  * Fragmento vs defconfig em simbolo power: divergencia = FAIL;
    ausencia no defconfig = FAIL, exceto IMPLICIT_OK (default/
    select/depends de simbolo presente; savedefconfig omite e a
    omissao nao significa off -- listado, nunca silencioso).
  * seed-off.config vs defconfig em simbolo power: idem FAIL.
    Divergencia nao-power = WARN medido (outra lane, visivel).
  * Canonico = consenso dos fragmentos power + purge do defconfig.
    Governador devfreq performance/powersave sem device devfreq
    provado entra no canonico como off (mesma regra ja aplicada
    aos governadores cpufreq pelo fragmento cpufreq-cooling);
    passive fica (dirigido pelo pai, sem device nao atua).

Modos:
  check.py [--configs DIR]
      Auditoria da fonte unica: defconfig sozinho tem de carregar
      o canonico power inteiro. Na base atual FAILa com a lista
      medida -- e o relatorio, nao um bug do checker.
  check.py --effective --seed FILE [--configs DIR]
      defconfig + seed reconciliador (merge por ultimo, como
      merge_config.sh) tem de satisfazer o canonico, concordar
      com todos os fragmentos power e o seed tem de cobrir
      exatamente os desvios do defconfig: faltar = FAIL, sobrar
      (redundante ou nao-power) = FAIL. E o caminho de migracao:
      aplicar seed, regerar olddefconfig->savedefconfig na arvore
      pinada (deivihome), apagar seed+fragmentos power e voltar
      ao modo auditoria. Nunca editar savedefconfig na mao.
Exit 0 PASS, 1 FAIL, 2 uso/IO. Sem build, sem flash, so leitura.
"""
import argparse
import json
import pathlib
import re
import sys

# --- familias power (classificacao fechada) -------------------------
def family(sym):
    if sym in ("PM_OPP", "ACPI_CPPC_CPUFREQ") or \
            sym.startswith(("CPU_FREQ", "CPUFREQ_")) or \
            sym.endswith("_CPUFREQ") or sym.endswith("_CPUFREQ_HW"):
        return "cpufreq"
    if "DEVFREQ" in sym:
        return "devfreq"
    if sym.startswith("THERMAL") or sym.endswith("_THERMAL") or \
            "LVTS" in sym:
        return "thermal"
    if sym.startswith(("CHARGER_", "BATTERY_")) or \
            sym in ("POWER_SUPPLY", "TYPEC_MT6360"):
        return "charger-battery"
    if sym.startswith(("REGULATOR_", "MFD_", "SPMI")) or sym in (
            "MTK_PMIC_WRAP", "KEYBOARD_MTK_PMIC", "RTC_DRV_MT6397",
            "MTK_SVS"):
        return "regulator-pmic"
    if sym == "PM" or sym.startswith(("PM_", "CPU_IDLE")) or sym in (
            "SUSPEND", "HIBERNATION", "ENERGY_MODEL",
            "ARM_PSCI_CPUIDLE", "IDLE_INJECT"):
        return "pm-suspend"
    if sym == "MAILBOX" or sym.endswith(("_MBOX", "_MHU")) or \
            sym == "MTK_ADSP_IPC":
        return "mailbox-remoteproc"
    if sym.startswith(("REMOTEPROC", "RPMSG_", "MTK_SCP")) or \
            sym == "CROS_EC_RPMSG" or \
            sym.endswith("_POWER_DOMAIN") or sym in (
            "PM_GENERIC_DOMAINS", "MTK_SCPSYS_PM_DOMAINS"):
        return "pmdomain-scp"
    if sym.startswith(("POWERCAP", "DTPM", "POWER_RESET_")) or \
            sym == "WATCHDOG" or sym.endswith("_WATCHDOG") or \
            sym.startswith("WATCHDOG_"):
        return "powercap-reset-watchdog"
    if sym.startswith(("ARM_SCMI", "ARM_SCPI")) or sym in (
            "COMMON_CLK_SCMI", "COMMON_CLK_SCPI"):
        return "firmware-power"
    return None

# --- canonico: consenso fragmentos power + purge defconfig ----------
ON = {  # passivo/infra, sem atuacao com nos disabled (HW=0)
    "CPU_FREQ": "y", "CPU_FREQ_GOV_SCHEDUTIL": "y",
    "CPU_FREQ_STAT": "y", "PM_OPP": "y",
    "ARM_MEDIATEK_CPUFREQ_HW": "m",  # local: modulo, nunca =y
    # PM_DEVFREQ=y + SIMPLE_ONDEMAND=m: select invisivel de
    # DRM_LIMA/PANFROST/PANTHOR=m; pin explicito, GPU disabled.
    "PM_DEVFREQ": "y", "DEVFREQ_GOV_SIMPLE_ONDEMAND": "m",
    "DEVFREQ_GOV_PASSIVE": "y", "PM_DEVFREQ_EVENT": "y",
    "THERMAL": "y", "THERMAL_OF": "y",
    "THERMAL_GOV_STEP_WISE": "y", "THERMAL_NETLINK": "y",
    "MFD_MT6375_RODIN": "m",  # esqueleto fail-closed, probe -ENODEV
    "POWER_SUPPLY": "y", "BATTERY_BQ27XXX": "m",
    "BATTERY_BQ27XXX_I2C": "m",  # gauge read-only, par inseparavel
    "PM": "y", "PM_GENERIC_DOMAINS": "y",
    "MTK_SCPSYS_PM_DOMAINS": "y", "MTK_SCP_MT6899": "n",
    "ENERGY_MODEL": "y",  # vazio sem OPP; power_allocator off
    "CPU_IDLE_GOV_MENU": "n", "CPU_IDLE_GOV_TEO": "n",
    "ARM_PSCI_CPUIDLE": "n", "WQ_WATCHDOG": "y",
    "MAILBOX": "y",  # select MTK_CMDQ=m (display), nos disabled
}
OFF = frozenset("""
CPU_FREQ_GOV_USERSPACE CPU_FREQ_GOV_CONSERVATIVE CPU_FREQ_GOV_ONDEMAND
CPU_FREQ_GOV_POWERSAVE CPUFREQ_DT CPUFREQ_DT_PLATDEV
ARM_MEDIATEK_CPUFREQ ARM_SCPI_CPUFREQ ARM_SCMI_CPUFREQ
ACPI_CPPC_CPUFREQ ARM_MEDIATEK_CCI_DEVFREQ DEVFREQ_THERMAL
DEVFREQ_GOV_USERSPACE DEVFREQ_GOV_PERFORMANCE DEVFREQ_GOV_POWERSAVE
CPU_THERMAL CPU_IDLE_THERMAL THERMAL_EMULATION THERMAL_GOV_USER_SPACE
THERMAL_GOV_BANG_BANG THERMAL_GOV_POWER_ALLOCATOR THERMAL_STATISTICS
MTK_THERMAL GENERIC_ADC_THERMAL MTK_MT6899_LVTS_THERMAL MTK_LVTS_THERMAL
THERMAL_GOV_FAIR_SHARE
BATTERY_SBS BATTERY_MAX17042 TYPEC_MT6360
SPMI SPMI_MTK_PMIF MTK_PMIC_WRAP KEYBOARD_MTK_PMIC RTC_DRV_MT6397
MTK_SVS PM_SLEEP PM_USERSPACE_AUTOSLEEP PM_WAKELOCKS PM_DEBUG
PM_ADVANCED_DEBUG SUSPEND HIBERNATION IDLE_INJECT
REMOTEPROC REMOTEPROC_CDEV RPMSG_CHAR RPMSG_CTRL
ARM_MHU PLATFORM_MHU MTK_ADSP_MBOX MTK_ADSP_IPC
RPMSG_QCOM_GLINK_RPM RPMSG_VIRTIO MTK_SCP
RPMSG_QCOM_GLINK_RPM RPMSG_VIRTIO CROS_EC_RPMSG MTK_SCP
ARM_SCMI_POWER_DOMAIN ARM_SCPI_POWER_DOMAIN
POWERCAP DTPM DTPM_CPU DTPM_DEVFREQ
WATCHDOG MEDIATEK_WATCHDOG WATCHDOG_NOWAYOUT
WATCHDOG_HANDLE_BOOT_ENABLED
ARM_SCMI_PROTOCOL ARM_SCMI_TRANSPORT_VIRTIO ARM_SCPI_PROTOCOL
COMMON_CLK_SCMI COMMON_CLK_SCPI
""".split())
# Familias inteiras off: membro novo =y/=m e FAIL mesmo sem estar
# nomeado em OFF (a lista acima e a trilha explicita conhecida).
OFF_PREFIXES = ("CHARGER_", "REGULATOR_", "MFD_", "POWER_RESET_")
CANON = {**ON, **{s: "n" for s in OFF}}
# Ausencia legitima no savedefconfig (default/select/depends de
# simbolo presente). Fragmento pode afirmar; defconfig omitir nao
# e divergencia, mas entra no relatorio como implicito.
IMPLICIT_OK = frozenset("""
PM PM_GENERIC_DOMAINS THERMAL THERMAL_OF THERMAL_GOV_STEP_WISE
POWER_SUPPLY
""".split())
SEED_NAME = "rodin-73-power-fonte-unica.config"

SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def parse(text, label, errors):
    cfg = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or (line.startswith("#") and not OFF_RE.match(line)):
            continue
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            errors.append(f"{label}:{lineno}: malformed {line!r}")
            continue
        sym = m.group(1)
        val = m.group(2).strip() if SET_RE.match(line) else "n"
        if sym in cfg:
            errors.append(f"{label}:{lineno}: duplicate CONFIG_{sym}")
        if val not in ("y", "m", "n") and not re.fullmatch(
                r'"[^"]*"|-?[0-9]+|0x[0-9a-fA-F]+', val):
            errors.append(f"{label}:{lineno}: bad value "
                          f"CONFIG_{sym}={val!r}")
        cfg[sym] = val
    return cfg


def check_canon(cfg, label, errors, implicit_ok):
    """Canonico completo + nenhum power on fora dele."""
    for sym, want in sorted(CANON.items()):
        got = cfg.get(sym)
        if got == want:
            continue
        if got is None and implicit_ok and sym in IMPLICIT_OK:
            continue
        errors.append(f"{label}: CONFIG_{sym}="
                      f"{got if got is not None else 'ABSENT'} "
                      f"want ={want} [{family(sym)}]")
    for sym, val in sorted(cfg.items()):
        if val not in ("y", "m") or family(sym) is None:
            continue
        if sym.startswith(OFF_PREFIXES) and sym != "MFD_MT6375_RODIN":
            errors.append(f"{label}: CONFIG_{sym}={val} familia "
                          f"purgada [{family(sym)}] sem provider")
        elif sym not in CANON:
            errors.append(f"{label}: CONFIG_{sym}={val} power fora "
                          f"do canonico [{family(sym)}] (membro novo "
                          "e atuacao ate prova, HW=0)")
    core = cfg.get("BATTERY_BQ27XXX")
    i2c = cfg.get("BATTERY_BQ27XXX_I2C")
    if (core, i2c) != ("m", "m"):
        errors.append(f"{label}: gauge BQ27XXX={core}+_I2C={i2c} "
                      "want =m+=m (par inseparavel)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = pathlib.Path(__file__).resolve().parent.parent
    ap.add_argument("--configs", type=pathlib.Path,
                    default=root / "arch/arm64/configs")
    ap.add_argument("--effective", action="store_true",
                    help="defconfig+seed reconciliador")
    ap.add_argument("--seed", type=pathlib.Path,
                    help="seed fonte-unica (obrigatorio c/ --effective)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.effective and a.seed is None:
        a.seed = a.configs / SEED_NAME
    if not a.configs.is_dir():
        print(f"FAIL: configs dir missing: {a.configs}",
              file=sys.stderr)
        return 2
    errors, warnings, implicit = [], [], []

    def load(path):
        try:
            return parse(path.read_text(), path.name, errors)
        except OSError as exc:
            print(f"FAIL: cannot read {path}: {exc}", file=sys.stderr)
            raise SystemExit(2)

    defconfig_p = a.configs / "rodin_defconfig"
    if not defconfig_p.is_file():
        print("FAIL: rodin_defconfig missing", file=sys.stderr)
        return 2
    if "NAO-FLASHABLE" not in defconfig_p.read_text():
        errors.append("rodin_defconfig: header NAO-FLASHABLE ausente")
    defconfig = load(defconfig_p)
    frags = {}
    for p in sorted(a.configs.glob("*.config")):
        if p.name in ("seed-off.config", SEED_NAME):
            continue
        frags[p.name] = load(p)
        if not frags[p.name]:
            warnings.append(f"{p.name}: fragmento vazio (0 simbolos, "
                            "fonte morta no merge)")
    if not frags:
        errors.append("fragments: nenhum *.config (fail-closed)")

    # fragmento vs fragmento: merge order nunca decide
    seen = {}
    for name, fcfg in frags.items():
        for sym, val in sorted(fcfg.items()):
            if sym in seen and seen[sym][1] != val:
                errors.append(f"fragments: CONFIG_{sym}="
                              f"{seen[sym][1]} em {seen[sym][0]} vs "
                              f"={val} em {name}")
            seen.setdefault(sym, (name, val))

    # base de comparacao: defconfig (auditoria) ou efetivo (seed)
    base, base_label = defconfig, "rodin_defconfig"
    if a.effective:
        if not a.seed.is_file():
            print(f"FAIL: seed missing: {a.seed}", file=sys.stderr)
            return 2
        seed = load(a.seed)
        for sym, val in sorted(seed.items()):
            if family(sym) is None:
                errors.append(f"seed: CONFIG_{sym} nao-power "
                              "(seed so reconcilia power)")
            elif CANON.get(sym) != val:
                errors.append(f"seed: CONFIG_{sym}={val} != canonico "
                              f"={CANON.get(sym)}")
        want_seed = {s for s, w in CANON.items()
                     if defconfig.get(s) != w}
        for sym in sorted(want_seed - set(seed)):
            errors.append(f"seed: falta CONFIG_{sym} "
                          f"(defconfig={defconfig.get(sym, 'ABSENT')} "
                          f"canonico={CANON[sym]})")
        for sym in sorted(set(seed) - want_seed):
            errors.append(f"seed: CONFIG_{sym} redundante "
                          "(defconfig ja esta no canonico; seed "
                          "minimo ou vira segunda fonte)")
        base = {**defconfig, **seed}
        base_label = "efetivo(defconfig+seed)"
    check_canon(base, base_label, errors, implicit_ok=not a.effective)

    # fragmento vs base
    for name, fcfg in frags.items():
        for sym, val in sorted(fcfg.items()):
            got = base.get(sym)
            if got == val:
                continue
            if family(sym) is not None:
                if got is None and not a.effective and \
                        sym in IMPLICIT_OK:
                    implicit.append(f"{name}: CONFIG_{sym}={val} "
                                    "implicito no defconfig "
                                    "(default/select)")
                else:
                    errors.append(
                        f"{name}: CONFIG_{sym}={val} vs {base_label} "
                        f"={got if got is not None else 'ABSENT'} "
                        f"[{family(sym)}] divergencia power")
            elif got is not None:
                # Ausente nao-power = omissao normal do
                # savedefconfig (outra lane); valor-vs-valor fica.
                warnings.append(f"{name}: CONFIG_{sym}={val} vs "
                                f"{base_label}={got} [nao-power]")

    # seed-off vs defconfig (sempre contra o defconfig cru)
    seed_off_p = a.configs / "seed-off.config"
    if seed_off_p.is_file():
        seed_off = load(seed_off_p)
        for sym, val in sorted(seed_off.items()):
            got = defconfig.get(sym)
            if got == val:
                continue
            msg = (f"seed-off: CONFIG_{sym}={val} vs rodin_defconfig "
                   f"={got if got is not None else 'ABSENT'}")
            if family(sym) is not None:
                errors.append(msg + f" [{family(sym)}] divergencia "
                                    "power")
            else:
                warnings.append(msg + " [nao-power]")
        for sym in sorted(set(defconfig) - set(seed_off)):
            if family(sym) is not None:
                errors.append(f"seed-off: CONFIG_{sym} ausente "
                              f"[{family(sym)}]")
    else:
        warnings.append("seed-off.config ausente")

    if a.json:
        print(json.dumps({"errors": errors, "warnings": warnings,
                          "implicit": implicit,
                          "canon": len(CANON),
                          "fragments": len(frags)}, indent=1,
                         ensure_ascii=False))
    else:
        for w in warnings:
            print(f"WARN: {w}")
        for i in implicit:
            print(f"IMPLICIT: {i}")
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
    if errors:
        if a.json:
            return 1
        print(f"FAIL: fonte-unica power {len(errors)} erro(s), "
              f"{len(warnings)} warn(s), {len(implicit)} implicito(s)"
              f" [{base_label}]")
        return 1
    if a.json:
        return 0
    print(f"PASS: fonte-unica power canonico {len(CANON)} simbolos, "
          f"{len(frags)} fragmentos, {len(warnings)} warn(s) "
          f"nao-power [{base_label}] NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
