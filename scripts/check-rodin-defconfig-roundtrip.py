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
local build machine (nunca editar savedefconfig na mao).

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
    # Caca2: familias que escapavam (12 pins ligados medidos).
    "XILINX_", "ALTERA_", "SERIAL_XILINX", "SERIAL_FSL_",
    "SERIAL_SPRD", "FPGA_MGR_ALTERA",
    "SND_SOC_MT81", "SND_SOC_MT83", "SND_SOC_FSL_", "SND_SOC_XILINX_",
    "SND_SOC_MSM", "SND_SOC_WCD", "SND_SOC_WSA", "SND_SOC_RK", "SOUNDWIRE",
    "VIDEO_MEDIATEK_", "DRM_MEDIATEK", "MTK_ADSP_", "MTK_CMDQ",
    "MTK_DEVAPC", "NET_MEDIATEK_", "DWMAC_MEDIATEK", "SCSI_HISI_",
    "MMC_DW_EXYNOS", "MMC_DW_HI3798", "MMC_DW_K3", "MMC_ARMMMCI",
    "SATA_", "PWM_MEDIATEK", "PWM_MTK_", "MEDIATEK_MT6359_AUXADC",
    # SPI estrangeiro (lane1826): rodin so descreve spi1/2/3
    # mediatek,mt6899-spi (disabled); controladores de outro SoC
    # e clientes SPI sem no (MMC/CrOS-EC/TPM/slave) = foreign.
    # SPI_MT65XX/TOUCHSCREEN_GOODIX_BERLIN_SPI ficam de fora.
    "SPI_CADENCE", "SPI_DESIGNWARE", "SPI_DW_", "SPI_MTK_NOR",
    "SPI_PL022", "SPI_XILINX", "SPI_ZYNQMP", "SPI_SLAVE",
    "MMC_SPI", "CROS_EC_SPI", "TCG_TIS_SPI",
    "ATA_",
    "MEDIATEK_MT6577_AUXADC",
    # SAS/RAID/AHCI/PATA estrangeiros: prefixo proprio (MEGARAID_/AHCI_/
    # PATA_ nao casam SATA_; MPT3SAS/SAS_ATA nao casam SCSI_HISI_).
    "MEGARAID_", "AHCI_", "PATA_", "SCSI_MPT3SAS", "SCSI_SAS_ATA",
    "DRM_ETNAVIV", "DRM_LIMA",
    "DRM_NOUVEAU",
    "INTERCONNECT",
)
# Exatos sem prefixo seguro ("ATA" pegaria ATALK): familia ATA inteira.
# Lane09 coord4: UFS PCI (rodin e plataforma MTK), VKMS virtual e
# touch ELAN (rodin e Goodix/Focaltech) ligados sem registro.
FOREIGN_EXACT = frozenset({"ATA", "SCSI_SAS_ATA", "SCSI_UFSHCD_PCI",
                           "DRM_VKMS", "I2C_HID_OF_ELAN"})
