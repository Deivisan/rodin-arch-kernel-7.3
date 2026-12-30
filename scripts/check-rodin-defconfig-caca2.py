#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate caca-erros rodada2 defconfig/fragmentos rodin 7.3. HW=0.

Fecha furos medidos na arvore staged (main 8072df3 + index):
 1. Estrangeiro ligado escapando dos prefixos do roundtrip
    (XILINX_/ALTERA_/SERIAL_FSL_/SERIAL_SPRD nao casavam):
    12 pins =y/=m sem peca no MT6899. Token de vendor alheio
    ligado em defconfig/seed/fragmento = FAIL.
 2. Drift seed: seed-off e espelho, mas o regen tolerava
    simbolo so-no-defconfig (MTK_WIFI_BT_MT6899=n). Aqui a
    diferenca simetrica e o valor tem que ser zero.
 3. Fragmento orfao: todo rodin-73-*.config tem que estar no
    registro docs/real/73-defconfig-fragmentos.md e vice-versa;
    fragmento sem simbolo so com marca comment-only no registro.
 4. Pin duplicado entre fragmentos: conjunto exato BASELINE_DUP
    (184 simbolos medidos em 1c08693, espelhos concordantes;
    os 10 de audio-machine-gate/watchdog-mt6899 sao pins off
    exigidos pelos checkers donos -- deduplicar quebraria o
    gate dono, prova no registro de fragmentos).
    Duplicar pin novo, trocar um duplicado por outro mantendo a
    contagem, ou conflito de valor = FAIL sempre.
 5. Header drift: toda declaracao "(N =y, M =m)"/"canonico, N
    linhas" tem que bater com o medido (duplicar header certo
    nao esconde um segundo errado).
 6. Rodada3: duplicado/conflito no mesmo arquivo, linha quase-pin
    (caixa baixa, "#CONFIG_X=...", espaco inicial, quase-not-set)
    e estrangeiro com valor nao-n (="y"/numero) = FAIL; registro
    so vale bullet exato "- rodin-73-x.config" (mencao em prosa/
    comentario HTML nao registra, "NAO comment-only" nao marca,
    bullet duplicado = FAIL); fragmento divergindo do defconfig/
    seed = FAIL neste gate, nao so nos vizinhos.
 7. Canonico ausente/vazio: apagar ou truncar defconfig E seed
    juntos zerava drift/header e passava so com os fragmentos
    (medido lote 0389); ausente ou sem simbolo = FAIL. Idem
    quase-not-set com espaco inicial, que escapava do NEAR_PIN
    (so a forma =... aceitava indentacao).
 8. Caixa mista: islower() so pegava sufixo todo minusculo;
    CONFIG_Input=y no defconfig+seed passava (simbolo kconfig
    e case-sensitive: pin canonico some, fragmento nao diverge
    porque o simbolo saiu dos pins, header conta o =y igual).
    Minuscula so vale no padrao real digito-x-digito
    (MT76x0U/MT76x2E/MT76x2U); qualquer outra = FAIL.

