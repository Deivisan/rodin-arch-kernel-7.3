#!/usr/bin/env python3
"""Issue #38: connsys/wifi MT6899 fail-closed sem firmware vendor.

Contrato (NAO-FLASHABLE, HW=0): sem firmware auditado o probe
recusa com -EOPNOTSUPP/-ENODEV e log claro -- nunca -EPROBE_DEFER
(probe pendurado esperando blob que esta arvore nao carrega) e
nunca aceita um firmware-name qualquer como se fosse auditado.
Wiring nao auditado no DTB vivo (clocks/resets/power-domains/
pinctrl/memory-region/dmas/firmware-name) tambem recusa, nao e
ignorado em silencio. Sem skip: arquivo ausente e FAIL.
Mutacoes rodam em memoria sobre check_texts().
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

CONSYS_C = "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c"
WIFI_C = "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.c"
RODIN_C = "drivers/net/wireless/mediatek/rodin/rodin_connsys_wifi_bt.c"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
FRAG_DRIVER = "arch/arm64/configs/rodin-73-connsys-driver.config"
FRAG_WIFI = "arch/arm64/configs/rodin-73-wifi-bt.config"
NEEDED = (CONSYS_C, WIFI_C, RODIN_C, DTSI, DEFCONFIG,
          FRAG_DRIVER, FRAG_WIFI)

# Propriedades de provider que nenhum dos dois esqueletos sabe
# validar; presentes no DTB vivo = recusa explicita, nao silencio.
WIRING_PROPS = ("firmware-name", "clocks", "clock-names", "resets",
                "reset-names", "power-domains", "pinctrl-names",
                "pinctrl-0", "memory-region", "dmas", "dma-names")
BANNED = ("request_firmware", "ioremap", "clk_prepare", "clk_enable",
          "regulator_enable", "request_irq", "devm_request_irq",
          "of_platform_populate", "writel", "readl")


def _code(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"(?m)//.*$", " ", text)


def check_texts(texts):
    errs = []
    for rel in NEEDED:
        if rel not in texts:
            errs.append(f"arquivo ausente: {rel}")
    if errs:
        return errs
    consys = _code(texts[CONSYS_C])
    wifi = _code(texts[WIFI_C])
    rodin = _code(texts[RODIN_C])
    dtsi = _code(texts[DTSI])

    for label, code in (("consys", consys), ("wifi-bt", wifi),
                        ("rodin", rodin)):
        for tok in BANNED:
            if re.search(rf"\b{tok}\w*\s*\(", code):
                errs.append(f"{label}: chamada proibida {tok}")
        if re.search(r"return\s+0\s*;", code.split("_probe", 1)[-1]):
            errs.append(f"{label}: probe com return 0 (bind liberado)")

    # wifi-bt: firmware ausente OU presente (nao auditado) recusa
    # com -EOPNOTSUPP via goto refuse; defer so p/ IRQ controller.
    if wifi.count("return -EPROBE_DEFER;") != 1:
        errs.append("wifi-bt: -EPROBE_DEFER so na guarda de IRQ "
                    "(firmware/consys nao deferem)")
    if "deferring" in wifi:
        errs.append("wifi-bt: log de defer de firmware/consys")
    for tok in ('of_property_read_string(np, "firmware-name"',
                "no audited firmware", "unaudited vendor firmware-name",
                "goto refuse;", "refuse:\n\treturn -EOPNOTSUPP;"):
        if tok not in wifi:
            errs.append(f"wifi-bt: guarda de firmware ausente: {tok}")
    if wifi.count("return -EOPNOTSUPP;") != 1:
        errs.append("wifi-bt: exatamente um return -EOPNOTSUPP")
    if "consys provider absent/disabled" not in wifi or \
            "return -ENODEV;" not in wifi:
        errs.append("wifi-bt: consys ausente/disabled deve ser -ENODEV")

    # consys + wifi-bt: wiring nao auditado recusado por nome.
    for label, code in (("consys", consys), ("wifi-bt", wifi)):
        for prop in WIRING_PROPS:
            if f'"{prop}"' not in code:
                errs.append(f"{label}: wiring nao recusado: {prop}")
        if "unaudited wiring" not in code:
            errs.append(f"{label}: log de wiring nao auditado ausente")

    # consys: reg-names exatos, filho okay recusado, dados validados.
    for tok in ("strcmp(res->name, data->regs[i].name)",
                "of_device_is_available(child)",
                "mtk_connsys_mt6899_data_valid(data)",
                '"mediatek,mt6899-consys"'):
        if tok not in consys:
            errs.append(f"consys: guarda ausente: {tok}")
    if not consys.rstrip().endswith("MODULE_LICENSE(\"GPL\");"):
        errs.append("consys: fim de arquivo inesperado")

    # rodin orfao: nao pode reivindicar o compatible do consys
    # (grafia mt6899-connsys nao casa DTS nenhum; consys seria
    # double-claim com mtk-connsys-mt6899).
    if "mediatek,mt6899-connsys" in rodin or \
            "mediatek,mt6899-consys" in rodin:
        errs.append("rodin: compatible consys/connsys proibido")
    if '"xiaomi,rodin-connsys-wifi-bt"' not in rodin:
        errs.append("rodin: compatible proprio ausente")
    if "return -ENODEV;" not in rodin:
        errs.append("rodin: probe deve recusar -ENODEV")

    # DTS/config: nenhum flip, simbolos off nos tres lugares.
    if re.search(r'status\s*=\s*"okay"', dtsi):
        errs.append("dtsi: status okay proibido")
    for sym, rel in (("MTK_CONNSYS_MT6899", FRAG_DRIVER),
                     ("MTK_WIFI_BT_MT6899", FRAG_WIFI),
                     ("MTK_CONNSYS_MT6899", DEFCONFIG),
                     ("MTK_WIFI_BT_MT6899", DEFCONFIG)):
        txt = texts[rel]
        if txt.count(f"# CONFIG_{sym} is not set") != 1 or \
                re.search(rf"CONFIG_{sym}=[ym]\b", txt):
            errs.append(f"{rel}: CONFIG_{sym} deve estar not set 1x")
    return errs


def real_texts():
    texts = {}
    for rel in NEEDED:
        path = ROOT / rel
        assert path.is_file(), f"arquivo ausente: {rel}"
        texts[rel] = path.read_text()
    return texts


class ConnsysWifi38FailClosed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = real_texts()

    def mutated(self, rel, old, new):
        self.assertIn(old, self.texts[rel], f"ancora ausente: {old!r}")
        texts = dict(self.texts)
        texts[rel] = texts[rel].replace(old, new, 1)
        return check_texts(texts)

    def test_estado_real_passa(self):
        self.assertEqual(check_texts(self.texts), [])

    def test_firmware_defer_reprova(self):
        errs = self.mutated(WIFI_C, "goto refuse;",
                            "return -EPROBE_DEFER;")
        self.assertTrue(any("EPROBE_DEFER" in e for e in errs), errs)

    def test_firmware_presente_aceito_reprova(self):
        errs = self.mutated(WIFI_C, "unaudited vendor firmware-name",
                            "firmware-name")
        self.assertTrue(any("firmware" in e for e in errs), errs)

    def test_wiring_ignorado_reprova(self):
        for rel in (CONSYS_C, WIFI_C):
            errs = self.mutated(rel, '"power-domains",', "")
            self.assertTrue(any("power-domains" in e for e in errs),
                            (rel, errs))

    def test_consys_sem_reg_names_reprova(self):
        errs = self.mutated(
            CONSYS_C, "strcmp(res->name, data->regs[i].name)",
            "res->name == data->regs[i].name")
        self.assertTrue(any("reg" in e or "guarda" in e for e in errs),
                        errs)

    def test_consys_filho_okay_sem_guarda_reprova(self):
        errs = self.mutated(CONSYS_C, "of_device_is_available(child)",
                            "of_device_is_available(NULL)")
        self.assertTrue(errs)

    def test_rodin_compatible_errado_reprova(self):
        errs = self.mutated(RODIN_C, '"xiaomi,rodin-connsys-wifi-bt"',
                            '"mediatek,mt6899-connsys"')
        self.assertTrue(any("rodin" in e for e in errs), errs)

    def test_flip_status_e_config_reprovam(self):
        errs = self.mutated(DTSI,
                            '\tstatus = "disabled";\n\n\twifi:',
                            '\tstatus = "okay";\n\n\twifi:')
        self.assertTrue(any("okay" in e for e in errs), errs)
        errs = self.mutated(FRAG_WIFI,
                            "# CONFIG_MTK_WIFI_BT_MT6899 is not set",
                            "CONFIG_MTK_WIFI_BT_MT6899=y")
        self.assertTrue(errs)

    def test_request_firmware_reprova(self):
        errs = self.mutated(WIFI_C, "refuse:\n\treturn -EOPNOTSUPP;",
                            "refuse:\n\trequest_firmware(NULL, fw, "
                            "&pdev->dev);\n\treturn -EOPNOTSUPP;")
        self.assertTrue(any("request_firmware" in e for e in errs),
                        errs)

    def test_arquivo_ausente_reprova_sem_skip(self):
        texts = dict(self.texts)
        del texts[WIFI_C]
        self.assertTrue(check_texts(texts))


if __name__ == "__main__":
    unittest.main()