# Superficie QEMU-virt herdada no defconfig de producao: nao e peca
# do rodin (MT6899), alguns =y (rede/fs/console). Conjunto exato com
# valor, igual FOREIGN_CODEC: flip/delecao sem DEBT reprova; quitar
# = tirar do defconfig+seed-off e daqui no mesmo commit (HW=0).
FOREIGN_QEMU = {
    "VIRTIO_VSOCKETS": "m", "NET_9P": "m", "NET_9P_VIRTIO": "m",
    "VIRTIO_BLK": "m", "VIRTIO_NET": "y", "SERIAL_AMBA_PL011": "y",
    "SERIAL_AMBA_PL011_CONSOLE": "y", "VIRTIO_CONSOLE": "m",
    "HW_RANDOM_VIRTIO": "y", "DRM_SIMPLEDRM": "y",
    "VIRTIO_PCI": "m", "VIRTIO_BALLOON": "m", "VIRTIO_MMIO": "y",
    "VIRTIO_FS": "y",
}
# Lane1916: codec/machine SND_SOC estrangeiro residual. Os prefixos
# acima cobrem MT81/MT83/FSL/XILINX/MSM/WCD/WSA/RK (20 pins =m), mas
# 29 pins escapavam sem espelho no DEBT nem em checker nenhum:
# codecs AK/DA/ES/GTM/MAX/NAU/RT/TAS/TLV/WM, SIMPLE_*, USB e o SOF
# de outro SoC (SOF_MT8186/MT8195 fogem do prefixo SND_SOC_MT81).
# Nenhum e a peca do rodin (AFE MT6899 + codec MT6368 seguem off,
# zero playback DL0/FS19xx). Conjunto exato com valor: pin novo,
# flip =m->=y ou pin apagado de um espelho reprova; quitar = tirar
# dos 2 espelhos (defconfig+seed-off) e daqui no mesmo commit.
FOREIGN_CODEC = {
    "SND_SOC_AK4613": "m", "SND_SOC_AK4619": "m",
    "SND_SOC_DA7213": "m", "SND_SOC_ES7134": "m",
    "SND_SOC_ES7241": "m", "SND_SOC_ES8316": "m",
    "SND_SOC_ES8328_I2C": "m", "SND_SOC_GTM601": "m",
    "SND_SOC_MAX98090": "m", "SND_SOC_NAU8822": "m",
    "SND_SOC_RT5640": "m", "SND_SOC_RT5659": "m",
    "SND_SOC_SIMPLE_AMPLIFIER": "m", "SND_SOC_SIMPLE_MUX": "m",
    "SND_SOC_SOF_MT8186": "m", "SND_SOC_SOF_MT8195": "m",
    "SND_SOC_SOF_MTK_TOPLEVEL": "y", "SND_SOC_SOF_OF": "m",
    "SND_SOC_SOF_TOPLEVEL": "y", "SND_SOC_TAS2552": "m",
    "SND_SOC_TAS571X": "m", "SND_SOC_TLV320AIC32X4_I2C": "m",
    "SND_SOC_TLV320AIC3X_I2C": "m", "SND_SOC_USB": "m",
    "SND_SOC_WM8524": "m", "SND_SOC_WM8904": "m",
    "SND_SOC_WM8960": "m", "SND_SOC_WM8962": "m",
    "SND_SOC_WM8978": "m",
}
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
MTK_CCCI_MT6899 TOUCHSCREEN_GOODIX_GT9916R VIDEO_MT6899_RODIN_CAMERA
INPUT_RODIN_FINGERPRINT RODIN_CONNSYS_NMEA
DRM_MEDIATEK_DISP_DSC_MT6899 SND_SOC_MT6368_CODEC_RODIN
SND_SOC_AW882XX_AMP_RODIN SND_SOC_MT6899_MT6363_RODIN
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
# Lote0417: DEVMEM faltava aqui (DEVKMEM/PROC_KCORE ja estavam):
# default y no vanilla (MMU), entao apagar o pin off explicito dos
# 2 espelhos passava rc=0 e o olddefconfig ligava /dev/mem.
REQUIRED_OFF = frozenset("""
DEVMEM DEVKMEM PROC_KCORE MODULE_FORCE_LOAD KGDB KDB PERF_EVENTS UPROBES
FUNCTION_TRACER GPIO_SYSFS
KUNIT UAPI_HEADER_TEST PCI_ENDPOINT
RMNET WWAN NET_VENDOR_MEDIATEK NET_MEDIATEK_STAR_EMAC DWMAC_MEDIATEK
USB_NET_DRIVERS USB_USBNET
""".split())
# Valores escalares perigosos/errados p/ Arch HW=0.
# PANIC_TIMEOUT<0: reboot imediato no panic. MODPROBE_PATH Android.
# CMDLINE: console=ttynull (sem console), kasan.* sem KASAN.
# BPF_UNPRIV_DEFAULT_OFF=n explicito: BPF nao-privilegiado ligado.
# THERMAL_EMERGENCY_POWEROFF_DELAY_MS pequeno: poweroff termico sem
# sensor provado. MODULE_SIG sem _FORCE provado: modulo sem
# assinatura carrega (ausencia do _FORCE entra via REQUIRED_ON).
REQUIRED_ON = frozenset("MODULE_SIG_FORCE".split())

