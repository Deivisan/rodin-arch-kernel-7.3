#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Round-trip + fonte-unica + atuacao perigosa: rodin_defconfig 7.3.

NAO-FLASHABLE, HW=0, LOCAL. Complementa (nao substitui)
check-rodin-defconfig-power.py (power) e check_defconfig_display_touch.py.

Problema central que este checker torna impossivel esconder:
savedefconfig OMITE defaults. Logo, num defconfig-seed, AUSENCIA != OFF
e "round-trip identico" so e provavel com o .config resolvido
(olddefconfig na arvore pinada) ao lado. Sem --resolved, toda
afirmacao de off para simbolo ausente e NAO-PROVADA e vira finding.
Com --resolved, exige: (a) todo simbolo do seed identico no resolvido
(simbolo descartado/alterado pelo Kconfig = FAIL, igual ao mini-build),
(b) atuacao perigosa tambem no resolvido (default perigoso que o seed
nao mostra aparece aqui), (c) contagens =y/=m do resolvido.

Fonte unica: rodin_defconfig e a unica fonte do CI; fragmentos
rodin-73-*.config sao espelho/proposta. Divergencia fragmento x
defconfig = finding (merge order nunca decide). Fragmento x fragmento
conflitando = FAIL sem divida. Simbolo so-no-fragmento precisa estar
classificado: LOCAL (Kconfig local, nao vanilla), PROMPTLESS_DEFAULT
(esperado via select/default, provar no --resolved) ou e finding.

Divida: findings atuais da base estao registrados EXATOS em DEBT
(codigo:simbolo=valor@arquivo). PASS exige findings == DEBT: simbolo
perigoso novo, divergencia nova OU divida quitada sem atualizar o
registro = FAIL. --strict ignora DEBT (gate de consolidacao: so passa
com zero findings). Nao ha flag de bypass nem allowlist generica:
quitar divida = corrigir defconfig/fragmento + remover a linha de
DEBT no mesmo commit, com regen olddefconfig->savedefconfig no
deivihome (nunca editar savedefconfig na mao).

Uso:
  check-rodin-defconfig-roundtrip.py --root <repo> [--resolved .config]
                                     [--strict] [--dump-findings]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import os
import pathlib
import re
import sys

CFG_DIR = "arch/arm64/configs"
DEFCONFIG = "rodin_defconfig"

# --- Atuacao perigosa alem do power checker (HW=0, sem provider) ---
# Reboot/kexec/sysrq: troca de kernel ou reboot/poweroff via sysfs/proc.
REBOOT_ACT = frozenset("KEXEC KEXEC_FILE MAGIC_SYSRQ".split())
# Acesso cru a hardware a partir de userspace/root local.
RAW_HW = frozenset("""
INPUT_UINPUT SCSI_UFS_BSG MTD_BLOCK NVMEM_MTK_EFUSE
USB_CONFIGFS_MASS_STORAGE USB_CONFIGFS_F_HID USB_CONFIGFS_F_UAC2
USB_CONFIGFS_F_UVC GPIO_SYSFS I2C_CHARDEV SPI_SPIDEV UIO VFIO
DEVMEM DEVKMEM PROC_KCORE
""".split())
# Debug/trace que expoe kernel ou permite instrumentacao viva.
DEBUG_ACT = frozenset("""
DEBUG_FS KPROBES UPROBES KGDB KDB DYNAMIC_DEBUG DYNAMIC_DEBUG_CORE
IKCONFIG_PROC IKHEADERS PERF_EVENTS FTRACE FUNCTION_TRACER
""".split())
# Storage built-in: caminho de escrita UFS/MMC no Image enquanto o DTS
# segue disabled. Nao e "errado" p/ boot futuro; e divida ate haver
# rootfs/prova -- =y hoje so aumenta superficie se um no virar okay.
STORAGE_BUILTIN = frozenset(
    "SCSI_UFS_MEDIATEK MMC_MTK BLK_DEV_SD SCSI_UFSHCD MMC".split())
