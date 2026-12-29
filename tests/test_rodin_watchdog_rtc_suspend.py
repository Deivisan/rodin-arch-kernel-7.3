#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Testes negativos fail-closed: watchdog/RTC/suspend rodin 7.3.

NAO-FLASHABLE, HW=0. Cada mutacao roda numa copia temporaria das
fontes reais; nenhuma arma watchdog, RTC, rtcwake ou suspend.
Rodar: python3 -m unittest tests.test_rodin_watchdog_rtc_suspend
"""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_wdt_rtc", ROOT / "scripts/check-rodin-watchdog-rtc-suspend.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

# seed-off incluso: varredura de fragmentos exige >=1 *.config alem
# do power no root temporario (lane 1836).
FILES = (mod.DTSI, mod.BOARD, mod.DEFCONFIG, mod.FRAGMENT,
         mod.WATCHDOG_FRAGMENT,
         "arch/arm64/configs/seed-off.config")


class WatchdogRtcSuspend(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="wdt-rtc-"))
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertEqual(text.count(old), 1, f"{rel}: {old!r}")
        p.write_text(text.replace(old, new))

    def assertFails(self, needle):
        errors = mod.check(self.tmp)
        self.assertTrue(any(needle in e for e in errors),
                        f"esperava FAIL com {needle!r}, veio {errors}")

    def test_fontes_reais_passam(self):
        self.assertEqual(mod.check(ROOT), [])
        self.assertEqual(mod.check(self.tmp), [])

    def test_watchdog_okay_no_dtsi_falha(self):
        self.mutate(mod.DTSI,
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tstatus = "disabled";',
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tstatus = "okay";')
        self.assertFails("watchdog")

    def test_watchdog_sem_status_falha(self):
        # Implicito no vendor = enabled: remover a linha nao pode passar.
        self.mutate(mod.DTSI,
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tstatus = "disabled";',
                    'reg = <0 0x1c00b000 0 0x100>;')
        self.assertFails("watchdog")

    def test_watchdog_okay_na_board_falha(self):
        self.mutate(mod.BOARD, '&watchdog {\n\tstatus = "disabled";',
                    '&watchdog {\n\tstatus = "okay";')
        self.assertFails("watchdog")

    def test_timeout_sec_falha(self):
        self.mutate(mod.DTSI, 'reg = <0 0x1c00b000 0 0x100>;',
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\ttimeout-sec = <30>;')
        self.assertFails("timeout-sec")

    def test_nowayout_falha(self):
        self.mutate(mod.DTSI, 'reg = <0 0x1c00b000 0 0x100>;',
                    'reg = <0 0x1c00b000 0 0x100>;\n\t\t\tnowayout;')
        self.assertFails("nowayout")

    def test_rtc_okay_na_board_falha(self):
        self.mutate(mod.BOARD, '&mt6685_rtc {\n\tstatus = "disabled";',
                    '&mt6685_rtc {\n\tstatus = "okay";')
        self.assertFails("mt6685_rtc")

    def test_ext32k_okay_falha(self):
        self.mutate(mod.BOARD, '&ext_32k {\n\tstatus = "disabled";',
                    '&ext_32k {\n\tstatus = "okay";')
        self.assertFails("ext_32k")

    def test_wakeup_source_no_rtc_falha(self):
        self.mutate(mod.DTSI, 'base = <0x580>;',
                    'base = <0x580>;\n\t\t\t\t\twakeup-source;')
        self.assertFails("wakeup-source")

    def test_comentario_aninhado_falha(self):
        # Regressao real: /* sem fechar engolia o bloco SPMI/MT6368.
        self.mutate(mod.DTSI, "labels keep the vendor names.\n\t\t */",
                    "labels keep the vendor names.")
        self.assertFails("dentro de comentario")

    def test_config_watchdog_ligado_falha(self):
        self.mutate(mod.DEFCONFIG, "# CONFIG_MEDIATEK_WATCHDOG is not set",
                    "CONFIG_MEDIATEK_WATCHDOG=y")
        self.assertFails("MEDIATEK_WATCHDOG")

    def test_config_rtc_mt6685_modulo_falha(self):
        self.mutate(mod.FRAGMENT, "# CONFIG_RTC_DRV_MT6685 is not set",
                    "CONFIG_RTC_DRV_MT6685=m")
        self.assertFails("RTC_DRV_MT6685")

    def test_config_suspend_ligado_falha(self):
        self.mutate(mod.DEFCONFIG, "# CONFIG_SUSPEND is not set",
                    "CONFIG_SUSPEND=y")
        self.assertFails("SUSPEND")

    def test_fragmento_sem_suspend_falha(self):
        # Fragmento e a rede de seguranca: ausencia nao e neutra.
        self.mutate(mod.FRAGMENT, "# CONFIG_SUSPEND is not set\n", "")
        self.assertFails("SUSPEND")

    def test_duplicado_ligado_apos_off_falha(self):
        p = self.tmp / mod.DEFCONFIG
        p.write_text(p.read_text() + "CONFIG_WATCHDOG=y\n")
        self.assertFails("WATCHDOG")

    def test_segundo_override_watchdog_okay_falha(self):
        # 1o &watchdog disabled nao pode mascarar um 2o okay no fim.
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&watchdog {\n\tstatus = "okay";\n};\n')
        self.assertFails("watchdog")

    def test_watchdog_okay_em_fragmento_incluido_falha(self):
        frag = self.tmp / mod.DTSI.replace("mt6899.dtsi",
                                           "mt6899-pinmux.dtsi")
        frag.parent.mkdir(parents=True, exist_ok=True)
        frag.write_text('&watchdog {\n\tstatus = "okay";\n'
                        '\ttimeout-sec = <30>;\n};\n')
        self.assertFails("watchdog")

    def test_gpt_descrito_falha(self):
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&soc {\n\tgpt: timer@10008000 {\n'
                     '\t\tcompatible = "mediatek,mt6577-timer";\n'
                     '\t\tstatus = "okay";\n\t};\n};\n')
        self.assertFails("GPT")

    def test_timer_arch_ppi_trocado_falha(self):
        self.mutate(mod.DTSI, "interrupts = <GIC_PPI 13",
                    "interrupts = <GIC_PPI 12")
        self.assertFails("timer arch")

    def test_fragmento_sem_mfd_mt6685_falha(self):
        self.mutate(mod.FRAGMENT, "# CONFIG_MFD_MT6685 is not set\n",
                    "")
        self.assertFails("MFD_MT6685")
    # --- cpuidle/PSCI: SUSPEND off nao desliga CPU_SUSPEND ---
    def test_idle_s2idle_okay_falha(self):
        self.mutate(mod.DTSI,
                    's2idle: s2idle {\n\t\t\t\tcompatible = "arm,idle-state";'
                    '\n\t\t\t\tstatus = "disabled";',
                    's2idle: s2idle {\n\t\t\t\tcompatible = "arm,idle-state";'
                    '\n\t\t\t\tstatus = "okay";')
        self.assertFails("s2idle")

    def test_idle_cpuoff_sem_status_falha(self):
        # Implicito = disponivel p/ dt_idle_states: remover nao passa.
        self.mutate(mod.DTSI,
                    'cpuoff_l: cpuoff-l {\n\t\t\t\tcompatible = '
                    '"arm,idle-state";\n\t\t\t\tstatus = "disabled";',
                    'cpuoff_l: cpuoff-l {\n\t\t\t\tcompatible = '
                    '"arm,idle-state";')
        self.assertFails("cpuoff_l")

    def test_idle_override_na_board_falha(self):
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&s2idle { status = "okay"; };\n')
        self.assertFails("s2idle")

    def test_idle_estado_novo_sem_gate_falha(self):
        self.mutate(mod.DTSI, "\t\t\ts2idle: s2idle {",
                    "\t\t\tnovo: novo { compatible = \"arm,idle-state\"; "
                    "status = \"disabled\"; };\n\t\t\ts2idle: s2idle {")
        self.assertFails("arm,idle-state")

    def test_config_arm_psci_cpuidle_ligado_falha(self):
        self.mutate(mod.DEFCONFIG, "# CONFIG_ARM_PSCI_CPUIDLE is not set",
                    "CONFIG_ARM_PSCI_CPUIDLE=y")
        self.assertFails("ARM_PSCI_CPUIDLE")

    def test_config_cpu_idle_modulo_falha(self):
        self.mutate(mod.FRAGMENT, "# CONFIG_CPU_IDLE is not set",
                    "CONFIG_CPU_IDLE=m")
        self.assertFails("CPU_IDLE")

    def test_fragmento_sem_cpuidle_falha(self):
        self.mutate(mod.FRAGMENT, "# CONFIG_CPU_IDLE_GOV_TEO is not set\n", "")
        self.assertFails("CPU_IDLE_GOV_TEO")
    def test_rtc_externo_em_fragmento_i2c_falha(self):
        # RTC externo entraria pelo fragmento i2c-spi (mergeavel),
        # fora da varredura antiga defconfig+power.
        frag = self.tmp / "arch/arm64/configs/rodin-73-i2c-spi.config"
        frag.write_text("CONFIG_RTC_CLASS=y\n"
                        "CONFIG_RTC_DRV_PCF8563=y\n"
                        "CONFIG_RTC_INTF_DEV=y\n")
        self.assertFails("RTC_DRV_PCF8563")
        self.assertFails("RTC_INTF_DEV")

    def test_rtc_externo_no_dtsi_i2c_spi_falha(self):
        dtsi = (self.tmp / "arch/arm64/boot/dts/mediatek"
                / "mt6899-i2c-spi.dtsi")
        dtsi.write_text('&i2c0 { rtc@51 { compatible = "nxp,pcf8563";'
                        " reg = <0x51>; wakeup-source;"
                        ' status = "okay"; }; };\n')
        self.assertFails("pcf8563")
        self.assertFails("wakeup-source")

    def test_rtc_externo_como_fallback_falha(self):
        # Lane08-0850: OF casa qualquer string da lista compatible;
        # RTC externo na 2a posicao (fallback) passava, mesmo
        # disabled, porque so a 1a string era varrida.
        dtsi = (self.tmp / "arch/arm64/boot/dts/mediatek"
                / "mt6899-i2c-spi.dtsi")
        dtsi.write_text('&i2c0 { rtc@51 { compatible = "rodin,foo",'
                        ' "nxp,pcf8563"; reg = <0x51>;'
                        ' status = "disabled"; }; };\n')
        self.assertFails("pcf8563")

    def test_fragmento_sem_pino_rtc_externo_falha(self):
        self.mutate(mod.FRAGMENT,
                    "# CONFIG_RTC_DRV_PCF8563 is not set\n", "")
        self.assertFails("RTC_DRV_PCF8563")

    def test_watchdog_armado_redefinicao_path_falha(self):
        # Caca5-03: dtc funde /soc/watchdog@1c00b000 reaberto no
        # mesmo no; sem &watchdog, a varredura antiga nao via
        # timeout-sec/nowayout e o CI passava com watchdog armado
        # para o dia do flip (status segue disabled).
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n/ {\n\tsoc {\n\t\twatchdog@1c00b000 {\n'
                     '\t\t\ttimeout-sec = <1>;\n\t\t\tnowayout;\n'
                     '\t\t};\n\t};\n};\n')
        self.assertFails("timeout-sec")

    def test_watchdog_okay_redefinicao_mesmo_label_falha(self):
        # Mesmo label no mesmo path tambem funde (dup-label so
        # reprova em no diferente); 2a definicao okay nao mascara.
        frag = self.tmp / mod.DTSI.replace("mt6899.dtsi",
                                           "mt6899-pinmux.dtsi")
        frag.parent.mkdir(parents=True, exist_ok=True)
        frag.write_text('/ {\n\tsoc {\n\t\twatchdog: '
                        'watchdog@1c00b000 {\n'
                        '\t\t\tstatus = "okay";\n\t\t};\n\t};\n};\n')
        self.assertFails("watchdog@1c00b000")

    def test_rtc_delete_property_redefinicao_path_falha(self):
        # /delete-property/ status dentro de redefinicao por path
        # apagaria o pin disabled do RTC na arvore efetiva.
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&spmi {\n\tmt6685@9 {\n\t\trtc {\n'
                     '\t\t\t/delete-property/ status;\n'
                     '\t\t};\n\t};\n};\n')
        self.assertFails("/delete-")
    def test_watchdog_delete_property_override_falha(self):
        # Lane04-1826: 2o override &watchdog com /delete-property/
        # status apaga o disabled efetivo (implicito = okay) sem
        # escrever "okay"; so a redefinicao por path barrava delete.
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&watchdog {\n\t/delete-property/ status;\n};\n')
        self.assertFails("/delete-")

    def test_watchdog_delete_property_fragmento_falha(self):
        # Idem num fragmento incluido pela board (mt6899-*.dtsi).
        frag = self.tmp / mod.DTSI.replace("mt6899.dtsi",
                                           "mt6899-pinmux.dtsi")
        frag.write_text('&watchdog {\n\t/delete-property/ status;\n'
                        '};\n')
        self.assertFails("/delete-")

    # Caca7-07: cpu@/reg/capacity/latencia/override CPU-PSCI.
    def test_cpu_reg_unit_trocado_falha(self):
        self.mutate(mod.DTSI, "cpu1: cpu@100 {", "cpu1: cpu@700 {")
        self.mutate(mod.DTSI, "reg = <0x0100>;", "reg = <0x0700>;")
        self.assertFails("cpu1")

    def test_cpu_capacity_trocada_falha(self):
        self.mutate(mod.DTSI,
                    'reg = <0x0000>;\n\t\t\tenable-method = "psci";'
                    '\n\t\t\tcapacity-dmips-mhz = <1024>;',
                    'reg = <0x0000>;\n\t\t\tenable-method = "psci";'
                    '\n\t\t\tcapacity-dmips-mhz = <1>;')
        self.assertFails("capacity-dmips-mhz")

    def test_idle_latencia_absurda_falha(self):
        self.mutate(mod.DTSI, "entry-latency-us = <97>;",
                    "entry-latency-us = <999999>;")
        self.assertFails("entry-latency-us")

    def test_idle_min_residency_trocada_falha(self):
        self.mutate(mod.DTSI,
                    "exit-latency-us = <252>;\n"
                    "\t\t\t\tmin-residency-us = <6710>;",
                    "exit-latency-us = <252>;\n"
                    "\t\t\t\tmin-residency-us = <1>;")
        self.assertFails("min-residency-us")

    def test_board_override_cpu_psci_falha(self):
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&cpu0 { enable-method = "spin-table"; '
                     'reg = <0x0700>; };\n'
                     '/ { psci { method = "hvc"; }; };\n')
        self.assertFails("caca7-07")


    def test_segundo_watchdog_mt6589_okay_falha(self):
        # Caca7-03: no novo fora dos labels pinados; o driver
        # upstream casa o fallback mt6589-wdt sozinho.
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n/ { soc { wdt2: watchdog@1c00c000 {\n'
                     '\tcompatible = "mediatek,mt6589-wdt";\n'
                     '\treg = <0 0x1c00c000 0 0x100>;\n'
                     '\ttimeout-sec = <1>; nowayout;\n'
                     '\tstatus = "okay"; }; }; };\n')
        self.assertFails("mt6589-wdt")

    def test_segundo_rtc_mt6685_okay_falha(self):
        # Caca7-03: rtc@580 nao casa o path "rtc {" e a varredura
        # pulava o compatible interno.
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n/ { soc { rtc2: rtc@580 {\n'
                     '\tcompatible = "mediatek,mt6685-rtc";\n'
                     '\tinterrupts = <0x9 0>; base = <0x580>;\n'
                     '\tstatus = "okay"; }; }; };\n')
        self.assertFails("mt6685-rtc")

    def test_watchdog_toprgu_estrangeiro_falha(self):
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n/ { soc { toprgu@1c00b000 {\n'
                     '\tcompatible = "mediatek,mt6899-toprgu";\n'
                     '\tstatus = "disabled"; }; }; };\n')
        self.assertFails("toprgu")

    def test_wq_watchdog_software_nao_falha(self):
        # WQ_WATCHDOG=y ja esta no defconfig e nao arma HW.
        self.assertIn("CONFIG_WQ_WATCHDOG=y",
                      (ROOT / mod.DEFCONFIG).read_text())
        self.assertEqual(mod.check(self.tmp), [])

    def test_watchdog_espaco_apos_e_comercial_falha(self):
        # Lane8: "& watchdog" e valido p/ dtc e escapava do regex
        # &label colado nos dois checkers.
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n& watchdog { status = "okay"; };\n')
        self.assertFails("watchdog")

    def test_watchdog_timeout_espaco_apos_e_comercial_falha(self):
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n& watchdog { timeout-sec = <1>; '
                     'nowayout; };\n')
        self.assertFails("timeout-sec")

    def test_watchdog_path_override_okay_falha(self):
        # Lane8: override por path funde igual ao &label.
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&{/soc/watchdog@1c00b000} '
                     '{ status = "okay"; };\n')
        self.assertFails("watchdog")

    def test_rtc_path_override_okay_falha(self):
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n&{/soc/spmi@1cc04000/mt6685@9/rtc} '
                     '{ status = "okay"; };\n')
        self.assertFails("mt6685_rtc")

    def test_fragmento_fora_do_padrao_mt6899_falha(self):
        # Lane8: /include/ de fragmento sem prefixo mt6899 escapava
        # da varredura de overrides (glob mt6899*.dts*).
        extra = (self.tmp / "arch/arm64/boot/dts/mediatek"
                 / "rodin-extra.dtsi")
        extra.write_text('&watchdog { status = "okay"; };\n')
        p = self.tmp / mod.BOARD
        p.write_text(p.read_text() +
                     '\n/include/ "rodin-extra.dtsi"\n')
        self.assertFails("rodin-extra")

    def test_segundo_watchdog_syscon_okay_falha(self):
        # Lane8: janela de regs exposta so com syscon/simple-mfd,
        # sem compatible interno nem estrangeiro p/ a contagem ver.
        p = self.tmp / mod.DTSI
        p.write_text(p.read_text() +
                     '\n/ { soc { watchdog@10007000 {\n'
                     '\tcompatible = "syscon", "simple-mfd";\n'
                     '\treg = <0 0x10007000 0 0x100>;\n'
                     '\tstatus = "okay"; }; }; };\n')
        self.assertFails("syscon")


if __name__ == "__main__":
    unittest.main()