# Divida exata da base auditada (lane1916 re-mediu 7f75f7fa: 1470
# linhas/1420 simb.; +29 FOREIGN-CODEC e 9 findings que o checker
# orfao ja tinha fora do DEBT, registrados sem tocar config).
# Gerada por --dump-findings e conferida a mao; ver docs/AUDIT.md.
DEBT = frozenset("""
DEBUG-ACT:DYNAMIC_DEBUG_CORE=y@rodin_defconfig
DEBUG-ACT:IKCONFIG_PROC=y@rodin_defconfig
DEBUG-ACT:IKHEADERS=m@rodin_defconfig
DEBUG-ACT:KPROBES=y@rodin_defconfig
EMPTY-FRAGMENT@rodin-73-hw-ccf-voter.config
FRAG-ONLY-UNCLASSIFIED:WLAN=n@rodin-73-connsys.config
FOREIGN-DRIVER:DRM_MEDIATEK=m@rodin_defconfig
FOREIGN-DRIVER:DRM_VKMS=m@rodin_defconfig
FOREIGN-DRIVER:I2C_HID_OF_ELAN=m@rodin_defconfig
FOREIGN-DRIVER:MTK_DEVAPC=m@rodin_defconfig
FOREIGN-DRIVER:MTK_DEVAPC=m@rodin-73-emi-mpu.config
FOREIGN-DRIVER:SCSI_UFSHCD_PCI=y@rodin_defconfig
LOCAL-IN-DEFCONFIG:ARM_MEDIATEK_CPUFREQ_HW=m@rodin_defconfig
LOCAL-IN-DEFCONFIG:DRM_MEDIATEK_DSI_MT6899=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:LEDS_AW21024=m@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_APUSYS_MDLA_SUPPORT=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_APUSYS_SUPPORT=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_APUSYS_VPU=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_COMBO=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_COMBO_CHIP_CONSYS_6899=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_CONNSYS_MT6899=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_MT6899_LVTS_THERMAL=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_SCPSYS_PM_DOMAINS=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_SCP_MT6899=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:MTK_SENINF=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:PHY_MTK_MIPI_DPHY_MT6899=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:TOUCHSCREEN_FOCALTECH_FT3683G=m@rodin_defconfig
LOCAL-IN-DEFCONFIG:VIDEO_MTK_CAMSYS=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:VIDEO_MT6899_RODIN_CAMERA=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:INPUT_RODIN_FINGERPRINT=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:RODIN_CONNSYS_NMEA=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:TOUCHSCREEN_GOODIX_GT9916R=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:DRM_MEDIATEK_DISP_DSC_MT6899=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:SND_SOC_AW882XX_AMP_RODIN=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:SND_SOC_MT6368_CODEC_RODIN=n@rodin_defconfig
LOCAL-IN-DEFCONFIG:SND_SOC_MT6899_MT6363_RODIN=n@rodin_defconfig
NO-NAO-FLASHABLE@rodin-73-hw-ccf-voter.config
RAW-HW:INPUT_UINPUT=y@rodin_defconfig
RAW-HW:USB_CONFIGFS_F_HID=y@rodin-73-usb.config
RAW-HW:USB_CONFIGFS_F_HID=y@rodin_defconfig
RAW-HW:USB_CONFIGFS_MASS_STORAGE=y@rodin-73-usb.config
RAW-HW:USB_CONFIGFS_MASS_STORAGE=y@rodin_defconfig
RESOLVED-MISSING@defconfig
STORAGE-BUILTIN:MMC=y@rodin_defconfig
STORAGE-BUILTIN:MMC_MTK=y@rodin_defconfig
STORAGE-BUILTIN:SCSI_UFSHCD=y@rodin_defconfig
FOREIGN-QEMU:DRM_SIMPLEDRM=y@rodin_defconfig
FOREIGN-QEMU:HW_RANDOM_VIRTIO=y@rodin_defconfig
FOREIGN-QEMU:NET_9P=m@rodin_defconfig
FOREIGN-QEMU:NET_9P_VIRTIO=m@rodin_defconfig
FOREIGN-QEMU:SERIAL_AMBA_PL011=y@rodin_defconfig
FOREIGN-QEMU:SERIAL_AMBA_PL011_CONSOLE=y@rodin_defconfig
FOREIGN-QEMU:VIRTIO_BALLOON=m@rodin_defconfig
FOREIGN-QEMU:VIRTIO_BLK=m@rodin_defconfig
FOREIGN-QEMU:VIRTIO_CONSOLE=m@rodin_defconfig
FOREIGN-QEMU:VIRTIO_FS=y@rodin_defconfig
FOREIGN-QEMU:VIRTIO_MMIO=y@rodin_defconfig
FOREIGN-QEMU:VIRTIO_NET=y@rodin_defconfig
FOREIGN-QEMU:VIRTIO_PCI=m@rodin_defconfig
FOREIGN-QEMU:VIRTIO_VSOCKETS=m@rodin_defconfig
""".split())