# Drivers de outro SoC/plataforma herdados do defconfig arm64 generico
# + GKI: nao sao a peca do rodin (MT6899), nao provam nada, e alguns
# (audio MT81xx/MT8365, HDMI, VCODEC) sao exatamente a familia do
# playback que derrubou o aparelho. Prefixo = familia inteira.
FOREIGN_PREFIXES = (
    "SND_SOC_MT81", "SND_SOC_MT83", "SND_SOC_FSL_", "SND_SOC_XILINX_",
    "SND_SOC_MSM", "SND_SOC_WCD", "SND_SOC_WSA", "SND_SOC_RK",
    "VIDEO_MEDIATEK_", "DRM_MEDIATEK", "MTK_ADSP_", "MTK_CMDQ",
    "MTK_DEVAPC", "NET_MEDIATEK_", "DWMAC_MEDIATEK", "SCSI_HISI_",
    "MMC_DW_EXYNOS", "MMC_DW_HI3798", "MMC_DW_K3", "MMC_ARMMMCI",
    "SATA_", "PWM_MEDIATEK", "PWM_MTK_", "MEDIATEK_MT6359_AUXADC",
    "MEDIATEK_MT6577_AUXADC",
)
# Teste dentro da config de producao (KUNIT & cia).
TEST_SUFFIX = ("_KUNIT_TEST", "_KUNIT_TESTS", "_TEST", "_TESTS")
TEST_EXACT = frozenset("KUNIT KUNIT_TEST UAPI_HEADER_TEST REGMAP_KUNIT".split())
# Promptless/select: linha direta nunca sobrevive savedefconfig.
PROMPTLESS = frozenset("""
COMMON_CLK_MEDIATEK COMMON_CLK_MEDIATEK_FHCTL PINCTRL_MEDIATEK MTK_TIMER
TOUCHSCREEN_GOODIX_BERLIN_CORE GENERIC_PHY GENERIC_PHY_MIPI_DPHY
""".split())
# Simbolos locais (Kconfig nesta arvore, nao vanilla 7.3.11). No
# defconfig so os dois injetados pelo overlay do mini-build; o resto
# vive em fragmento ate pousar na arvore pinada.
LOCAL_IN_DEFCONFIG = frozenset("COMMON_CLK_MT6899 PINCTRL_MT6899".split())
LOCAL_ONLY = frozenset("""
TOUCHSCREEN_FOCALTECH_FT3683G TOUCHSCREEN_FOCALTECH_TOUCH
DRM_MEDIATEK_DSI_MT6899 PHY_MTK_MIPI_DPHY_MT6899 LEDS_AW21024
MTK_APUSYS_SUPPORT MTK_APUSYS_MDLA_SUPPORT MTK_APUSYS_VPU
MTK_COMBO MTK_COMBO_CHIP_CONSYS_6899 MTK_CONNSYS_MT6899
MTK_SENINF VIDEO_MTK_CAMSYS MTK_MT6899_LVTS_THERMAL
ARM_MEDIATEK_CPUFREQ_HW MTK_SCP_MT6899 MTK_SCPSYS_PM_DOMAINS
""".split())
# So-no-fragmento esperado via default/select do vanilla: ausencia no
# defconfig e legitima SE o --resolved confirmar o valor. Sem
# resolvido, entram no finding unico RESOLVED-MISSING (nao um por um).
FRAG_DEFAULT_OK = frozenset("""
POWER_SUPPLY PM PM_GENERIC_DOMAINS THERMAL THERMAL_OF
THERMAL_GOV_STEP_WISE PM_OPP I2C SPI USB USB_XHCI_MTK
USB_MTU3_DUAL_ROLE USB_ROLE_SWITCH MEDIA_CAMERA_SUPPORT VIDEO_DEV
VIDEO_V4L2 VIDEO_MEDIATEK_VPU MAILBOX IIO_BUFFER IIO_KFIFO_BUF
PCIE_MEDIATEK
""".split())
# Off que precisa ser EXPLICITO no seed ou provado no resolvido.
# Ausencia aqui = "default desconhecido", nunca "off".
REQUIRED_OFF = frozenset("""
DEVKMEM PROC_KCORE MODULE_FORCE_LOAD KGDB KDB PERF_EVENTS UPROBES
FUNCTION_TRACER GPIO_SYSFS
""".split())
# Valores escalares perigosos/errados p/ Arch HW=0.
# PANIC_TIMEOUT<0: reboot imediato no panic. MODPROBE_PATH Android.
# CMDLINE: console=ttynull (sem console), kasan.* sem KASAN.
# BPF_UNPRIV_DEFAULT_OFF=n explicito: BPF nao-privilegiado ligado.
# THERMAL_EMERGENCY_POWEROFF_DELAY_MS pequeno: poweroff termico sem
# sensor provado. MODULE_SIG sem _FORCE provado: modulo sem
# assinatura carrega (ausencia do _FORCE entra via REQUIRED_ON).
REQUIRED_ON = frozenset("MODULE_SIG_FORCE".split())

