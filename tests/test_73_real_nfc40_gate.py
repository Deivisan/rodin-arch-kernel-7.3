#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Issue #40: NFC MT6899 transporte/eSE fail-closed, sem pagamento.

NAO-FLASHABLE, HW=0.  Coerencia offline binding x DTS x of_match
x Kconfig/defconfig + gate de recursos (irq/gpio/clock/supply/
pinctrl/firmware/eSE/transporte/status) sem caminho de sucesso.
Mutantes em memoria: habilitar no/binding, inventar wiring,
prometer pagamento/RF, bind do eSE, probe com sucesso, flip de
defconfig -- tudo tem que reprovar.  Tambem compila e roda um
host snippet so do gate NFC (cc leve, sem kernel).
Run: python3 -m unittest tests.test_73_real_nfc40_gate
"""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = {
    "driver": "drivers/nfc/nfc-mt6899-rodin.c",
    "gate": "drivers/nfc/nfc-mt6899-rodin-gate.h",
    "kconfig": "drivers/nfc/Kconfig.mt6899-nfc",
    "dts": "arch/arm64/boot/dts/mediatek/mt6899-nfc.dtsi",
    "binding_nfcc": "Documentation/devicetree/bindings/nfc/"
                    "qcom,nq-nci.yaml",
    "binding_ese": "Documentation/devicetree/bindings/nfc/nxp,p61.yaml",
    "defconfig": "arch/arm64/configs/rodin_defconfig",
}
FORBIDDEN_CODE = (
    "i2c_transfer", "i2c_smbus", "spi_sync", "spi_write",
    "gpiod_", "request_irq", "devm_request", "clk_get",
    "clk_prepare", "regulator_", "request_firmware", "regmap_",
    "nfc_allocate", "nfc_register", "nci_allocate", "nci_register",
    "nfc_start_poll", "card_emulation", "nxp,p61",
)
DRIFT_FIELDS = (
    "status_okay", "hw_validated", "secure_element_described",
    "wiring_described", "irq_described", "gpios_described",
    "clock_described", "supply_described", "pinctrl_described",
    "firmware_described", "payment_claimed", "rf_requested", "dt_shape_exact",
)


def strip_comments(text):
    return re.sub(r"//[^\n]*", "",
                  re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def check(texts):
    fails = []

    def need(cond, msg):
        if not cond:
            fails.append(msg)

    for key, rel in FILES.items():
        need(bool(texts.get(key)), f"ausente/vazio {rel}")
    if fails:
        return fails

    drv = strip_comments(texts["driver"])
    gate = strip_comments(texts["gate"])
    need(drv.count('"qcom,nq-nci"') == 1, "driver: 1 compatible")
    need("{ .compatible = RODIN_NFC_COMPAT }" in drv,
         "driver: of_match consome macro")
    need(not [t for t in FORBIDDEN_CODE if t in drv.lower()],
         "driver: token de HW/funcao proibido")
    probe = re.search(r"mt6899_nfc_probe\(.*?\n\{(.*?)\n\}", drv, re.S)
    need(bool(probe), "driver: probe presente")
    if probe:
        need(probe.group(1).count("return") == 1
             and "return rodin_nfc_identity_gate(&data);"
             in probe.group(1),
             "driver: probe so retorna o gate")
    for cat in ("irq", "gpios", "clock", "supply", "pinctrl",
                "firmware", "ese", "wiring"):
        need(f"mt6899_nfc_{cat}_props" in drv,
             f"driver: categoria {cat} inspecionada")
    need("RODIN_NFC_TRANSPORT_I2C" in drv
         and "of_device_is_available" in drv,
         "driver: transporte/status alimentam o gate")

    need("qcom,nq-nci" not in gate and "nxp,p61" not in gate,
         "gate: sem literal de compatible/eSE")
    need(not re.search(r"return\s+0\s*;", gate)
         and "return -ENODEV;" in gate
         and "return -EINVAL;" in gate,
         "gate: sem sucesso, -ENODEV/-EINVAL")
    for field in DRIFT_FIELDS:
        need(f"bool {field};" in gate, f"gate: campo {field}")
    for transport in ("UNKNOWN", "I2C", "SPI", "UART"):
        need(f"RODIN_NFC_TRANSPORT_{transport}" in gate,
             f"gate: transporte {transport}")

    dts = strip_comments(texts["dts"])
    need('"okay"' not in dts and '"ok"' not in dts,
         "dts: zero okay/ok")
    need('compatible = "qcom,nq-nci";' in dts
         and "reg = <0x28>;" in dts, "dts: NFCC 0x28")
    need('compatible = "nxp,p61";' in dts, "dts: eSE separado")
    for prop in ("ven-gpios", "irq-gpios", "clocks =",
                 "vdd-supply", "pinctrl-0", "firmware-name"):
        need(prop not in dts, f"dts: sem wiring inventado {prop}")

    for key in ("binding_nfcc",):
        b = texts[key]
        need("const: qcom,nq-nci" in b, f"{key}: compatible vendor")
        need("const: 0x28" in b, f"{key}: reg 0x28")
        need("const: disabled" in b, f"{key}: status disabled")
        need(re.search(r"^unevaluatedProperties: false$", b, re.M),
             f"{key}: props extras rejeitadas")
        need("ven-gpios:" not in b and "interrupts:" not in b
             and "clocks:" not in b and "vdd-supply:" not in b,
             f"{key}: sem wiring definido")
    need("mediatek,mt6899-nfc" not in dts
         and "mediatek,mt6899-nfc" not in drv,
         "sem compatible mediatek inventado em DTS/driver")
    ese = texts["binding_ese"]
    need("const: nxp,p61" in ese and "const: disabled" in ese,
         "binding eSE disabled")

    kcfg = texts["kconfig"]
    need("depends on NFC && I2C && OF" in kcfg, "kconfig: depends")
    need(not re.search(r"^\s*default\s+[ym]\b", kcfg, re.M),
         "kconfig: sem default y/m")
    need("promises no payment" in kcfg, "kconfig: sem pagamento")

    cfg = texts["defconfig"]
    need(cfg.count("# CONFIG_NFC_MT6899_RODIN is not set") == 1
         and not re.search(r"^CONFIG_NFC_MT6899_RODIN=[ym]$",
                           cfg, re.M),
         "defconfig: NFC_MT6899_RODIN off uma vez")
    need(not re.search(r"^CONFIG_NFC(_NCI)?=y$", cfg, re.M),
         "defconfig: NFC/NCI nunca =y")
    return fails


def clean():
    return {k: (ROOT / rel).read_text() if (ROOT / rel).is_file()
            else "" for k, rel in FILES.items()}


class Nfc40Gate(unittest.TestCase):
    def mutate(self, key, old, new):
        texts = clean()
        self.assertIn(old, texts[key], f"ancora {key} {old!r}")
        texts[key] = texts[key].replace(old, new, 1)
        self.assertTrue(check(texts),
                        f"mutante aceito {key} {old!r}->{new!r}")

    def test_sem_binding_nfc_duplicado(self):
        dup = (ROOT / "Documentation/devicetree/bindings/nfc/"
               "mediatek,mt6899-nfc.yaml")
        self.assertFalse(dup.exists(),
                         "binding NFC duplicado qcom,nq-nci")

    def test_clean_passes(self):
        self.assertEqual(check(clean()), [])

    def test_mutantes(self):
        cases = [
            ("dts", 'reg = <0x28>;\n\t\tstatus = "disabled";',
             'reg = <0x28>;\n\t\tstatus = "okay";'),
            ("binding_nfcc", "const: disabled", "const: okay"),
            ("binding_nfcc", "const: 0x28", "const: 0x29"),
            ("binding_nfcc", "\nunevaluatedProperties: false\n",
             "\nunevaluatedProperties: true\n"),
            ("binding_nfcc", "  status:\n    const: disabled",
             "  ven-gpios:\n    maxItems: 1\n\n"
             "  status:\n    const: disabled"),
            ("driver", "return rodin_nfc_identity_gate(&data);",
             "return 0;"),
            ("driver", "return rodin_nfc_identity_gate(&data);",
             "i2c_transfer(client->adapter, NULL, 0);\n"
             "\treturn rodin_nfc_identity_gate(&data);"),
            ("driver", "{ .compatible = RODIN_NFC_COMPAT },",
             '{ .compatible = RODIN_NFC_COMPAT },\n'
             '\t{ .compatible = "nxp,p61" },'),
            ("gate", "return -ENODEV;", "return 0;"),
            ("gate", "payment_claimed", "payment_ok"),
            ("kconfig", "promises no payment", "provides payment"),
            ("defconfig", "# CONFIG_NFC_MT6899_RODIN is not set",
             "CONFIG_NFC_MT6899_RODIN=y"),
        ]
        for key, old, new in cases:
            with self.subTest(key=key, old=old):
                self.mutate(key, old, new)

    def test_gate_host_compila_e_recusa(self):
        cc = shutil.which("cc") or shutil.which("gcc")
        self.assertTrue(cc, "cc ausente: host gate nao provado")
        src = (
            '#include <assert.h>\n#include <stdio.h>\n'
            '#define RODIN_NFC_COMPAT "qcom,nq-nci"\n'
            f'#include "{ROOT / FILES["gate"]}"\n'
            "int main(void){"
            "struct rodin_nfc_gate_data d={"
            ".compatible=RODIN_NFC_COMPAT,"
            ".i2c_addr=RODIN_NFC_I2C_ADDR,"
            ".transport=RODIN_NFC_TRANSPORT_I2C,"
            ".dt_shape_exact=true};"
            "assert(rodin_nfc_identity_gate(&d)==-ENODEV);"
            "assert(rodin_nfc_drift_mask(&d)==0);"
            "d.transport=RODIN_NFC_TRANSPORT_SPI;"
            "assert(rodin_nfc_identity_gate(&d)==-EINVAL);"
            "d.transport=RODIN_NFC_TRANSPORT_I2C;"
            "d.payment_claimed=true;"
            "assert(rodin_nfc_drift_mask(&d)"
            "==RODIN_NFC_DRIFT_PAYMENT);"
            "d.payment_claimed=false;d.rf_requested=true;"
            "assert(rodin_nfc_identity_gate(&d)==-EINVAL);"
            'puts("PASS nfc40 gate");return 0;}\n'
        )
        with tempfile.TemporaryDirectory() as td:
            c = pathlib.Path(td) / "gate.c"
            exe = pathlib.Path(td) / "gate"
            c.write_text(src)
            subprocess.run([cc, "-Wall", "-Wextra", "-Werror",
                            str(c), "-o", str(exe)],
                           check=True, capture_output=True, text=True)
            out = subprocess.run([str(exe)], check=True,
                                 capture_output=True, text=True)
            self.assertIn("PASS nfc40 gate", out.stdout)


if __name__ == "__main__":
    unittest.main()