SET_RE = re.compile(r"^CONFIG_([A-Za-z0-9_]+)=(.*)$")  # MT76x* minusculos
OFF_RE = re.compile(r"^# CONFIG_([A-Za-z0-9_]+) is not set$")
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
    # Fronteiras exoticas alem do \r (\f \v \x85 \x1c-\x1e
    # U+2028/29): splitlines separa, kconfig (fgets por \n) le
    # uma linha so e ignora o pin -- unset forjado passava aqui,
    # no censo e na fonte-unica. BOM no inicio de linha idem.
    for m in re.finditer(r"[\v\f\x1c\x1d\x1e\x85\u2028\u2029]",
                         text):
        findings.add(
            f"FRONTEIRA-EXOTICA:"
            f"{text.count(chr(10), 0, m.start()) + 1}@{label}")
    if text.startswith("\ufeff") or "\n\ufeff" in text:
        findings.add(f"BOM@{label}")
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
        if sym in FOREIGN_EXACT or sym.startswith(FOREIGN_PREFIXES):
            findings.add(f"FOREIGN-DRIVER:{sym}={val}@{label}")
        elif sym in FOREIGN_QEMU:
            findings.add(f"FOREIGN-QEMU:{sym}={val}@{label}")
        elif sym in FOREIGN_CODEC:
            findings.add(f"FOREIGN-CODEC:{sym}={val}@{label}")
        elif sym.startswith("SND_SOC_"):
            # Codec/machine novo fora do canon exato: estrangeiro
            # ate prova contraria (HW=0, zero playback).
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
    if re.search(r"(?<!NAO e )savedefconfig canonico", text) and \
            "NAO e savedefconfig canonico" in text:
        findings.add(f"HEADER-CONTRADICTION@{DEFCONFIG}")
    m = re.search(r"(?:savedefconfig canonico|seed), (\d+) linhas", text)
    if m and int(m.group(1)) != len(text.splitlines()):
        findings.add(f"HEADER-LINECOUNT:claim={m.group(1)}"
                     f",actual={len(text.splitlines())}@{DEFCONFIG}")
    defc, defc_order = parse(text, DEFCONFIG, findings)
    # Claim (N =y, N =m) do header: contagem velha = FAIL (antes
    # so a de linhas era conferida; 999 =y passava em silencio).
    ym = re.search(r"\((\d+) =y, (\d+) =m\)", text)
    if ym:
        ay = sum(v == "y" for v in defc.values())
        am = sum(v == "m" for v in defc.values())
        if (int(ym.group(1)), int(ym.group(2))) != (ay, am):
            findings.add(f"HEADER-YM:claim={ym.group(1)}y/{ym.group(2)}m"
                         f",actual={ay}y/{am}m@{DEFCONFIG}")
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
    # Lane1916: seed-off.config e o 2o espelho do defconfig, mas o
    # roundtrip nunca o lia: pin SND_SOC apagado/flipado so nele
    # passava sem espelho. Lote0391: o espelho so cobria SND_SOC*;
    # flip n->y so no seed de KEXEC/MAGIC_SYSRQ/DEVMEM/KGDB passava
    # rc=0 (actuacao/scalars nunca rodam no seed). O header do seed
    # declara simbolos/valores/ordem identicos ao defconfig, entao
    # o espelho conferido e o arquivo inteiro, nao um prefixo.
    seed_path = cfg_dir / "seed-off.config"
    if seed_path.is_file():
        seed_text = seed_path.read_text()
        if "NAO-FLASHABLE" not in seed_text:
            findings.add("NO-NAO-FLASHABLE@seed-off.config")
        # Caca-1050 lane05: header contraditorio/contagem velha
        # so no espelho seed-off passava (guarda acima so lia o
        # defconfig); seed e gerado, entao claim aqui = drift.
        if "savedefconfig canonico" in seed_text and \
                "NAO e savedefconfig canonico" in seed_text:
            findings.add("HEADER-CONTRADICTION@seed-off.config")
        m = re.search(r"savedefconfig canonico, (\d+) linhas",
                      seed_text)
        if m and int(m.group(1)) != len(seed_text.splitlines()):
            findings.add(f"HEADER-LINECOUNT:claim={m.group(1)}"
                         f",actual={len(seed_text.splitlines())}"
                         "@seed-off.config")
        seed, seed_order = parse(seed_text, "seed-off.config",
                                 findings)
        for sym in sorted(set(defc) | set(seed)):
            if defc.get(sym) != seed.get(sym):
                code = ("SND-MIRROR" if sym.startswith("SND_SOC")
                        else "SEED-MIRROR")
                findings.add(
                    f"{code}:{sym}:defc="
                    f"{defc.get(sym, 'absent')},seed="
                    f"{seed.get(sym, 'absent')}@seed-off.config")
        if seed == defc and seed_order != defc_order:
            findings.add("SEED-MIRROR-ORDER@seed-off.config")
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