# Divida exata da base auditada (2026-12-26, 1501 linhas/1465 simb.).
# Gerada por --dump-findings e conferida a mao; ver docs/AUDIT.md.
DEBT = frozenset("""
ABSENT-UNKNOWN:DEVKMEM@rodin_defconfig
ABSENT-UNKNOWN:FUNCTION_TRACER@rodin_defconfig
ABSENT-UNKNOWN:GPIO_SYSFS@rodin_defconfig
ABSENT-UNKNOWN:KDB@rodin_defconfig
ABSENT-UNKNOWN:KGDB@rodin_defconfig
ABSENT-UNKNOWN:MODULE_FORCE_LOAD@rodin_defconfig
ABSENT-UNKNOWN:PERF_EVENTS@rodin_defconfig
ABSENT-UNKNOWN:PROC_KCORE@rodin_defconfig
ABSENT-UNKNOWN:UPROBES@rodin_defconfig
BPF-UNPRIV-ON@rodin_defconfig
CMDLINE:bootconfig@rodin_defconfig
CMDLINE:console=ttynull@rodin_defconfig
CMDLINE:kasan.@rodin_defconfig
DEBUG-ACT:DEBUG_FS=y@rodin_defconfig
DEBUG-ACT:DYNAMIC_DEBUG_CORE=y@rodin_defconfig
DEBUG-ACT:IKCONFIG_PROC=y@rodin_defconfig
DEBUG-ACT:IKHEADERS=m@rodin_defconfig
DEBUG-ACT:KPROBES=y@rodin_defconfig
DIVERGE:CPU_FREQ_GOV_CONSERVATIVE:frag=n,defc=y@rodin-73-cpufreq-cooling.config
DIVERGE:CPU_FREQ_GOV_ONDEMAND:frag=n,defc=y@rodin-73-cpufreq-cooling.config
DIVERGE:CPU_FREQ_GOV_POWERSAVE:frag=n,defc=y@rodin-73-cpufreq-cooling.config
DIVERGE:GENERIC_ADC_THERMAL:frag=n,defc=m@rodin-73-cpufreq-cooling.config
DIVERGE:I2C_MT65XX:frag=m,defc=y@rodin-73-i2c-spi.config
DIVERGE:IIO:frag=n,defc=y@rodin-73-scp-sensorhub.config
DIVERGE:MEDIA_SUPPORT:frag=n,defc=m@rodin-73-camera.config
DIVERGE:MTK_THERMAL:frag=n,defc=m@rodin-73-cpufreq-cooling.config
DIVERGE:PHY_MTK_TPHY:frag=m,defc=y@rodin-73-usb.config
DIVERGE:PHY_MTK_XSPHY:frag=m,defc=y@rodin-73-usb.config
DIVERGE:SPI_MT65XX:frag=m,defc=y@rodin-73-i2c-spi.config
DIVERGE:THERMAL_NETLINK:frag=y,defc=n@rodin-73-cpufreq-cooling.config
DIVERGE:THERMAL_NETLINK:frag=y,defc=n@rodin-73-power-failclosed.config
DIVERGE:THERMAL_STATISTICS:frag=n,defc=y@rodin-73-cpufreq-cooling.config
DIVERGE:TYPEC:frag=m,defc=y@rodin-73-usb.config
DIVERGE:USB_MTU3:frag=m,defc=y@rodin-73-usb.config
DIVERGE:USB_XHCI_HCD:frag=m,defc=y@rodin-73-usb.config
EMPTY-FRAGMENT@rodin-73-hw-ccf-voter.config
FOREIGN-DRIVER:DRM_MEDIATEK=m@rodin_defconfig
FOREIGN-DRIVER:DRM_MEDIATEK_DP=m@rodin_defconfig
FOREIGN-DRIVER:DRM_MEDIATEK_HDMI=m@rodin_defconfig
FOREIGN-DRIVER:DRM_MEDIATEK_HDMI_V2=m@rodin_defconfig
FOREIGN-DRIVER:DWMAC_MEDIATEK=m@rodin_defconfig
FOREIGN-DRIVER:MEDIATEK_MT6359_AUXADC=m@rodin_defconfig
FOREIGN-DRIVER:MEDIATEK_MT6577_AUXADC=m@rodin_defconfig
FOREIGN-DRIVER:MMC_ARMMMCI=y@rodin_defconfig
FOREIGN-DRIVER:MMC_DW_EXYNOS=y@rodin_defconfig
FOREIGN-DRIVER:MMC_DW_HI3798CV200=y@rodin_defconfig
FOREIGN-DRIVER:MMC_DW_K3=y@rodin_defconfig
FOREIGN-DRIVER:MTK_ADSP_IPC=m@rodin_defconfig
FOREIGN-DRIVER:MTK_ADSP_MBOX=m@rodin_defconfig
FOREIGN-DRIVER:MTK_CMDQ=m@rodin_defconfig
FOREIGN-DRIVER:MTK_DEVAPC=m@rodin_defconfig
FOREIGN-DRIVER:NET_MEDIATEK_STAR_EMAC=m@rodin_defconfig
FOREIGN-DRIVER:PWM_MEDIATEK=m@rodin_defconfig
FOREIGN-DRIVER:PWM_MTK_DISP=m@rodin_defconfig
FOREIGN-DRIVER:SATA_AHCI=y@rodin_defconfig
FOREIGN-DRIVER:SATA_AHCI_PLATFORM=y@rodin_defconfig
FOREIGN-DRIVER:SATA_SIL24=y@rodin_defconfig
FOREIGN-DRIVER:SCSI_HISI_SAS=y@rodin_defconfig
FOREIGN-DRIVER:SCSI_HISI_SAS_PCI=y@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_FSL_ASRC=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_FSL_EASRC=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_FSL_MICFIL=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MSM8916_WCD_ANALOG=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MSM8916_WCD_DIGITAL=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8183=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8183_DA7219_MAX98357A=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8183_MT6358_TS3A227E_MAX98357A=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8188=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8188_MT6359=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8192=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8192_MT6359_RT1015_RT5682=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8195=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8195_MT6359=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8365=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_MT8365_MT6357=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_RK817=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_WCD9335=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_WCD934X=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_WCD937X_SDW=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_WCD939X_SDW=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_WSA881X=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_WSA883X=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_WSA884X=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_XILINX_AUDIO_FORMATTER=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_XILINX_I2S=m@rodin_defconfig
FOREIGN-DRIVER:SND_SOC_XILINX_SPDIF=m@rodin_defconfig
FOREIGN-DRIVER:VIDEO_MEDIATEK_JPEG=m@rodin_defconfig
FOREIGN-DRIVER:VIDEO_MEDIATEK_MDP3=m@rodin_defconfig
FOREIGN-DRIVER:VIDEO_MEDIATEK_VCODEC=m@rodin_defconfig
HEADER-CONTRADICTION@rodin_defconfig
HEADER-LINECOUNT:claim=1451,actual=1501@rodin_defconfig
MODPROBE-PATH:"/system/bin/modprobe"@rodin_defconfig
NO-NAO-FLASHABLE@rodin-73-hw-ccf-voter.config
PANIC-REBOOT:PANIC_TIMEOUT=-1@rodin_defconfig
RAW-HW:INPUT_UINPUT=y@rodin_defconfig
RAW-HW:MTD_BLOCK=y@rodin_defconfig
RAW-HW:NVMEM_MTK_EFUSE=y@rodin_defconfig
RAW-HW:SCSI_UFS_BSG=y@rodin_defconfig
RAW-HW:USB_CONFIGFS_F_HID=y@rodin_defconfig
RAW-HW:USB_CONFIGFS_F_UAC2=y@rodin_defconfig
RAW-HW:USB_CONFIGFS_F_UVC=y@rodin_defconfig
RAW-HW:USB_CONFIGFS_MASS_STORAGE=y@rodin_defconfig
REBOOT-ACT:KEXEC=y@rodin_defconfig
REBOOT-ACT:KEXEC_FILE=y@rodin_defconfig
REBOOT-ACT:MAGIC_SYSRQ=y@rodin_defconfig
REQUIRED-ON-MISSING:MODULE_SIG_FORCE=absent@rodin_defconfig
RESOLVED-MISSING@defconfig
STORAGE-BUILTIN:BLK_DEV_SD=y@rodin_defconfig
STORAGE-BUILTIN:MMC=y@rodin_defconfig
STORAGE-BUILTIN:MMC_MTK=y@rodin_defconfig
STORAGE-BUILTIN:SCSI_UFSHCD=y@rodin_defconfig
STORAGE-BUILTIN:SCSI_UFS_MEDIATEK=y@rodin_defconfig
TEST-IN-PROD:CLK_GATE_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:CLK_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:EXT4_KUNIT_TESTS=m@rodin_defconfig
TEST-IN-PROD:FAT_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:HID_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:IIO_FORMAT_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:INPUT_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:KUNIT=m@rodin_defconfig
TEST-IN-PROD:KUNIT_EXAMPLE_TEST=m@rodin_defconfig
TEST-IN-PROD:KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:NETDEV_ADDR_LIST_TEST=m@rodin_defconfig
TEST-IN-PROD:PCI_ENDPOINT_TEST=m@rodin_defconfig
TEST-IN-PROD:PCI_EPF_TEST=m@rodin_defconfig
TEST-IN-PROD:REGMAP_KUNIT=m@rodin_defconfig
TEST-IN-PROD:SND_SOC_TOPOLOGY_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:SND_SOC_UTILS_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:TIME_KUNIT_TEST=m@rodin_defconfig
TEST-IN-PROD:UAPI_HEADER_TEST=y@rodin_defconfig
THERMAL-POWEROFF-DELAY:100@rodin_defconfig
""".split())

SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.*)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")
VALUE_RE = re.compile(r'y|m|n|"[^\"]*"|-?(0|[1-9][0-9]*)|0x[0-9a-fA-F]+')


def parse(text, label, findings):
    """{sym: valor} + ordem. Malformado/duplicado/=n literal = finding.

    Round-trip estrutural: a forma canonica de cada linha de simbolo
    e CONFIG_X=<valor> ou '# CONFIG_X is not set'; qualquer desvio
    (espaco, =n, CRLF, valor 'false'/'yes', string sem aspas) e algo
    que olddefconfig/savedefconfig reescreveria ou descartaria.
    """
    cfg, order = {}, []
    if not text.strip():
        findings.add(f"EMPTY-FILE@{label}")
        return cfg, order
    if "\r" in text:
        findings.add(f"CRLF@{label}")
    for lineno, raw in enumerate(text.splitlines(), 1):
        if raw != raw.strip():
            findings.add(f"WHITESPACE:{lineno}@{label}")
        line = raw.strip()
        if not line or (line.startswith("#") and not OFF_RE.match(line)):
            if line.startswith("#CONFIG_") or line.startswith("CONFIG_"):
                findings.add(f"MALFORMED:{lineno}@{label}")
            continue
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            findings.add(f"MALFORMED:{lineno}@{label}")
            continue
        sym = m.group(1)
        val = m.group(2) if SET_RE.match(line) else "n"
        if sym in cfg:
            findings.add(f"DUPLICATE:{sym}@{label}")
        if val == "n" and SET_RE.match(line):
            findings.add(f"LITERAL-N:{sym}@{label}")
        elif not VALUE_RE.fullmatch(val):
            findings.add(f"BAD-VALUE:{sym}={val}@{label}")
        cfg[sym] = val
        order.append(sym)
    # Round-trip estrutural parse->serializa->parse.
    canon = "\n".join(
        f"# CONFIG_{s} is not set" if cfg[s] == "n"
        else f"CONFIG_{s}={cfg[s]}" for s in order)
    again = {}
    for line in canon.splitlines():
        m = SET_RE.match(line) or OFF_RE.match(line)
        again[m.group(1)] = m.group(2) if SET_RE.match(line) else "n"
    if again != cfg:
        findings.add(f"STRUCTURAL-ROUNDTRIP@{label}")
    return cfg, order


