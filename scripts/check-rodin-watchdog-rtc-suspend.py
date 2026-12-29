#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: watchdog/RTC/suspend/cpuidle-PSCI rodin (MT6899) 7.3.

NAO-FLASHABLE, HW=0. Valida fonte real (DTS + defconfig + fragmento),
nunca manifesto. Enquanto nao houver provider portado+medido e OK
explicito do Deivison para HW, tudo abaixo e FAIL duro, sem flag de
bypass: watchdog armado/pet/timeout/nowayout, RTC com probe/alarme/
wakealarm, wakeup-source, suspend/hibernacao/autosleep ligados e
cpuidle PSCI: SUSPEND off nao basta, ARM_PSCI_CPUIDLE emitiria
CPU_SUSPEND com psci-suspend-param vendor (ate s2idle) sem prova HW.

Uso: check-rodin-watchdog-rtc-suspend.py [--root DIR]
Exit 0=PASS, 1=FAIL, 2=uso/IO. Nao toca HW, nao arma nada.
"""
import argparse
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
BOARD = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAGMENT = "arch/arm64/configs/rodin-73-power-failclosed.config"
# Fragmento watchdog MT6899 (issue #42): este checker e o dono;
# sem esta citacao em codigo ele era orfao no inventario lane45.
WATCHDOG_FRAGMENT = \
    "arch/arm64/configs/rodin-73-watchdog-mt6899.config"
WATCHDOG_PINS = ("WATCHDOG", "MEDIATEK_WATCHDOG",
                 "WATCHDOG_NOWAYOUT",
                 "WATCHDOG_HANDLE_BOOT_ENABLED",
                 "WDT_MT6899_RODIN")
CONFIGS_DIR = "arch/arm64/configs"
DTS_DIR = "arch/arm64/boot/dts/mediatek"

# Nos que tem de estar explicitamente disabled nos DOIS arquivos
# (descricao no .dtsi e override na board): flip num so nao basta.
LABELS = ("watchdog", "spmi", "mt6685_mfd", "mt6685_rtc",
          "fg_init", "fg_soc", "ext_32k")
# Nome@unit de cada label: dtc funde redefinicao por path
# (/ { soc { watchdog@1c00b000 { timeout-sec = <1>; }; }; };)
# no mesmo no, sem &label nenhum -- varrer so overrides &label
# deixava prop armadora entrar pela redefinicao (caca5-03).
NODE_NAMES = {
    "watchdog": "watchdog@1c00b000",
    "spmi": "spmi@1cc04000",
    "mt6685_mfd": "mt6685@9",
    "mt6685_rtc": "rtc",
    "fg_init": "fg-init@0",
    "fg_soc": "fg-soc@1",
    "ext_32k": "ext-32k@2",
}
# Propriedades que armam/atiravam HW: proibidas nos nos acima.
ARMING_PROPS = ("timeout-sec", "pretimeout-sec", "nowayout",
                "wakeup-source", "wakealarm", "regulator-always-on")
# OF: status "ok" habilita igual a "okay" (of_device_is_available
# aceita os dois). Barrar so "okay" deixava um 2o override
# &watchdog { status = "ok"; } na board/fragmento passar com
# 0 erros e habilitar o no na arvore efetiva (HW=0).
STATUS_ENABLED = r'status\s*=\s*"(?:okay|ok)"'
# Simbolos explicitamente "is not set" no defconfig E no fragmento
# (fragmento mergeado por ultimo e a rede de seguranca: se a base
# regredir, ele re-desliga; ausencia nele = FAIL).
# Estados idle vendor (mt6899.dtsi): todos disabled, sem override
# na board. Estado novo fora desta lista = contagem diverge = FAIL.
IDLE_LABELS = ("cpuoff_l", "cpuoff_m", "cpuoff_b", "clusteroff_l",
               "clusteroff_m", "clusteroff_b", "mcusysoff_l",
               "mcusysoff_m", "mcusysoff_b", "system_vcore", "s2idle")
# E-SUSP: pins vendor ja no mt6899.dtsi (drift = FAIL, HW=0).
SUSPEND_PARAMS = {
    "cpuoff_l": "0x00010000", "cpuoff_m": "0x00010000",
    "cpuoff_b": "0x00010000", "clusteroff_l": "0x01010001",
    "clusteroff_m": "0x01010001", "clusteroff_b": "0x01010001",
    "mcusysoff_l": "0x02010007", "mcusysoff_m": "0x02010007",
    "mcusysoff_b": "0x02010007", "system_vcore": "0x020100ff",
    "s2idle": "0x020180ff",
}
CPU_IDLE_REFS = {}
for _i in range(4):
    CPU_IDLE_REFS[f"cpu{_i}"] = ("cpuoff_l", "clusteroff_l",
                                 "mcusysoff_l", "system_vcore",
                                 "s2idle")
for _i in range(4, 7):
    CPU_IDLE_REFS[f"cpu{_i}"] = ("cpuoff_m", "clusteroff_m",
                                 "mcusysoff_m", "system_vcore",
                                 "s2idle")
CPU_IDLE_REFS["cpu7"] = ("cpuoff_b", "clusteroff_b", "mcusysoff_b",
                         "system_vcore", "s2idle")
# Caca7-07: pin exato cpu@/reg/capacity + latencias idle. Antes so
# enable-method/refs/param eram pinados: trocar cpu1 p/ cpu@700
# reg=<0x0700> (duplicado do cpu7, unit==reg), capacity 1024->1 e
# entry-latency 97->999999/min-residency 6710->1 passava (rc=0);
# o schema idle-states tem const mas dt_validate nao roda (fase A
# so forma) e e-binding so exige presenca da prop.
CPU_PINS = {  # cpu: (unit, reg, capacity-dmips-mhz) vendor
    "cpu0": ("0", "0x0000", 1024), "cpu1": ("100", "0x0100", 1024),
    "cpu2": ("200", "0x0200", 1024), "cpu3": ("300", "0x0300", 1024),
    "cpu4": ("400", "0x0400", 955), "cpu5": ("500", "0x0500", 955),
    "cpu6": ("600", "0x0600", 955), "cpu7": ("700", "0x0700", 971),
}
IDLE_LATENCY = {  # label: (entry, exit, min-residency) us, vendor
    "cpuoff_l": (97, 252, 6710), "cpuoff_m": (53, 143, 2120),
    "cpuoff_b": (40, 107, 2580), "clusteroff_l": (109, 325, 6710),
    "clusteroff_m": (59, 188, 2120), "clusteroff_b": (43, 138, 2580),
    "mcusysoff_l": (1357, 835, 6710), "mcusysoff_m": (1202, 679, 2120),
    "mcusysoff_b": (1143, 611, 2580), "system_vcore": (940, 3500, 35200),
    "s2idle": (10000, 10000, 4294967295),
}
# Props que redefinem CPU/PSCI fora do mt6899.dtsi (override &cpuN,
# redefinicao cpus/cpu@/psci em board/fragmento fundem na arvore
# efetiva): &cpu0{enable-method="spin-table";reg=<0x0700>;} e
# /{psci{method="hvc";};}; na board passavam (rc=0) e quebram
# CPU_ON/hotplug. &cpuN legitimo (opp/cooling) sem estas props ok.
CPU_DANGER = ("enable-method", "cpu-release-addr", "reg",
              "compatible", "device_type", "capacity-dmips-mhz",
              "status")
SUSPEND_SYMS = ("SUSPEND", "PM_SLEEP", "HIBERNATION",
                "PM_USERSPACE_AUTOSLEEP")
HARD_OFF = (
    "CPU_IDLE", "CPU_IDLE_GOV_MENU", "CPU_IDLE_GOV_TEO",
    "ARM_PSCI_CPUIDLE",
    "WATCHDOG", "MEDIATEK_WATCHDOG", "WATCHDOG_NOWAYOUT",
    "WATCHDOG_HANDLE_BOOT_ENABLED", "RTC_CLASS", "RTC_DRV_MT6685",
    "RTC_DRV_MT6397",
    # RTC externo (I2C/SPI/PMIC alheio): pinado off no defconfig E no
    # fragmento; sem isto o merge de um fragmento i2c-spi com driver
    # externo + alarme nao tinha rede de seguranca que re-desligasse.
    "RTC_DRV_BQ32K", "RTC_DRV_CROS_EC", "RTC_DRV_DA9063",
    "RTC_DRV_DS1307", "RTC_DRV_DS3232", "RTC_DRV_EFI",
    "RTC_DRV_HYM8563", "RTC_DRV_ISL1208", "RTC_DRV_M41T80",
    "RTC_DRV_MAX77686", "RTC_DRV_PCF2127", "RTC_DRV_PCF85063",
    "RTC_DRV_PCF85363", "RTC_DRV_PCF8563", "RTC_DRV_PL030",
    "RTC_DRV_PL031", "RTC_DRV_RK808", "RTC_DRV_RV3028",
    "RTC_DRV_RV8803", "RTC_DRV_RX8581", "RTC_DRV_S5M",
    "RTC_DRV_ZYNQMP", "RTC_HCTOSYS", "RTC_SYSTOHC", "SUSPEND",
    "RTC_LIB_KUNIT_TEST", "SUSPEND",
    "PM_SLEEP", "HIBERNATION", "PM_USERSPACE_AUTOSLEEP",
    "PM_WAKELOCKS", "SPMI", "SPMI_MTK_PMIF", "MFD_MT6685",
    "SYSCON_REBOOT_MODE",
    # Lane1911: pins estrangeiros espelhados (defconfig-power
    # HARD_OFF, fonte-unica OFF); apagar o pin passava nos tres.
    "ARM_SBSA_WATCHDOG", "ARM_SMC_WATCHDOG", "ARM_SP805_WATCHDOG",
    "DW_WATCHDOG", "XILINX_WATCHDOG", "XILINX_WINDOW_WATCHDOG",
)
# Unico *_WATCHDOG tolerado ligado: workqueue (software, nao arma HW).
WATCHDOG_OK = frozenset({"WQ_WATCHDOG"})
# RTC externo nao tem no no rodin: qualquer compatible de chip RTC
# I2C/SPI (ou com "rtc" no nome, exceto o mt6685 interno disabled
# acima) em qualquer .dts/.dtsi e FAIL, mesmo disabled -- no novo
# sem provider/prova nao entra, nem como promessa.
EXTERNAL_RTC_CHIPS = (
    "pcf85063", "pcf8523", "pcf85363", "pcf8563", "pcf8583",
    "pcf2127", "pcf2129", "pcf2131", "ds1307", "ds1337", "ds1338",
    "ds1339", "ds1340", "ds1374", "ds1672", "ds3231", "ds3232",
    "ds3234", "hym8563", "isl1208", "isl12022", "isl1218",
    "isl1220", "m41t80", "m41t82", "bq32000", "rv3028", "rv3032",
    "rv3129", "rv4162", "rv8803", "rv8263", "rx8025", "rx8010",
    "rx8900", "rx6110", "rx8581", "ab1805", "am1805", "sd2405",
    "em3027", "mcp7940", "mcp7941", "max31343",
)
# Familia watchdog estrangeira: sufixo _WATCHDOG nao basta. Drivers
# reais upstream sao *_WDT (QCOM/BCM2835/IMX2/RENESAS...), prefixo
# WATCHDOG_* (CORE/SYSFS/HRTIMER_PRETIMEOUT) e nomes fora dos dois
# padroes (SP5100_TCO, WDTPCI). Todos passavam ligados (lane 1836).
WATCHDOG_EXTRA = frozenset({"SP5100_TCO", "WDTPCI"})


def is_watchdog(sym):
    if sym in WATCHDOG_OK:
        return False
    return (sym == "WATCHDOG" or sym.startswith("WATCHDOG_")
            or sym.endswith("_WATCHDOG") or sym.endswith("_WDT")
            or "_WDT_" in sym or sym.startswith("WDT_")
            or sym in WATCHDOG_EXTRA)
# Lane1921: conjunto cpuidle exato. ON so no defconfig (=y); pin
# CPU_IDLE_*/DT_IDLE_*/PSCI/HALTPOLL fora do conjunto, com qualquer
# valor (=y/=m/=n/numerico), e decisao sem espelho no canon: FAIL.
# Ausencia de estrangeiro nao afirma valor efetivo (select/default
# do Kconfig); flip do conjunto exige editar os 3 espelhos juntos.
CPUIDLE_ON = frozenset()  # canon l1933: cpuidle OFF (122)
CPUIDLE_OFF = frozenset({"CPU_IDLE", "CPU_IDLE_GOV_MENU", "CPU_IDLE_GOV_TEO", "ARM_PSCI_CPUIDLE", "CPU_IDLE_THERMAL", "IDLE_INJECT"})


def is_cpuidle(sym):
    return sym == "CPU_IDLE" or sym.startswith(
        ("CPU_IDLE_", "DT_IDLE_")) or sym in (
        "ARM_PSCI_CPUIDLE", "ARM_PSCI_CPUIDLE_DOMAIN",
        "HALTPOLL_CPUIDLE", "IDLE_INJECT")


def scan_comments(text, name, errors):
    """Devolve texto sem comentarios; FAIL em /* dentro de comentario
    (comentario nao fechado engole o bloco seguinte em silencio --
    foi assim que o cabecalho SPMI/MT6368 sumiu dentro do MT6685)."""
    out, i, line, state = [], 0, 1, None  # state: None|'line'|'block'|'str'
    while i < len(text):
        c, nxt = text[i], text[i + 1:i + 2]
        if c == "\n":
            line += 1
            if state == "line":
                state = None
            out.append(c); i += 1; continue
        if state == "line":
            i += 1; continue
        if state == "block":
            if c == "/" and nxt == "*":
                errors.append(f"{name}:{line}: '/*' dentro de comentario "
                              "(comentario anterior nao fechado)")
                i += 2; continue
            if c == "*" and nxt == "/":
                state = None; i += 2; continue
            i += 1; continue
        if state == "str":
            out.append(c)
            if c == "\\" and nxt:
                out.append(nxt); i += 2; continue
            if c == '"':
                state = None
            i += 1; continue
        if c == "/" and nxt == "*":
            state = "block"; i += 2; continue
        if c == "/" and nxt == "/":
            state = "line"; i += 2; continue
        if c == '"':
            state = "str"
        out.append(c); i += 1
    if state == "block":
        errors.append(f"{name}: comentario /* sem fechar ate EOF")
    return "".join(out)


def node_body(text, pattern):
    """Corpo (chaves balanceadas) do 1o no que casa pattern, ou None."""
    m = re.search(pattern, text)
    if not m:
        return None
    start = text.index("{", m.start())
    depth, i, in_str = 0, start, False
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
        i += 1
    return None


def node_bodies(text, pattern):
    """Todos os corpos que casam pattern: override duplicado conta,
    nao so o 1o (2o &watchdog okay no fim da board era invisivel)."""
    bodies = []
    for m in re.finditer(pattern, text):
        body = node_body(text[m.start():], pattern)
        if body is not None:
            bodies.append(body)
    return bodies


def path_override_bodies(text, name):
    """Corpos de &{/.../nome} { ... } (lane8).

    Override por path funde no no efetivo igual ao &label, mas o
    regex de redefinicao exige nome colado no "{" e o de override
    exige &label: &{/soc/watchdog@1c00b000} { status="okay"; }
    passava pelos dois checkers.
    """
    bodies = []
    pat = rf"&\s*\{{\s*(?:/[\w@.,+-]+)*/{re.escape(name)}\s*\}}\s*\{{"
    for m in re.finditer(pat, text):
        start, depth, i, in_str = m.end() - 1, 0, m.end() - 1, False
        while i < len(text):
            c = text[i]
            if in_str:
                if c == "\\":
                    i += 1
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    bodies.append(text[start + 1:i])
                    break
            i += 1
    return bodies


def check_dts(root, errors):
    texts = {}
    for rel in (DTSI, BOARD):
        p = root / rel
        if not p.is_file():
            errors.append(f"{rel}: ausente")
            continue
        texts[rel] = scan_comments(p.read_text(), rel, errors)
    if len(texts) < 2:
        return
    dtsi, board = texts[DTSI], texts[BOARD]

    for label in LABELS:
        body = node_body(dtsi, rf"\b{label}\s*:\s*[\w@-]+\s*\{{")
        if body is None:
            errors.append(f"{DTSI}: no '{label}' ausente")
            continue
        # status do proprio no: 1a ocorrencia antes de qualquer filho.
        head = body.split("{", 1)[0]
        if not re.search(r'status\s*=\s*"disabled"\s*;', head):
            errors.append(f"{DTSI}: '{label}' sem status=\"disabled\" "
                          "explicito (implicito=enabled no vendor)")
        over = node_body(board, rf"&\s*{label}\s*\{{")
        if over is None or not re.search(
                r'status\s*=\s*"disabled"\s*;', over):
            errors.append(f"{BOARD}: override &{label} disabled ausente")
        elif re.search(STATUS_ENABLED, over):
            errors.append(f"{BOARD}: &{label} status=\"okay/ok\" "
                          "proibido")
        for prop in ARMING_PROPS:
            if re.search(rf"(?<![\w-]){re.escape(prop)}(?![\w-])", body):
                errors.append(f"{DTSI}: '{label}' com '{prop}' "
                              "(arma HW sem provider/prova)")

    wdt = node_body(dtsi, r"\bwatchdog\s*:\s*watchdog@1c00b000\s*\{") or ""
    for needle, what in (
            ('"mediatek,mt6899-wdt"', "compatible mt6899-wdt"),
            ('"mediatek,mt6589-wdt"', "fallback mt6589-wdt"),
            ("0x1c00b000", "reg 0x1c00b000"), ("0x100", "reg size 0x100")):
        if needle not in wdt:
            errors.append(f"{DTSI}: watchdog sem {what}")
    if "reboot-mode" in wdt:
        errors.append(f"{DTSI}: watchdog com filho reboot-mode "
                      "(valores BOOT_* nao portados)")
    rtc = node_body(dtsi, r"\bmt6685_rtc\s*:\s*rtc\s*\{") or ""
    for needle, what in (('"mediatek,mt6685-rtc"', "compatible RTC"),
                         ("0x580", "base 0x580"), ("<0x9 0>", "IRQ 9")):
        if needle not in rtc:
            errors.append(f"{DTSI}: mt6685_rtc sem {what}")

    idle = node_body(dtsi, r"\bidle-states\s*\{")
    if idle is None:
        errors.append(f"{DTSI}: idle-states ausente (sumiu sem prova?)")
    else:
        if 'entry-method = "arm,psci";' not in idle:
            errors.append(f"{DTSI}: idle-states sem entry-method arm,psci")
        if idle.count('compatible = "mediatek,mt6899-idle-states";') != 1:
            errors.append(f"{DTSI}: idle-states compatible != pin "
                          "mediatek,mt6899-idle-states unico (caca7-07)")
        n = idle.count('compatible = "arm,idle-state";')
        if n != len(IDLE_LABELS):
            errors.append(f"{DTSI}: {n} arm,idle-state, esperado "
                          f"{len(IDLE_LABELS)} (estado novo sem gate?)")
        for label in IDLE_LABELS:
            body = node_body(dtsi, rf"\b{label}\s*:\s*[\w-]+\s*\{{")
            if body is None:
                errors.append(f"{DTSI}: idle-state '{label}' ausente")
                continue
            if not re.search(r'status\s*=\s*"disabled"\s*;', body):
                errors.append(f"{DTSI}: idle-state '{label}' sem "
                              "status=\"disabled\" (PSCI CPU_SUSPEND "
                              "vendor sem prova HW)")
            if re.search(r'status\s*=\s*"okay"', body):
                errors.append(f"{DTSI}: idle-state '{label}' okay proibido")
            if re.search(rf"&{label}\b", board):
                errors.append(f"{BOARD}: override &{label} proibido "
                              "(reativar idle so com prova HW + OK)")
    # E-SUSP: psci pinado (CPU_ON/hotplug, nao idle), enable-method
    # e refs por cluster, suspend-param vendor exato.
    psci = node_body(dtsi, r"(?m)^\s*psci\s*\{") or ""
    for needle in ('compatible = "arm,psci-1.0";', 'method = "smc";'):
        if psci.count(needle) != 1:
            errors.append(f"{DTSI}: psci sem {needle} unico (pin E-SUSP)")
    if re.search(r"\bstatus\s*=", psci):
        errors.append(f"{DTSI}: psci com status explicito (E-SUSP)")
    if len(re.findall(r"\bcpu@[0-9a-f]+\s*\{", dtsi)) != 8:
        errors.append(f"{DTSI}: nos cpu@ != 8 (NR_CPUS=8, caca7-07)")
    if tuple(re.findall(r"cpu\s*=\s*<&(cpu\d+)>;", dtsi)) != \
            tuple(f"cpu{i}" for i in range(8)):
        errors.append(f"{DTSI}: cpu-map != cpu0..cpu7 em ordem "
                      "(caca7-07, HW=0)")
    for cpu, refs in CPU_IDLE_REFS.items():
        unit, reg, cap = CPU_PINS[cpu]
        body = node_body(dtsi, rf"\b{cpu}\s*:\s*cpu@{unit}\s*\{{")
        if body is None:
            errors.append(f"{DTSI}: {cpu} ausente ou unit != cpu@{unit} "
                          "(pin caca7-07, HW=0)")
            continue
        for needle in ('device_type = "cpu";',
                       'compatible = "arm,armv8";',
                       f"reg = <{reg}>;",
                       'enable-method = "psci";',
                       f"capacity-dmips-mhz = <{cap}>;"):
            if body.count(needle) != 1:
                errors.append(f"{DTSI}: {cpu} sem {needle} unico "
                              "(pin caca7-07, HW=0)")
        if re.search(r"\bstatus\s*=|cpu-release-addr", body):
            errors.append(f"{DTSI}: {cpu} com status/cpu-release-addr "
                          "(caca7-07, HW=0)")
        m = re.search(r"cpu-idle-states\s*=\s*<([^>]*)>;", body, re.S)
        got = tuple(re.findall(r"&(\w+)", m.group(1))) if m else ()
        if got != refs:
            errors.append(f"{DTSI}: {cpu} cpu-idle-states {got} "
                          f"!= pin {refs} (E-SUSP)")
    for label, param in SUSPEND_PARAMS.items():
        body = node_body(dtsi, rf"\b{label}\s*:\s*[\w-]+\s*\{{") or ""
        if f"arm,psci-suspend-param = <{param}>;" not in body:
            errors.append(f"{DTSI}: {label} suspend-param != {param} "
                          "(pin vendor E-SUSP, HW=0)")
        entry, exit_, residency = IDLE_LATENCY[label]
        for prop, val in (("entry-latency-us", entry),
                          ("exit-latency-us", exit_),
                          ("min-residency-us", residency)):
            if body.count(f"{prop} = <{val}>;") != 1 or \
                    len(re.findall(rf"(?<![\w-]){prop}\s*=", body)) != 1:
                errors.append(f"{DTSI}: {label} {prop} != <{val}> unico "
                              "(pin vendor caca7-07, HW=0)")
        if len(re.findall(r"(?<![\w-])local-timer-stop\s*;", body)) != 1:
            errors.append(f"{DTSI}: {label} sem local-timer-stop unico "
                          "(caca7-07, HW=0)")
    if re.search(r"(?<![\w-])cpu-idle-states(?![\w-])", board):
        errors.append(f"{BOARD}: cpu-idle-states na board proibido")

    # Nenhum wakeup-source real em nenhum dos dois arquivos: sem
    # suspend provado, fonte de wake e promessa que ninguem cumpre.
    for rel, text in texts.items():
        if re.search(r"(?<![\w-])wakeup-source(?![\w-])", text):
            errors.append(f"{rel}: wakeup-source presente (suspend "
                          "nao provado, HW=0)")
    # Nenhum wakeup-source/wakealarm real em NENHUM .dts/.dtsi do
    # mediatek (o board inclui ~20 fragmentos; RTC externo nasceria
    # em mt6899-i2c-spi.dtsi, fora da varredura antiga de 2 arquivos):
    # sem suspend provado, fonte de wake e promessa que ninguem cumpre.
    dts_dir = root / DTS_DIR
    dts_files = sorted(dts_dir.glob("*.dts")) + \
        sorted(dts_dir.glob("*.dtsi"))
    if not dts_files:
        errors.append(f"{DTS_DIR}: nenhum .dts/.dtsi (varredura vazia)")
    # Caca7-03: unicidade dos compatibles internos. A varredura de
    # labels/path nao ve no NOVO: um 2o watchdog@... com so
    # "mediatek,mt6589-wdt" (driver upstream casa o fallback),
    # timeout-sec/nowayout/status okay, ou um 2o rtc@580 com
    # "mediatek,mt6685-rtc" okay (a varredura pulava esse
    # compatible), passavam inteiros. Cada compatible interno
    # existe exatamente 1 vez (o no disabled pinado acima) e
    # watchdog estrangeiro (wdt/watchdog/toprgu) e FAIL mesmo
    # disabled, simetrico ao RTC externo/GPT.
    compat_count = {}
    for path in dts_files:
        rel = f"{DTS_DIR}/{path.name}"
        text = texts.get(rel)
        if text is None:
            text = scan_comments(path.read_text(), rel, errors)
        for prop in ("wakeup-source", "wakealarm"):
            if re.search(rf"(?<![\w-]){prop}(?![\w-])", text):
                errors.append(f"{rel}: {prop} presente (suspend "
                              "nao provado, HW=0)")
        # Lane08-0850: compatible e lista e o OF casa qualquer
        # string dela, nao so a 1a: RTC externo como fallback
        # ("rodin,foo", "nxp,pcf8563") passava mesmo disabled,
        # contra o contrato acima. Varrer todas as strings.
        for assign in re.findall(r'compatible\s*=\s*([^;]+);', text):
            for compat in re.findall(r'"([^"]+)"', assign):
                low = compat.lower()
                if compat in ("mediatek,mt6899-wdt",
                              "mediatek,mt6589-wdt",
                              "mediatek,mt6685-rtc"):
                    compat_count[compat] = \
                        compat_count.get(compat, 0) + 1
                    continue
                if any(k in low for k in
                       ("wdt", "watchdog", "toprgu")):
                    errors.append(f"{rel}: compatible watchdog "
                                  f"estrangeiro {compat!r} proibido "
                                  "(sem no/provider no rodin, HW=0)")
                    continue
                if "rtc" in low or any(c in low
                                       for c in EXTERNAL_RTC_CHIPS):
                    errors.append(f"{rel}: compatible RTC externo "
                                  f"{compat!r} proibido (sem no/"
                                  "provider no rodin, HW=0)")

        # Lane8: 2o watchdog@... so com syscon/simple-mfd expoe a
        # janela de regs sem casar compatible interno (contagem
        # x1 nao via) nem estrangeiro (syscon nao tem wdt no nome).
        for body in node_bodies(
                text, r"(?<![\w-])watchdog@[\w-]+\s*\{"):
            m = re.search(r"compatible\s*=\s*([^;]+);", body)
            if m and not any(c in m.group(1) for c in
                             ("mt6899-wdt", "mt6589-wdt")):
                errors.append(f"{rel}: no watchdog@ sem compatible "
                              "mt6899/mt6589-wdt (janela syscon "
                              "contrabandeada, HW=0)")

    for compat in ("mediatek,mt6899-wdt", "mediatek,mt6589-wdt",
                   "mediatek,mt6685-rtc"):
        if compat_count.get(compat, 0) != 1:
            errors.append(f"{DTS_DIR}: compatible {compat!r} x"
                          f"{compat_count.get(compat, 0)}, esperado "
                          "x1 (2o no watchdog/RTC armavel fora dos "
                          "labels pinados, HW=0)")

    # Lane1779: os dois arquivos acima nao sao a arvore inteira. A
    # board inclui mt6899-*.dtsi no fim (pinmux, usb, apu, ...):
    # &watchdog okay ou timeout-sec/nowayout num fragmento incluido
    # nao aparecia aqui, e a contagem de okay do DTB no mini-build
    # nao pega prop que arma sem flip de status. Varrer TODOS os
    # mt6899*.dts* e TODOS os overrides de cada label. Override sem
    # status (ex.: &spmi do mt6363, so filho disabled) nao falha;
    # okay e prop armadora falham em qualquer arquivo.
    dts_dir = (root / DTSI).parent
    # Lane8: fragmento incluido fora do padrao mt6899* (ex.:
    # /include/ "rodin-extra.dtsi" na board) escapava da varredura
    # de overrides; varrer todo .dts/.dtsi do diretorio mediatek.
    for p in (sorted(dts_dir.glob("*.dts"))
              + sorted(dts_dir.glob("*.dtsi"))):
        rel = str(p.relative_to(root))
        text = scan_comments(p.read_text(), rel, errors)
        for label in LABELS:
            # Lane8: "& watchdog" (espaco apos &, valido p/ dtc) e
            # override por path escapavam do regex &label colado.
            for body in (node_bodies(text, rf"&\s*{label}\s*\{{")
                         + path_override_bodies(
                             text, NODE_NAMES[label])):
                if re.search(STATUS_ENABLED, body):
                    errors.append(f"{rel}: &{label} status=\"okay/ok\" "
                                  "proibido (override duplicado ou "
                                  "fragmento incluido, HW=0)")
                # Lane04-1826: /delete-property/ status num override
                # &label (2o na board ou fragmento incluido) apaga o
                # pin disabled da arvore efetiva = implicito-okay,
                # sem escrever "okay" nem prop armadora; o delete so
                # era barrado na redefinicao por path (caca5-03).
                # /delete-node/ filho idem: some com no pinado.
                if re.search(r"/delete-(?:node|property)/", body):
                    errors.append(f"{rel}: &{label} com "
                                  "/delete-node|property/ (apagaria "
                                  "pin disabled/filho da arvore "
                                  "efetiva, HW=0)")
                for prop in ARMING_PROPS:
                    if re.search(rf"(?<![\w-]){re.escape(prop)}"
                                 rf"(?![\w-])", body):
                        errors.append(f"{rel}: &{label} com '{prop}' "
                                      "(arma HW sem provider/prova)")
            # Caca5-03: redefinicao por path/nome (com ou sem o
            # mesmo label) funde no no efetivo igual ao override;
            # a definicao legitima tambem casa e passa (disabled,
            # sem prop armadora). /delete-*/ dentro idem: apagaria
            # o status pinado da arvore efetiva.
            for body in node_bodies(
                    text, rf"(?<![\w-]){re.escape(NODE_NAMES[label])}"
                          rf"\s*\{{"):
                if re.search(STATUS_ENABLED, body):
                    errors.append(
                        f"{rel}: {NODE_NAMES[label]} "
                        "status=\"okay/ok\" proibido (redefinicao "
                        f"por path funde no no &{label}, HW=0)")
                if re.search(r"/delete-(?:node|property)/", body):
                    errors.append(
                        f"{rel}: {NODE_NAMES[label]} com "
                        "/delete-node|property/ (apagaria pin do no "
                        f"&{label} na arvore efetiva, HW=0)")
                for prop in ARMING_PROPS:
                    if re.search(rf"(?<![\w-]){re.escape(prop)}"
                                 rf"(?![\w-])", body):
                        errors.append(
                            f"{rel}: {NODE_NAMES[label]} com '{prop}' "
                            "(redefinicao por path arma HW sem "
                            "provider/prova)")
        # E-SUSP: idle so no mt6899.dtsi; fragmento incluido com
        # &s2idle/cpu-idle-states/idle-states/param passava.
        if rel != DTSI:
            for label in IDLE_LABELS:
                if re.search(rf"&{label}\b", text):
                    errors.append(f"{rel}: override &{label} "
                                  "proibido (E-SUSP, HW=0)")
            for prop in ("cpu-idle-states", "idle-states",
                         "arm,psci-suspend-param"):
                if re.search(rf"(?<![\w-]){re.escape(prop)}(?![\w-])",
                             text):
                    errors.append(f"{rel}: {prop} fora do mt6899.dtsi "
                                  "proibido (E-SUSP, HW=0)")
            # Caca7-07: CPU/PSCI so no mt6899.dtsi. Override
            # &cpuN legitimo (opp/cooling) nao pode trazer prop
            # que redefine enable/reg/compatible/status; psci/
            # cpus/cpu@ redefinidos fundem igual ao override.
            for prop in ("enable-method", "cpu-release-addr"):
                if re.search(rf"(?<![\w-]){prop}(?![\w-])", text):
                    errors.append(f"{rel}: {prop} fora do mt6899.dtsi "
                                  "proibido (caca7-07, HW=0)")
            if re.search(r"(?<![\w-])psci\s*\{", text):
                errors.append(f"{rel}: redefinicao psci{{}} fora do "
                              "mt6899.dtsi proibida (caca7-07, HW=0)")
            for pat, what in ((r"&cpu\d+\s*\{", "override &cpuN"),
                              (r"\bcpu@[0-9a-f]+\s*\{", "cpu@")):
                for body in node_bodies(text, pat):
                    for prop in CPU_DANGER:
                        if re.search(rf"(?<![\w-]){re.escape(prop)}"
                                     rf"(?![\w-])", body) or \
                                "/delete-" in body:
                            errors.append(
                                f"{rel}: {what} com '{prop}'/delete "
                                "fora do mt6899.dtsi (caca7-07, HW=0)")
        if rel not in texts and re.search(
                r"(?<![\w-])wakeup-source(?![\w-])", text):
            errors.append(f"{rel}: wakeup-source presente (suspend "
                          "nao provado, HW=0)")
        # GPT (timer MTK): nao descrito na main e sem provider/prova
        # no 7.3. Descrever = FAIL ate port medido + OK explicito;
        # CONFIG_MTK_TIMER=y vem do select de ARCH_MEDIATEK e sem no
        # e inerte, com no okay viraria clocksource nao provado.
        if re.search(r'compatible\s*=\s*"mediatek,[^"]*timer"'
                     r"|\bgpt@", text):
            errors.append(f"{rel}: no GPT/timer MTK descrito sem "
                          "provider/prova (fail-closed, HW=0)")

    # Timer arch: unico timer vivo, implicito-okay de proposito
    # (disabled mataria o clocksource). Pin exato vendor/upstream:
    # PPI secure/non-secure/virt/hyp 13/14/11/10 e CNTFRQ 13 MHz;
    # status presente ou PPI/clock trocado = FAIL, nao drift mudo.
    timer = node_body(dtsi, r"\btimer\s*\{") or ""
    for needle in ("<GIC_PPI 13 IRQ_TYPE_LEVEL_HIGH>",
                   "<GIC_PPI 14 IRQ_TYPE_LEVEL_HIGH>",
                   "<GIC_PPI 11 IRQ_TYPE_LEVEL_HIGH>",
                   "<GIC_PPI 10 IRQ_TYPE_LEVEL_HIGH>",
                   "clock-frequency = <13000000>;"):
        if needle not in timer:
            errors.append(f"{DTSI}: timer arch sem {needle} "
                          "(pin PPI/CNTFRQ, HW=0)")
    if re.search(r"\bstatus\s*=", timer):
        errors.append(f"{DTSI}: timer arch com status explicito "
                      "(implicito-okay e o contrato, HW=0)")


def check_config(root, rel, errors, hard_off=True):
    p = root / rel
    if not p.is_file():
        errors.append(f"{rel}: ausente")
        return
    seen = {}
    for ln, raw in enumerate(p.read_text().splitlines(), 1):
        line = raw.strip()
        # Lane1911: qualquer valor (y/m/numerico) em WATCHDOG_* e
        # pin orfao sob WATCHDOG=n; o regex =y/=m nao via
        # OPEN_TIMEOUT=30 nem CORE/SYSFS (prefixo, nao sufixo).
        m = re.match(r"CONFIG_(WATCHDOG_[A-Z0-9_]+)=(.+)$", line)
        if m:
            errors.append(f"{rel}:{ln}: CONFIG_{m.group(1)}="
                          f"{m.group(2)} (watchdog off, HW=0)")
            seen[m.group(1)] = m.group(2)
        # E-SUSP: suspend ativo em QUALQUER fragmento (hard_off=False
        # so flagrava watchdog/cpuidle/RTC; SUSPEND=y passava).
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.+)$", line)
        if m and m.group(1) in SUSPEND_SYMS and m.group(2) != "n":
            errors.append(f"{rel}:{ln}: CONFIG_{m.group(1)}="
                          f"{m.group(2)} (suspend ativo, HW=0)")
            seen[m.group(1)] = m.group(2)
            continue
        # Lane1921: cpuidle com qualquer valor (y/m/numerico) entra
        # no conjunto exato; regex =y/=m nao via pin numerico/=n.
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.+)$", line)
        if m and is_cpuidle(m.group(1)):
            sym, val = m.groups()
            if sym in seen:
                errors.append(f"{rel}:{ln}: CONFIG_{sym} duplicado")
            seen[sym] = val
            continue
        m = re.match(r"CONFIG_([A-Z0-9_]+)=([ym])\b", line)
        if m:
            sym, val = m.groups()
            if sym in seen:
                errors.append(f"{rel}:{ln}: CONFIG_{sym} duplicado")
            seen[sym] = val
            if is_watchdog(sym):
                errors.append(f"{rel}:{ln}: CONFIG_{sym}={val} "
                              "(watchdog HW ligado, HW=0)")
            if (sym == "CPU_IDLE" or sym.startswith("CPU_IDLE_")
                    or sym in ("ARM_PSCI_CPUIDLE", "IDLE_INJECT")):
                errors.append(f"{rel}:{ln}: CONFIG_{sym}={val} "
                              "(cpuidle PSCI ligado, HW=0)")
            if sym.startswith("RTC_"):
                # DRV_*/CLASS/INTF_*/HCTOSYS/SYSTOHC: interface e
                # alarme tambem armam; nenhum RTC_* ligado, em
                # nenhum fragmento mergeavel.
                errors.append(f"{rel}:{ln}: CONFIG_{sym}={val} "
                              "(RTC ligado sem provider SPMI/MFD)")
            continue
        m = re.match(r"# CONFIG_([A-Z0-9_]+) is not set", line)
        if m:
            if m.group(1) in seen:
                errors.append(f"{rel}:{ln}: CONFIG_{m.group(1)} "
                              "duplicado/conflitante")
            seen[m.group(1)] = "n"
    if not hard_off:
        return
    for sym in (HARD_OFF if hard_off is True
                else hard_off or ()):
        if seen.get(sym) != "n":
            errors.append(f"{rel}: CONFIG_{sym} nao esta explicitamente "
                          f"off (visto: {seen.get(sym, 'ausente')})")
    # Lane1921: estrangeiro sem espelho e canon ON (defconfig =y;
    # fragmento, se afirmar, tambem =y; apagar do defconfig passava).
    for sym, val in sorted(seen.items()):
        if is_cpuidle(sym) and sym not in CPUIDLE_ON | CPUIDLE_OFF:
            errors.append(f"{rel}: CONFIG_{sym}={val} cpuidle "
                          "estrangeiro sem espelho no canon "
                          "(lane1921, HW=0)")
    for sym in CPUIDLE_ON:
        if (rel == DEFCONFIG or sym in seen) and \
                seen.get(sym) != "y":
            errors.append(f"{rel}: CONFIG_{sym} nao esta =y "
                          f"(visto: {seen.get(sym, 'ausente')}) "
                          "[cpuidle canon lane1921]")


