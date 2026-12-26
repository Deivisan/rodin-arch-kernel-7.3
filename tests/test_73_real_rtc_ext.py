"""RTC estrangeiro residual fail-closed (lane1851, NAO-FLASHABLE, HW=0).

Furo: RTC_DRV_OPTEE/MT7622/MT2712/GOLDFISH/TEST nao tem pin no
defconfig/fragmento e ACPI_TAD (RTC/wake-alarm ACPI) nao tem RTC_ no
nome; depends ja ligados (OPTEE=y, ARCH_MEDIATEK=y, ACPI=y). Ligar por
select/default/def_tristate (ex. Kconfig.mt6899 injetado pelo
mini-build, que checker nenhum le) nao gera linha pedida no defconfig,
logo o loop de resolucao do mini-build nao auditava o simbolo. A guarda
audita o .config RESOLVIDO. Distinto de 1776/1816/1836 (fonte/DTS).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MINI = ROOT / "scripts/ci/mini-build.sh"
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
AUDIT = re.compile(r"^CONFIG_(RTC_[A-Z0-9_]+|ACPI_TAD)=[ym]$")
ALLOW = re.compile(r"^CONFIG_RTC_(MC146818_)?LIB=")


def audit(lines):
    return [ln for ln in lines if AUDIT.match(ln) and not ALLOW.match(ln)]


class TestRtcEstrangeiroResidual(unittest.TestCase):
    def test_guarda_no_mini_build_apos_resolucao(self):
        text = MINI.read_text()
        self.assertIn("ACPI_TAD", text)
        self.assertIn("RTC_[A-Z0-9_]+|ACPI_TAD", text)
        pos_audit = text.index("rtc_on=")
        self.assertGreater(pos_audit, text.index("rodin_defconfig"))
        self.assertGreater(pos_audit,
                           text.index("defconfig OK: todos os simbolos"))
        self.assertLess(pos_audit, text.index("OBJECTS=("))
        block = text[pos_audit:text.index("OBJECTS=(")]
        self.assertIn("exit 1", block)
        self.assertNotRegex(block, r"\|\|\s*(true|:|echo)")

    def test_depends_estrangeiros_ja_ligados(self):
        text = DEFCONFIG.read_text()
        for sym in ("# CONFIG_OPTEE is not set", "CONFIG_ARCH_MEDIATEK=y",
                    "# CONFIG_ACPI is not set", "# CONFIG_RTC_CLASS is not set"):
            self.assertIn(sym, text)

    def test_negativos_estrangeiros_falham(self):
        for sym in ("CONFIG_RTC_DRV_OPTEE=m", "CONFIG_RTC_DRV_MT7622=y",
                    "CONFIG_RTC_DRV_MT2712=m", "CONFIG_RTC_DRV_GOLDFISH=y",
                    "CONFIG_RTC_DRV_TEST=m", "CONFIG_ACPI_TAD=y",
                    "CONFIG_RTC_CLASS=y", "CONFIG_RTC_INTF_DEV=y",
                    "CONFIG_RTC_HCTOSYS=y"):
            self.assertEqual(audit([sym]), [sym], sym)

    def test_positivos_lib_e_string_passam(self):
        self.assertEqual(audit(["CONFIG_RTC_LIB=y",
                                "CONFIG_RTC_MC146818_LIB=y",
                                'CONFIG_RTC_HCTOSYS_DEVICE="rtc0"',
                                "# CONFIG_RTC_DRV_OPTEE is not set"]), [])


if __name__ == "__main__":
    unittest.main()
