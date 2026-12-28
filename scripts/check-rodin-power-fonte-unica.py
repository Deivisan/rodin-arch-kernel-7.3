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
      pinada (local build machine), apagar seed+fragmentos power e voltar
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
    if sym == "PM" or sym.startswith(
            ("PM_", "CPU_IDLE", "DT_IDLE_")) or sym in (
            "SUSPEND", "HIBERNATION", "ENERGY_MODEL",
            "ARM_PSCI_CPUIDLE", "ARM_PSCI_CPUIDLE_DOMAIN",
            "HALTPOLL_CPUIDLE", "IDLE_INJECT"):
        return "pm-suspend"
    if sym == "MAILBOX" or sym.endswith(("_MBOX", "_MHU")) or \
            sym == "MTK_ADSP_IPC":
        return "mailbox-remoteproc"
    if sym == "RPMSG" or sym.startswith(("REMOTEPROC", "RPMSG_", "MTK_SCP")) or \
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
    if sym.startswith("RTC_") and sym not in (
            "RTC_LIB", "RTC_MC146818_LIB"):
        return "rtc"
    return None

# --- canonico: consenso fragmentos power + purge defconfig ----------
ON = {  # passivo/infra, sem atuacao com nos disabled (HW=0)
    "CPU_FREQ": "y", "CPU_FREQ_GOV_SCHEDUTIL": "y",
    "CPU_FREQ_STAT": "y", "PM_OPP": "y",
    "CPU_FREQ_DEFAULT_GOV_SCHEDUTIL": "y",  # lane1901
    "CPU_FREQ_GOV_PERFORMANCE": "y", "CPU_FREQ_GOV_ATTR_SET": "y",
    "THERMAL_DEFAULT_GOV_STEP_WISE": "y",  # lane1900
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
    "MTK_SCPSYS_PM_DOMAINS": "n", "MTK_SCP_MT6899": "n",
    "ENERGY_MODEL": "y",  # vazio sem OPP; power_allocator off
    "CPU_IDLE_GOV_MENU": "n", "CPU_IDLE_GOV_TEO": "n",
    "ARM_PSCI_CPUIDLE": "n", "WQ_WATCHDOG": "y",
    "MAILBOX": "y",  # core GPUEB; CMDQ/GCE off, nos gce disabled
}
# MFD estrangeiro residual (lane1914): conjunto exato dos 3 espelhos
# (defconfig/seed-off/failclosed). Pin =n fora daqui tambem e FAIL:
# sem canon, apagar o pin de um espelho ou somar pin novo nos 3
# passava (OFF_PREFIXES so reprova =y/=m). MFD_MT6375_RODIN=m e o
# unico MFD vivo (ON acima, esqueleto fail-closed).
# noite-2242 lane04: MFD_MT6363_RODIN entra no canon como off
# (esqueleto SPMI -ENODEV, simbolo nunca =y/=m sem HW).
MFD_OFF = frozenset("""
MFD_ACT8945A MFD_ADP5585 MFD_AXP20X_I2C MFD_BD9571MWV MFD_DA9062
MFD_HI6421_PMIC MFD_MAX77620 MFD_MAX77759 MFD_MT6360 MFD_MT6397
MFD_MT6685 MFD_QCOM_PM8008 MFD_RK8XX_I2C MFD_RK8XX_SPI
MFD_ROHM_BD718XX MFD_SEC_I2C MFD_TI_LP873X MFD_TPS65219
MFD_TPS6594_I2C MFD_WCD934X MFD_MT6363 MFD_MT6363_RODIN
""".split())
OFF = MFD_OFF | frozenset("""
CPU_FREQ_GOV_USERSPACE CPU_FREQ_GOV_CONSERVATIVE CPU_FREQ_GOV_ONDEMAND
CPU_FREQ_GOV_POWERSAVE CPUFREQ_DT CPUFREQ_DT_PLATDEV
ARM_MEDIATEK_CPUFREQ ARM_SCPI_CPUFREQ ARM_SCMI_CPUFREQ
ACPI_CPPC_CPUFREQ ARM_MEDIATEK_CCI_DEVFREQ DEVFREQ_THERMAL
DEVFREQ_GOV_USERSPACE DEVFREQ_GOV_PERFORMANCE DEVFREQ_GOV_POWERSAVE
ARM_EXYNOS_BUS_DEVFREQ ARM_HISI_UNCORE_DEVFREQ ARM_IMX_BUS_DEVFREQ ARM_IMX8M_DDRC_DEVFREQ ARM_TEGRA_DEVFREQ
ARM_RK3399_DMC_DEVFREQ ARM_SUN8I_A33_MBUS_DEVFREQ DEVFREQ_EVENT_EXYNOS_NOCP DEVFREQ_EVENT_EXYNOS_PPMU DEVFREQ_EVENT_ROCKCHIP_DFI
CPU_THERMAL CPU_IDLE CPU_IDLE_THERMAL THERMAL_EMULATION THERMAL_GOV_USER_SPACE
THERMAL_GOV_BANG_BANG THERMAL_GOV_POWER_ALLOCATOR THERMAL_STATISTICS
MTK_THERMAL GENERIC_ADC_THERMAL MTK_MT6899_LVTS_THERMAL MTK_LVTS_THERMAL
THERMAL_GOV_FAIR_SHARE
BATTERY_SBS BATTERY_MAX17042 BATTERY_MAX17040 BATTERY_BQ27XXX_HDQ
BATTERY_CW2015 BATTERY_DS2780 TYPEC_MT6360
CHARGER_MANAGER BATTERY_MT6899_CHARGER
SPMI SPMI_MTK_PMIF MTK_PMIC_WRAP KEYBOARD_MTK_PMIC RTC_DRV_MT6397
MTK_SVS PM_SLEEP PM_USERSPACE_AUTOSLEEP PM_WAKELOCKS PM_DEBUG
RTC_CLASS RTC_DRV_MT6685 RTC_HCTOSYS RTC_SYSTOHC RTC_LIB_KUNIT_TEST
PM_ADVANCED_DEBUG SUSPEND HIBERNATION IDLE_INJECT
RPMSG RPMSG_QCOM_GLINK
REMOTEPROC REMOTEPROC_CDEV RPMSG_CHAR RPMSG_CTRL
ARM_MHU PLATFORM_MHU MTK_ADSP_MBOX MTK_ADSP_IPC
RPMSG_QCOM_GLINK_RPM RPMSG_VIRTIO MTK_SCP
RPMSG_QCOM_GLINK_RPM RPMSG_VIRTIO CROS_EC_RPMSG MTK_SCP
ARM_SCMI_POWER_DOMAIN ARM_SCPI_POWER_DOMAIN
POWERCAP DTPM DTPM_CPU DTPM_DEVFREQ
WATCHDOG MEDIATEK_WATCHDOG WATCHDOG_NOWAYOUT
WATCHDOG_HANDLE_BOOT_ENABLED
ARM_SBSA_WATCHDOG ARM_SMC_WATCHDOG ARM_SP805_WATCHDOG DW_WATCHDOG
XILINX_WATCHDOG XILINX_WINDOW_WATCHDOG
ARM_SCMI_PROTOCOL ARM_SCMI_TRANSPORT_VIRTIO ARM_SCPI_PROTOCOL
COMMON_CLK_SCMI COMMON_CLK_SCPI
CPU_FREQ_DEFAULT_GOV_PERFORMANCE CPU_FREQ_DEFAULT_GOV_POWERSAVE
CPU_FREQ_DEFAULT_GOV_USERSPACE CPU_FREQ_DEFAULT_GOV_ONDEMAND
CPU_FREQ_DEFAULT_GOV_CONSERVATIVE CPU_FREQ_GOV_COMMON
THERMAL_DEFAULT_GOV_FAIR_SHARE THERMAL_DEFAULT_GOV_USER_SPACE
THERMAL_DEFAULT_GOV_POWER_ALLOCATOR THERMAL_DEFAULT_GOV_BANG_BANG
""".split())
# Familias inteiras off: membro novo =y/=m e FAIL mesmo sem estar
# nomeado em OFF (a lista acima e a trilha explicita conhecida).
OFF_PREFIXES = ("CHARGER_", "REGULATOR_", "MFD_", "POWER_RESET_")
# Lane1902: pins REGULATOR_* estrangeiros explicitos off. O purge
# ja vivia identico nos 3 espelhos (rodin_defconfig, seed-off e
# power-failclosed), mas fora do canon: apagar pin de um espelho
# (ou dos tres) e pin novo =n nos tres passavam, pois OFF_PREFIXES
# so reprova =y/=m. Conjunto exato pinado; core REGULATOR segue
# ausente e MFD_MT6375_RODIN=m segue no ON, intocado.
REGULATOR_OFF = frozenset("""
REGULATOR_AXP20X REGULATOR_BD718XX REGULATOR_BD9571MWV
REGULATOR_CROS_EC REGULATOR_DA9211 REGULATOR_FAN53555
REGULATOR_FIXED_VOLTAGE REGULATOR_GPIO REGULATOR_HI6421V530
REGULATOR_LP873X REGULATOR_MAX20411 REGULATOR_MAX77620
REGULATOR_MAX8973 REGULATOR_MP8859 REGULATOR_MT6315
REGULATOR_MT6357 REGULATOR_MT6358 REGULATOR_MT6359
REGULATOR_MT6360 REGULATOR_MT6397 REGULATOR_PCA9450
REGULATOR_PF8X00 REGULATOR_PFUZE100 REGULATOR_PWM
REGULATOR_QCOM_PM8008 REGULATOR_QCOM_SPMI
REGULATOR_QCOM_USB_VBUS REGULATOR_RAA215300 REGULATOR_RK808
REGULATOR_S2MPS11 REGULATOR_TPS65132 REGULATOR_TPS65219
REGULATOR_VCTRL REGULATOR_MT6363
""".split())
CANON = {**ON, **{s: "n" for s in OFF | REGULATOR_OFF}}