audit() e puro (dict nome->texto) p/ mutante em memoria, sem
tempfile. Uso: [--root .] [--self-test]. Exit 0 PASS, 1 FAIL, 2 IO.
NAO-FLASHABLE, HW=0, sem flash/reboot/UFS.
"""
import argparse
import collections
import pathlib
import re
import sys

CFG = "arch/arm64/configs"
REGISTRY = "docs/real/73-defconfig-fragmentos.md"
SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.*)$")  # MT76x0U real tem caixa mista
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")
FOREIGN_TOKENS = ("XILINX", "ALTERA", "SERIAL_FSL_", "SERIAL_SPRD",
                  "QCOM", "QUALCOMM", "EXYNOS", "TEGRA", "SUNXI",
                  "ROCKCHIP", "RENESAS", "HISILICON", "UNISOC",
                  "ZYNQ", "VERSAL", "SIFIVE", "STARFIVE")
BASELINE_DUP = frozenset(
    "CONFIG_ACPI_CPPC_CPUFREQ CONFIG_ARM_MEDIATEK_CCI_DEVFREQ "
    "CONFIG_ARM_MEDIATEK_CPUFREQ CONFIG_ARM_MEDIATEK_CPUFREQ_HW "
    "CONFIG_ARM_PSCI_CPUIDLE CONFIG_ARM_SCMI_CPUFREQ "
    "CONFIG_ARM_SCPI_CPUFREQ CONFIG_BACKLIGHT_LP855X "
    "CONFIG_BACKLIGHT_QCOM_WLED CONFIG_BATTERY_BQ27XXX "
    "CONFIG_BATTERY_BQ27XXX_I2C CONFIG_BATTERY_MT6899_CHARGER "
    "CONFIG_BPF_LIRC_MODE2 CONFIG_BT CONFIG_BT_HCIBTSDIO "
    "CONFIG_BT_HCIBTUSB CONFIG_BT_HCIBTUSB_MTK CONFIG_BT_HCIUART "
    "CONFIG_BT_HCIUART_BCM CONFIG_BT_HCIUART_LL CONFIG_BT_HCIUART_MRVL "
    "CONFIG_BT_HCIUART_QCA CONFIG_BT_HIDP CONFIG_BT_LEDS CONFIG_BT_MRVL "
    "CONFIG_BT_MRVL_SDIO CONFIG_BT_NXPUART CONFIG_BT_RFCOMM "
    "CONFIG_BT_RFCOMM_TTY CONFIG_CEC_CORE CONFIG_CFG80211 "
    "CONFIG_CHARGER_MANAGER CONFIG_CMA CONFIG_COMMON_CLK_CS2000_CP "
    "CONFIG_COMMON_CLK_MT6899 CONFIG_COMMON_CLK_PWM "
    "CONFIG_COMMON_CLK_RS9_PCIE CONFIG_COMMON_CLK_SCMI "
    "CONFIG_COMMON_CLK_SCPI CONFIG_COMMON_CLK_VC3 CONFIG_COMMON_CLK_VC5 "
    "CONFIG_COMMON_CLK_XLNX_CLKWZRD CONFIG_CPUFREQ_DT "
    "CONFIG_CPUFREQ_DT_PLATDEV CONFIG_CPU_FREQ "
    "CONFIG_CPU_FREQ_GOV_SCHEDUTIL CONFIG_CPU_FREQ_GOV_USERSPACE "
    "CONFIG_CPU_IDLE CONFIG_CPU_IDLE_GOV_MENU CONFIG_CPU_IDLE_GOV_TEO "
    "CONFIG_CPU_IDLE_THERMAL CONFIG_CPU_THERMAL "
    "CONFIG_CROS_KBD_LED_BACKLIGHT CONFIG_DEVFREQ_GOV_PERFORMANCE "
    "CONFIG_DEVFREQ_GOV_POWERSAVE CONFIG_DEVFREQ_GOV_USERSPACE "
    "CONFIG_DEVFREQ_THERMAL CONFIG_DMA_CMA CONFIG_DRM_LIMA "
    "CONFIG_DRM_PANFROST CONFIG_DRM_PANTHOR CONFIG_DTPM CONFIG_DTPM_CPU "
    "CONFIG_DTPM_DEVFREQ CONFIG_EXTCON_PTN5150 CONFIG_EXTCON_USBC_CROS_EC "
    "CONFIG_EXTCON_USB_GPIO CONFIG_IDLE_INJECT "
    "CONFIG_IIO_FORMAT_KUNIT_TEST CONFIG_INPUT_TOUCHSCREEN "
    "CONFIG_INTERCONNECT CONFIG_INTERCONNECT_MTK "
    "CONFIG_INTERCONNECT_MTK_DVFSRC_EMI CONFIG_IR_GPIO_CIR "
    "CONFIG_KEYBOARD_GPIO CONFIG_KEYBOARD_GPIO_POLLED CONFIG_KEYBOARD_MTK_PMIC CONFIG_LIRC CONFIG_MAC80211 "
    "CONFIG_MAC80211_LEDS CONFIG_MAILBOX CONFIG_MEDIA_CAMERA_SUPPORT "
    "CONFIG_MEDIA_SUPPORT CONFIG_MEDIATEK_WATCHDOG "
    "CONFIG_MFD_MT6375_RODIN CONFIG_MTK_GZVM "
    "CONFIG_MTK_MT6899_LVTS_THERMAL CONFIG_MTK_SCP "
    "CONFIG_MTK_SCPSYS_PM_DOMAINS CONFIG_MTK_SCP_MT6899 CONFIG_OPTEE "
    "CONFIG_PCI CONFIG_PCIE_ALTERA CONFIG_PCIE_ALTERA_MSI "
    "CONFIG_PCIE_DW_PLAT_EP CONFIG_PCIE_KIRIN CONFIG_PCIE_MEDIATEK "
    "CONFIG_PCIE_MEDIATEK_GEN3 CONFIG_PCIE_XILINX CONFIG_PCI_HISI "
    "CONFIG_PCI_HOST_THUNDER_ECAM CONFIG_PCI_HOST_THUNDER_PEM "
    "CONFIG_PCI_XGENE CONFIG_PHY_MTK_DP CONFIG_PHY_MTK_HDMI CONFIG_PM "
    "CONFIG_PM_GENERIC_DOMAINS CONFIG_PM_OPP CONFIG_POWERCAP "
    "CONFIG_POWER_SUPPLY CONFIG_PSTORE CONFIG_PSTORE_CONSOLE "
    "CONFIG_PSTORE_PMSG CONFIG_PSTORE_RAM CONFIG_RC_CORE "
    "CONFIG_RC_DECODERS CONFIG_RC_DEVICES CONFIG_RC_MAP CONFIG_REMOTEPROC "
    "CONFIG_REMOTEPROC_CDEV CONFIG_RMNET CONFIG_RPMSG CONFIG_RPMSG_CHAR "
    "CONFIG_RPMSG_CTRL CONFIG_RPMSG_QCOM_GLINK "
    "CONFIG_SND CONFIG_SND_AUDIO_GRAPH_CARD "
    "CONFIG_SND_AUDIO_GRAPH_CARD2 "
    "CONFIG_SND_SIMPLE_CARD CONFIG_SND_SOC "
    "CONFIG_SND_SOC_AW882XX_AMP_RODIN "
    "CONFIG_SND_SOC_MT6368_CODEC_RODIN CONFIG_SND_SOC_MT6899_AFE "
    "CONFIG_SND_SOC_MT6899_MT6363_RODIN CONFIG_SOUND "
    "CONFIG_SPI_DW_DMA "
    "CONFIG_TCG_TIS_SPI CONFIG_TCG_TIS_SPI_CR50 CONFIG_TEE "
    "CONFIG_THERMAL_EMULATION CONFIG_THERMAL_GOV_BANG_BANG "
    "CONFIG_THERMAL_GOV_POWER_ALLOCATOR CONFIG_THERMAL_GOV_STEP_WISE "
    "CONFIG_THERMAL_GOV_USER_SPACE CONFIG_THERMAL_NETLINK "
    "CONFIG_THERMAL_OF CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G "
    "CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH CONFIG_TOUCHSCREEN_GOODIX "
    "CONFIG_TOUCHSCREEN_GOODIX_BERLIN_I2C "
    "CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI CONFIG_TRUSTED_KEYS_TEE "
    "CONFIG_TYPEC_DP_ALTMODE CONFIG_TYPEC_FUSB302 CONFIG_TYPEC_HD3SS3220 "
    "CONFIG_TYPEC_MT6360 CONFIG_TYPEC_MUX_FSA4480 "
    "CONFIG_TYPEC_MUX_GPIO_SBU CONFIG_TYPEC_MUX_IT5205 "
    "CONFIG_TYPEC_MUX_NB7VPQ904M CONFIG_TYPEC_MUX_PS883X "
    "CONFIG_TYPEC_MUX_PTN36502 CONFIG_TYPEC_MUX_WCD939X_USBSS "
    "CONFIG_TYPEC_RT1711H CONFIG_TYPEC_TCPCI CONFIG_TYPEC_TCPCI_MAXIM "
    "CONFIG_TYPEC_TCPM CONFIG_TYPEC_TPS6598X CONFIG_TYPEC_UCSI "
    "CONFIG_USB_CONFIGFS_F_MIDI CONFIG_USB_CONFIGFS_F_UAC2 "
    "CONFIG_USB_DWC2 CONFIG_USB_DWC3 CONFIG_VIDEO_DEV "
    "CONFIG_VIDEO_MEDIATEK_JPEG CONFIG_VIDEO_MEDIATEK_MDP3 "
    "CONFIG_VIDEO_MEDIATEK_VCODEC CONFIG_VIDEO_MEDIATEK_VPU "
    "CONFIG_VIDEO_V4L2 CONFIG_WATCHDOG "
    "CONFIG_WATCHDOG_HANDLE_BOOT_ENABLED CONFIG_WATCHDOG_NOWAYOUT "
    "CONFIG_WWAN CONFIG_WWAN_DEBUGFS "
    .split())  # conjunto exato medido em 1c08693 (64 fragmentos)


NEAR_PIN = re.compile(
    r"^\s*#?\s*CONFIG_[A-Za-z0-9_]+\s*=|^\s*#\s*CONFIG_[A-Za-z0-9_]+"
    r"\s+is\s+not\s+set|^CONFIG_[a-z0-9_]+=")


def parse(text, name="?", findings=None):
    out = {}
    if findings is not None and text and not text.endswith("\n"):
        # Idem parser compartilhado: sem \n final o kconfig e o
        # `while read` do mini-build descartam a ultima linha.
        findings.append(f"{name}: sem newline final (ultima linha "
                        "invisivel ao kconfig/mini-build)")
    for lineno, line in enumerate(text.splitlines(), 1):
        m, u = SET.match(line), UNSET.match(line)
        if m or u:
            sym = (m or u).group(1)
            val = m.group(2) if m else "n"
            if findings is not None and any(
                    c.islower() for c in re.sub(
                        r"(?<=\d)x(?=\d)", "", sym[7:])):
                findings.append(f"{name}:{lineno} quase-pin caixa "
                                f"baixa/mista {sym} (canonico e "
                                "maiusculo; minuscula so digito-x-"
                                "digito tipo MT76x0U)")
            if sym in out and findings is not None:
                kind = "duplicado" if out[sym] == val else "conflito"
                findings.append(f"{name}:{lineno} {kind}-no-arquivo "
                                f"{sym}={val} (antes ={out[sym]})")
            out[sym] = val
        elif NEAR_PIN.match(line) and findings is not None:
            findings.append(f"{name}:{lineno} quase-pin malformado "
                            f"{line!r} (caixa/comentario/espaco nao "
                            "esconde pin)")
    return out


def audit(files, registry, baseline_dup=BASELINE_DUP):
    """files: {basename: texto} de arch/arm64/configs."""
    findings = []
    parsed = {name: parse(text, name, findings)
              for name, text in files.items()}
    for name in ("rodin_defconfig", "seed-off.config"):
        if name not in files:
            findings.append(f"canonico-ausente {name} (apagar os "
                            "dois nao zera o gate)")
        elif not parsed[name]:
            findings.append(f"canonico-vazio {name} sem simbolo "
                            "(truncar os dois nao zera o gate)")
    for name, syms in sorted(parsed.items()):
        for sym, val in sorted(syms.items()):
            if val != "n" and any(t in sym.upper() for t in FOREIGN_TOKENS):
                findings.append(f"estrangeiro-ligado {sym}={val}@{name}")
    defc = parsed.get("rodin_defconfig", {})
    seed = parsed.get("seed-off.config", {})
    for sym in sorted(set(defc) ^ set(seed)):
        onde = "defconfig" if sym in defc else "seed-off"
        findings.append(f"drift-seed {sym} so-no-{onde}")
    for sym in sorted(set(defc) & set(seed)):
        if defc[sym] != seed[sym]:
            findings.append(f"drift-seed {sym} defconfig={defc[sym]} "
                            f"seed={seed[sym]}")
    for name in ("rodin_defconfig", "seed-off.config"):
        text, syms = files.get(name, ""), parsed.get(name, {})
        for m in re.finditer(r"\((\d+) =y, (\d+) =m\)", text):
            if (int(m.group(1)), int(m.group(2))) != (
                    sum(v == "y" for v in syms.values()),
                    sum(v == "m" for v in syms.values())):
                findings.append(f"header-drift {name} declara "
                                f"{m.group(1)}y/{m.group(2)}m")
        for m in re.finditer(r"canonico, (\d+) linhas", text):
            if int(m.group(1)) != len(text.splitlines()):
                findings.append(f"header-drift {name} declara "
                                f"{m.group(1)} linhas, real "
                                f"{len(text.splitlines())}")
    frags = {n: s for n, s in parsed.items()
             if n.startswith("rodin-73-") and n.endswith(".config")}
    reg = {}
    for line in registry.splitlines():
        m = re.match(r"^- (rodin-73-[a-z0-9-]+\.config)"
                     r"( comment-only \(.*\))?$", line)
        if m:
            if m.group(1) in reg:
                findings.append(f"registro-duplicado {m.group(1)}")
            reg[m.group(1)] = m.group(2) or ""
        elif line.startswith("- rodin-73-"):
            findings.append(f"registro-malformado {line!r} (bullet "
                            "exato; negacao/prosa nao registra)")
    for name in sorted(set(frags) - set(reg)):
        findings.append(f"fragmento-orfao {name} fora do registro")
    for name in sorted(set(reg) - set(frags)):
        findings.append(f"registro-fantasma {name} sem arquivo")
    for name, syms in sorted(frags.items()):
        if not syms and "comment-only" not in reg.get(name, ""):
            findings.append(f"fragmento-vazio {name} sem marca "
                            "comment-only")
    where = collections.defaultdict(list)
    for name, syms in frags.items():
        for sym, val in syms.items():
            where[sym].append((name, val))
    for name, syms in sorted(frags.items()):
        for sym, val in sorted(syms.items()):
            for mirror, pins in (("defconfig", defc), ("seed", seed)):
                if sym in pins and pins[sym] != val:
                    findings.append(f"drift-fragmento {name} {sym}={val} "
                                    f"vs {mirror}={pins[sym]}")
    dup = {s: v for s, v in where.items() if len(v) > 1}
    for sym, owners in sorted(dup.items()):
        if len({v for _, v in owners}) > 1:
            findings.append(f"pin-conflito {sym} {owners}")
    for sym in sorted(set(dup) - set(baseline_dup)):
        findings.append(f"pin-duplicado-novo {sym} fora do conjunto "
                        "baseline exato")
    for sym in sorted(set(baseline_dup) - set(dup)):
        findings.append(f"pin-duplicado-sumiu {sym} do baseline "
                        "(troca mantendo contagem nao passa)")
    stats = {"defconfig": len(defc), "seed": len(seed),
             "fragmentos": len(frags), "dup_syms": len(dup),
             "dup_extra": sum(len(v) - 1 for v in dup.values())}
    return findings, stats


def self_test():
    base_files = {
        "rodin_defconfig": "# (1 =y, 0 =m)\nCONFIG_INPUT=y\n"
                           "# CONFIG_MTK_WIFI_BT_MT6899 is not set\n",
        "seed-off.config": "# (1 =y, 0 =m)\nCONFIG_INPUT=y\n"
                           "# CONFIG_MTK_WIFI_BT_MT6899 is not set\n",
        "rodin-73-a.config": "CONFIG_INPUT=y\n",
        "rodin-73-b.config": "# CONFIG_SND is not set\n"
                           "CONFIG_MT76x0U=m\n",
    }
    base_reg = "- rodin-73-a.config\n- rodin-73-b.config\n"
    cases = []

    def mutant(name, files, reg=base_reg, baseline=frozenset()):
        findings, _ = audit(files, reg, baseline_dup=baseline)
        cases.append((name, bool(findings),
                      findings[0] if findings else "SEM FINDING"))

    ok, _ = audit(base_files, base_reg, baseline_dup=frozenset())
    cases.append(("base-limpa-passa", not ok, ok[0] if ok else "PASS"))
    f = dict(base_files); f["rodin_defconfig"] += "CONFIG_XILINX_SDFEC=m\n"
    f["seed-off.config"] += "CONFIG_XILINX_SDFEC=m\n"
    mutant("estrangeiro-ligado", f)
    f = dict(base_files); f["rodin_defconfig"] += "CONFIG_NOVO=y\n"
    mutant("drift-seed-so-defconfig", f)
    f = dict(base_files)
    f["seed-off.config"] = f["seed-off.config"].replace(
        "CONFIG_INPUT=y", "# CONFIG_INPUT is not set")
    mutant("drift-seed-valor", f)
    f = dict(base_files); f["rodin-73-orfa.config"] = "CONFIG_INPUT=y\n"
    mutant("fragmento-orfao", f)
    mutant("registro-fantasma", base_files,
           base_reg + "- rodin-73-fantasma.config\n")
    f = dict(base_files); f["rodin-73-b.config"] = "# so comentario\n"
    mutant("fragmento-vazio-sem-marca", f)
    f = dict(base_files); f["rodin-73-b.config"] = "CONFIG_INPUT=y\n"
    mutant("pin-duplicado-novo", f)
    f = dict(base_files)
    f["rodin-73-b.config"] = "# CONFIG_INPUT is not set\n"
    mutant("pin-conflito", f)
    f = dict(base_files)
    f["rodin_defconfig"] = f["rodin_defconfig"].replace(
        "(1 =y, 0 =m)", "(2589 =y, 908 =m)")
    mutant("header-drift", f)
    f = dict(base_files); f["rodin-73-a.config"] = \
        "CONFIG_INPUT=m\nCONFIG_INPUT=y\n"
    mutant("dup-conflito-mesmo-arquivo", f)
    f = dict(base_files); f["rodin-73-a.config"] += \
        "CONFIG_qcom_foo=y\n"
    mutant("quase-pin-caixa-baixa", f)
    f = dict(base_files); f["rodin-73-a.config"] += \
        '# CONFIG_QCOM_FOO="y"\nCONFIG_QCOM_BAR=1\n'
    mutant("estrangeiro-valor-nao-n", f)
    f = dict(base_files)
    f["rodin-73-orfa.config"] = "CONFIG_NOVO=y\n"
    mutant("orfao-so-em-comentario-html", f,
           base_reg + "<!-- rodin-73-orfa.config -->\n")
    mutant("registro-duplicado", base_files,
           base_reg + "- rodin-73-a.config\n")
    f = dict(base_files); f["rodin-73-b.config"] = "# so comentario\n"
    mutant("comment-only-negado", f,
           "- rodin-73-a.config\n"
           "- rodin-73-b.config NAO comment-only\n")
    f = dict(base_files)
    f["rodin-73-a.config"] = "# CONFIG_INPUT is not set\n"
    mutant("fragmento-diverge-defconfig", f)
    f = dict(base_files); f["rodin-73-b.config"] = "CONFIG_INPUT=y\n"
    mutant("dup-troca-mesma-contagem", f,
           baseline=frozenset({"CONFIG_SND"}))
    f = dict(base_files)
    f["rodin_defconfig"] += "# (99 =y, 99 =m)\n"
    f["seed-off.config"] += "# (99 =y, 99 =m)\n"
    mutant("header-segundo-errado", f)
    f = dict(base_files)
    f["rodin_defconfig"] = f["rodin_defconfig"].rstrip("\n")
    mutant("defconfig-sem-newline-final", f)
    f = dict(base_files)
    del f["rodin_defconfig"]; del f["seed-off.config"]
    mutant("canonicos-ausentes", f)
    f = dict(base_files)
    f["rodin_defconfig"] = ""; f["seed-off.config"] = ""
    mutant("canonicos-vazios", f)
    f = dict(base_files)
    f["rodin-73-a.config"] += " # CONFIG_INPUT is not set\n"
    mutant("quase-not-set-indentado", f)
    f = dict(base_files)
    for nome in ("rodin_defconfig", "seed-off.config"):
        f[nome] = f[nome].replace("CONFIG_INPUT=y",
                                  "CONFIG_Input=y")
    mutant("quase-pin-caixa-mista", f)
    bad = [c for c in cases if not c[1]]
    for name, passed, detail in cases:
        print(f"{'OK ' if passed else 'BAD'} {name}: {detail}")
    print(f"self-test: {len(cases) - len(bad)}/{len(cases)}")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    root = pathlib.Path(args.root)
    try:
        files = {p.name: p.read_text()
                 for p in sorted((root / CFG).glob("*"))
                 if p.is_file()}
        registry = (root / REGISTRY).read_text()
    except OSError as exc:
        print(f"IO: {exc}")
        return 2
    findings, stats = audit(files, registry)
    for finding in findings:
        print(f"FAIL {finding}")
    print(f"{'FAIL' if findings else 'PASS'} caca2 {stats} "
          f"findings={len(findings)} NAO-FLASHABLE HW=0")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