def check(root):
    errors = []
    check_dts(root, errors)
    check_config(root, DEFCONFIG, errors)
    check_config(root, FRAGMENT, errors)
    check_config(root, WATCHDOG_FRAGMENT, errors,
                 hard_off=WATCHDOG_PINS)
    # Todo fragmento mergeavel (merge_config.sh sobre o defconfig) e
    # varrido: RTC externo entraria por rodin-73-i2c-spi.config, que
    # a varredura antiga (defconfig+power) nao enxergava. Fragmento
    # comum nao precisa dos pinos HARD_OFF, mas nada de RTC_*/watchdog
    # ligado nele.
    cfg_dir = root / CONFIGS_DIR
    fragments = sorted(cfg_dir.glob("*.config"))
    if not fragments:
        errors.append(f"{CONFIGS_DIR}: nenhum fragmento .config "
                      "(varredura vazia)")
    for path in fragments:
        rel = f"{CONFIGS_DIR}/{path.name}"
        if rel != FRAGMENT:
            check_config(root, rel, errors, hard_off=False)
    # Todo fragmento *.config (seed-off incluso): watchdog estrangeiro
    # num fragmento nao-power nem era lido. Zero fragmento = FAIL.
    cfgdir = root / "arch/arm64/configs"
    others = (sorted(p for p in cfgdir.glob("*.config")
                     if p.name != pathlib.Path(FRAGMENT).name)
              if cfgdir.is_dir() else [])
    if not others:
        errors.append("arch/arm64/configs: nenhum fragmento *.config "
                      "alem do power (varredura vazia = fail-open)")
    for p in others:
        check_config(root, str(p.relative_to(root)), errors,
                     hard_off=False)
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    if not root.is_dir():
        print(f"ERRO: root inexistente: {root}", file=sys.stderr)
        return 2
    errors = check(root)
    if errors:
        print("FAIL watchdog/rtc/suspend (NAO-FLASHABLE, HW=0):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("PASS watchdog/rtc/suspend disabled fail-closed "
          "(NAO-FLASHABLE, HW=0, nada armado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