def check_regulator_mirrors(mirrors, errors):
    """3 espelhos == REGULATOR_OFF exato, todos =n (lane1902)."""
    for label, cfg in mirrors.items():
        if cfg is None:
            errors.append(f"{label}: espelho REGULATOR_* ausente")
            continue
        got = {s: v for s, v in cfg.items()
               if s.startswith("REGULATOR_")}
        for sym in sorted(REGULATOR_OFF - set(got)):
            errors.append(f"{label}: CONFIG_{sym} ausente, pin "
                          "estrangeiro sem espelho (lane1902)")
        for sym in sorted(set(got) - REGULATOR_OFF):
            errors.append(f"{label}: CONFIG_{sym}={got[sym]} fora "
                          "do canon REGULATOR_OFF (lane1902)")
        for sym, val in sorted(got.items()):
            if val != "n":
                errors.append(f"{label}: CONFIG_{sym}={val} "
                              "estrangeiro ligado (HW=0)")
# Lane1921: conjunto cpuidle exato (contexto lane1793, sem flip:
# GOV/PSCI seguem canon ON ate decisao HW do Deivison). Pin
# CPU_IDLE_*/DT_IDLE_*/PSCI/HALTPOLL fora do conjunto, com qualquer
# valor, passava nos tres espelhos se consistente (=n nos tres
# arquivos): decisao sem espelho no canon e FAIL. Ausencia de
# estrangeiro nao afirma valor efetivo (select/default Kconfig).
CPUIDLE_ON = frozenset()  # canon l1933: cpuidle OFF (122)
CPUIDLE_OFF = frozenset({"CPU_IDLE", "CPU_IDLE_GOV_MENU", "CPU_IDLE_GOV_TEO", "ARM_PSCI_CPUIDLE", "CPU_IDLE_THERMAL", "IDLE_INJECT"})
FAILCLOSED_NAME = "rodin-73-power-failclosed.config"