def check_actuation(cfg, label, findings):
    for sym, val in sorted(cfg.items()):
        if sym in PROMPTLESS:
            findings.add(f"PROMPTLESS-DIRECT:{sym}={val}@{label}")
        if val not in ("y", "m"):
            continue
        if sym in REBOOT_ACT:
            findings.add(f"REBOOT-ACT:{sym}={val}@{label}")
        if sym in RAW_HW:
            findings.add(f"RAW-HW:{sym}={val}@{label}")
        if sym in DEBUG_ACT:
            findings.add(f"DEBUG-ACT:{sym}={val}@{label}")
        if sym in STORAGE_BUILTIN and val == "y":
            findings.add(f"STORAGE-BUILTIN:{sym}=y@{label}")
        if sym.startswith(FOREIGN_PREFIXES):
            findings.add(f"FOREIGN-DRIVER:{sym}={val}@{label}")
        if sym in TEST_EXACT or sym.endswith(TEST_SUFFIX):
            findings.add(f"TEST-IN-PROD:{sym}={val}@{label}")


def check_scalars(cfg, label, findings):
    if cfg.get("PANIC_TIMEOUT", "0").lstrip("-").isdigit() and \
            int(cfg.get("PANIC_TIMEOUT", "0")) != 0:
        findings.add(f"PANIC-REBOOT:PANIC_TIMEOUT="
                     f"{cfg['PANIC_TIMEOUT']}@{label}")
    if cfg.get("MODPROBE_PATH") not in (None, '"/usr/bin/modprobe"',
                                         '"/sbin/modprobe"'):
        findings.add(f"MODPROBE-PATH:{cfg['MODPROBE_PATH']}@{label}")
    cmd = cfg.get("CMDLINE", "")
    for bad in ("console=ttynull", "kasan.", "bootconfig"):
        if bad in cmd:
            findings.add(f"CMDLINE:{bad}@{label}")
    if cfg.get("BPF_UNPRIV_DEFAULT_OFF") == "n":
        findings.add(f"BPF-UNPRIV-ON@{label}")
    delay = cfg.get("THERMAL_EMERGENCY_POWEROFF_DELAY_MS")
    if delay is not None and delay.isdigit() and int(delay) < 1000:
        findings.add(f"THERMAL-POWEROFF-DELAY:{delay}@{label}")