def is_cpuidle(sym):
    return sym == "CPU_IDLE" or sym.startswith(
        ("CPU_IDLE_", "DT_IDLE_")) or sym in (
        "ARM_PSCI_CPUIDLE", "ARM_PSCI_CPUIDLE_DOMAIN",
        "HALTPOLL_CPUIDLE", "IDLE_INJECT")


def check_cpuidle_exact(cfg, label, errors, require_on,
                        require_off):
    for sym, val in sorted(cfg.items()):
        if is_cpuidle(sym) and sym not in CPUIDLE_ON | CPUIDLE_OFF:
            errors.append(f"{label}: CONFIG_{sym}={val} cpuidle "
                          "estrangeiro sem espelho no canon "
                          "(lane1921, HW=0)")
    for sym in sorted(CPUIDLE_ON):
        if (require_on or sym in cfg) and cfg.get(sym) != "y":
            errors.append(f"{label}: CONFIG_{sym}="
                          f"{cfg.get(sym, 'ABSENT')} want =y "
                          "[cpuidle canon lane1921]")
    for sym in sorted(CPUIDLE_OFF):
        if (require_off or sym in cfg) and cfg.get(sym) != "n":
            errors.append(f"{label}: CONFIG_{sym}="
                          f"{cfg.get(sym, 'ABSENT')} want =n "
                          "[cpuidle canon lane1921]")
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
        # Lane1911: WATCHDOG_* numerico (OPEN_TIMEOUT=30) escapava
        # do filtro =y/=m; pin orfao sob WATCHDOG=n e FAIL.
        if sym.startswith("WATCHDOG_") and val not in ("n", "y", "m"):
            errors.append(f"{label}: CONFIG_{sym}={val} watchdog "
                          "option set, WATCHDOG off (HW=0)")
        if sym.startswith("MFD_") and sym not in MFD_OFF and \
                sym != "MFD_MT6375_RODIN" and \
                sym != "MFD_MT6375_RODIN":
            errors.append(f"{label}: CONFIG_{sym}={val} MFD fora do "
                          "canon exato lane1914 (pin novo entra no "
                          "canon e nos 3 espelhos, ou nao entra)")
        if val not in ("y", "m") or family(sym) is None:
            continue
        if sym.startswith(OFF_PREFIXES) and sym != "MFD_MT6375_RODIN":
            errors.append(f"{label}: CONFIG_{sym}={val} familia "
                          f"purgada [{family(sym)}] sem provider")
        elif sym not in CANON:
            errors.append(f"{label}: CONFIG_{sym}={val} power fora "
                          f"do canonico [{family(sym)}] (membro novo "
                          "e atuacao ate prova, HW=0)")
    check_cpuidle_exact(cfg, label, errors, require_on=True,
                        require_off=True)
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

    # lane1914: espelho failclosed tem de carregar o conjunto MFD_OFF
    # inteiro (pin ausente nao era comparado: MFD_MT6685 faltava na
    # base 7f75f7fa e passava) e nenhum fragmento soma MFD fora do
    # canon, nem =n.
    for name, fcfg in frags.items():
        for sym, val in sorted(fcfg.items()):
            if sym.startswith("MFD_") and sym not in MFD_OFF and \
                sym != "MFD_MT6375_RODIN" and \
                    sym != "MFD_MT6375_RODIN":
                errors.append(f"{name}: CONFIG_{sym}={val} MFD fora "
                              "do canon exato lane1914")
    fc = frags.get("rodin-73-power-failclosed.config")
    if fc is None:
        errors.append("rodin-73-power-failclosed.config ausente "
                      "(espelho MFD lane1914)")
    else:
        got_mfd = {s for s in fc if s.startswith("MFD_")}
        for sym in sorted(MFD_OFF - got_mfd):
            errors.append(f"failclosed: CONFIG_{sym} ausente "
                          "(pin MFD sem espelho, lane1914)")
        for sym in sorted(got_mfd - MFD_OFF - {"MFD_MT6375_RODIN"}):
            errors.append(f"failclosed: CONFIG_{sym} fora do "
                          "conjunto MFD_OFF lane1914")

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
            # l1933: seed e espelho completo pos-122; redundante
            # igual ao canonico ok, divergente e segunda fonte.
            if sym in CANON and seed[sym] != CANON[sym]:
                errors.append(f"seed: CONFIG_{sym}={seed[sym]} "
                              f"diverge do canonico={CANON[sym]}")
        base = {**defconfig, **seed}
        base_label = "efetivo(defconfig+seed)"
    check_canon(base, base_label, errors, implicit_ok=not a.effective)

    # fragmento vs base
    for name, fcfg in frags.items():
        # Lane1921: fragmento failclosed e rede merge-last, tem de
        # espelhar os pins cpuidle off; ausencia passava nos tres.
        check_cpuidle_exact(
            fcfg, name, errors, require_on=False,
            require_off=(name == FAILCLOSED_NAME))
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
        check_cpuidle_exact(seed_off, "seed-off", errors,
                            require_on=True, require_off=True)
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

    # Lane1902: conjunto REGULATOR_* identico nos 3 espelhos e
    # nenhum outro fragmento pode pinar regulator fora do canon.
    check_regulator_mirrors({
        "rodin_defconfig": defconfig,
        "seed-off.config": seed_off if seed_off_p.is_file() else None,
        "rodin-73-power-failclosed.config":
            frags.get("rodin-73-power-failclosed.config"),
    }, errors)
    for name, fcfg in frags.items():
        for sym in sorted(s for s in fcfg
                          if s.startswith("REGULATOR_")):
            if sym not in REGULATOR_OFF:
                errors.append(f"{name}: CONFIG_{sym} fora do "
                              "canon REGULATOR_OFF (lane1902)")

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