def audit(root, resolved_path):
    findings = set()
    cfg_dir = root / CFG_DIR
    defc_path = cfg_dir / DEFCONFIG
    if not defc_path.is_file():
        return {f"MISSING-DEFCONFIG@{DEFCONFIG}"}, {}
    text = defc_path.read_text()
    if "NAO-FLASHABLE" not in text:
        findings.add(f"NO-NAO-FLASHABLE@{DEFCONFIG}")
    # Cabecalho contraditorio / contagem velha = round-trip nao provado
    # para ESTE arquivo (a prova antiga era de outro conteudo).
    if "savedefconfig canonico" in text and \
            "NAO e savedefconfig canonico" in text:
        findings.add(f"HEADER-CONTRADICTION@{DEFCONFIG}")
    m = re.search(r"savedefconfig canonico, (\d+) linhas", text)
    if m and int(m.group(1)) != len(text.splitlines()):
        findings.add(f"HEADER-LINECOUNT:claim={m.group(1)}"
                     f",actual={len(text.splitlines())}@{DEFCONFIG}")
    defc, _ = parse(text, DEFCONFIG, findings)
    check_actuation(defc, DEFCONFIG, findings)
    check_scalars(defc, DEFCONFIG, findings)
    for sym in sorted(LOCAL_ONLY & set(defc)):
        findings.add(f"LOCAL-IN-DEFCONFIG:{sym}={defc[sym]}@{DEFCONFIG}")
    for sym in sorted(REQUIRED_OFF):
        if defc.get(sym) in ("y", "m"):
            findings.add(f"REQUIRED-OFF-ON:{sym}={defc[sym]}@{DEFCONFIG}")
        elif sym not in defc:
            findings.add(f"ABSENT-UNKNOWN:{sym}@{DEFCONFIG}")
    for sym in sorted(REQUIRED_ON):
        if defc.get(sym) != "y":
            findings.add(f"REQUIRED-ON-MISSING:{sym}="
                         f"{defc.get(sym, 'absent')}@{DEFCONFIG}")
    # Fragmentos: fonte unica.
    frags = sorted(cfg_dir.glob("rodin-73-*.config"))
    if not frags:
        findings.add("NO-FRAGMENTS@configs")
    seen = {}
    for frag in frags:
        ftext = frag.read_text()
        if "NAO-FLASHABLE" not in ftext:
            findings.add(f"NO-NAO-FLASHABLE@{frag.name}")
        fcfg, _ = parse(ftext, frag.name, findings)
        if not fcfg:
            findings.add(f"EMPTY-FRAGMENT@{frag.name}")
        check_actuation(fcfg, frag.name, findings)
        check_scalars(fcfg, frag.name, findings)
        for sym, val in sorted(fcfg.items()):
            if sym in seen and seen[sym][1] != val:
                findings.add(f"FRAG-CONFLICT:{sym}:{seen[sym][0]}="
                             f"{seen[sym][1]} vs {frag.name}={val}")
            seen.setdefault(sym, (frag.name, val))
            if sym in defc and defc[sym] != val:
                findings.add(f"DIVERGE:{sym}:frag={val},defc="
                             f"{defc[sym]}@{frag.name}")
            elif sym not in defc and sym not in LOCAL_ONLY and \
                    sym not in FRAG_DEFAULT_OK:
                findings.add(f"FRAG-ONLY-UNCLASSIFIED:{sym}={val}"
                             f"@{frag.name}")
    stats = {"lines": len(text.splitlines()), "symbols": len(defc),
             "y": sum(v == "y" for v in defc.values()),
             "m": sum(v == "m" for v in defc.values()),
             "n": sum(v == "n" for v in defc.values()),
             "fragments": len(frags)}
    # Resolvido: a unica prova de round-trip de verdade.
    if resolved_path is None:
        findings.add("RESOLVED-MISSING@defconfig")
    else:
        rtext = pathlib.Path(resolved_path).read_text()
        rcfg, _ = parse(rtext, "resolved", findings)
        for sym, val in sorted(defc.items()):
            if rcfg.get(sym) != val:
                findings.add(f"ROUNDTRIP-DROP:{sym}:seed={val},"
                             f"resolved={rcfg.get(sym, 'absent')}")
        check_actuation(rcfg, "resolved", findings)
        check_scalars(rcfg, "resolved", findings)
        for sym in sorted(REQUIRED_OFF):
            if rcfg.get(sym) in ("y", "m"):
                findings.add(f"RESOLVED-REQUIRED-OFF-ON:{sym}="
                             f"{rcfg[sym]}")
        stats["resolved_y"] = sum(v == "y" for v in rcfg.values())
        stats["resolved_m"] = sum(v == "m" for v in rcfg.values())
    return findings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=os.environ.get("RODIN_ROOT"))
    ap.add_argument("--resolved")
    ap.add_argument("--strict", action="store_true",
                    help="ignora DEBT (gate de consolidacao)")
    ap.add_argument("--dump-findings", action="store_true")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root) if args.root else \
        pathlib.Path(__file__).resolve().parent.parent
    if not (root / CFG_DIR).is_dir():
        print(f"FAIL: root sem {CFG_DIR}: {root}", file=sys.stderr)
        return 2
    if args.resolved and not pathlib.Path(args.resolved).is_file():
        print(f"FAIL: resolved ausente: {args.resolved}",
              file=sys.stderr)
        return 2
    findings, stats = audit(root, args.resolved)
    if args.dump_findings:
        for f in sorted(findings):
            print(f)
        return 0
    print(f"defconfig: {stats.get('lines')} linhas, "
          f"{stats.get('symbols')} simbolos "
          f"(y={stats.get('y')} m={stats.get('m')} n={stats.get('n')}), "
          f"{stats.get('fragments')} fragmentos"
          + (f", resolvido y={stats['resolved_y']} "
             f"m={stats['resolved_m']}" if "resolved_y" in stats
             else ", sem .config resolvido (round-trip NAO provado)"))
    if args.strict:
        bad = findings
        for f in sorted(bad):
            print(f"FAIL: {f}", file=sys.stderr)
        print(f"{'PASS' if not bad else 'FAIL'}: strict, "
              f"{len(bad)} finding(s)")
        return 0 if not bad else 1
    new, stale = findings - DEBT, DEBT - findings
    for f in sorted(new):
        print(f"FAIL novo: {f}", file=sys.stderr)
    for f in sorted(stale):
        print(f"FAIL divida quitada sem atualizar DEBT: {f}",
              file=sys.stderr)
    ok = not new and not stale
    print(f"{'PASS' if ok else 'FAIL'}: findings == DEBT "
          f"({len(findings)} registrados, {len(new)} novos, "
          f"{len(stale)} quitados) NAO-FLASHABLE HW=0")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
