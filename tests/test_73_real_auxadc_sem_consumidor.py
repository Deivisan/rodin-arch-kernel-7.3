#!/usr/bin/env python3
"""AUXADC sem consumidor e sem enable fora do censo (lane 04-auxadc).

Furo residual do test_73_real_auxadc_mt6363.py: ele so enxerga o
mt6899-mt6363.dtsi e 3 configs (defconfig/seed-off/hwmon-ext).
Um consumidor io-channels = <&auxadc_mt6363 N> em outro DTS
(board/SoC/thermal), um segundo no auxadc (ex.: SoC
mediatek,mt6899-auxadc) ou CONFIG_*_AUXADC=y/m num fragmento
extra (ex.: rodin-73-cpufreq-cooling.config, que cita AUXADC)
passava sem reprovar: IIO ligava/consumia fora do censo.
Aqui o censo e a arvore inteira de configs e de DTS mediatek,
fail-closed (diretorio vazio/ausente reprova, nao passa vacuo).
NAO-FLASHABLE, HW=0: nada aqui habilita no nem driver.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "arch/arm64/configs"
DTS_DIR = ROOT / "arch/arm64/boot/dts/mediatek"
MT6363_DTSI = "mt6899-mt6363.dtsi"
ENABLE = re.compile(
    r"(?m)^CONFIG_(MT6359_AUXADC|MT6363_ADC|MTK_AUXADC|"
    r"MT6899_AUXADC)=")
COMPAT = re.compile(r'compatible\s*=\s*"[^"]*auxadc[^"]*"\s*;')
CONSUMER = re.compile(r"io-channels\s*=[^;]*auxadc[^;]*;")
LABEL_REF = re.compile(r"&auxadc\w*")


def code(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check(configs, dts):
    """configs/dts: dict nome -> texto. Retorna lista de falhas."""
    fails = []
    if not configs:
        fails.append("censo configs vazio")
    if not dts or MT6363_DTSI not in dts:
        fails.append("censo DTS sem mt6899-mt6363.dtsi")
    for name, text in sorted(configs.items()):
        if ENABLE.search(text):
            fails.append(f"{name}: AUXADC ligado fora do censo")
    for name, text in sorted(dts.items()):
        c = code(text)
        if CONSUMER.search(c):
            fails.append(f"{name}: consumidor io-channels auxadc")
        if LABEL_REF.search(c):
            fails.append(f"{name}: referencia &auxadc* (consumidor)")
        n = len(COMPAT.findall(c))
        if name == MT6363_DTSI:
            if n != 1:
                fails.append(f"{name}: compatible auxadc x{n} != 1")
        elif n:
            fails.append(f"{name}: no auxadc fora do mt6363 x{n}")
    return fails


def load_tree():
    configs = {p.name: p.read_text()
               for p in sorted(CONFIG_DIR.iterdir()) if p.is_file()}
    dts = {p.name: p.read_text()
           for p in sorted(DTS_DIR.iterdir())
           if p.is_file() and p.suffix in (".dts", ".dtsi")}
    return configs, dts


class TestAuxadcSemConsumidor(unittest.TestCase):
    def test_real_tree_ok(self):
        self.assertEqual(check(*load_tree()), [])

    def test_mutations_rejected(self):
        configs, dts = load_tree()
        muts = []
        bad = dict(configs)
        bad["rodin-73-extra.config"] = "CONFIG_MT6359_AUXADC=m\n"
        muts.append((bad, dts))
        bad = dict(configs)
        bad["rodin-73-extra.config"] = "CONFIG_MTK_AUXADC=y\n"
        muts.append((bad, dts))
        bad = dict(dts)
        bad["mt6899-rodin.dts"] = (
            "/ { thermal { io-channels = <&auxadc_mt6363 3>; }; };\n")
        muts.append((configs, bad))
        bad = dict(dts)
        bad["mt6899.dtsi"] = (
            'soc { adc { compatible = "mediatek,mt6899-auxadc";'
            ' status = "okay"; }; };\n')
        muts.append((configs, bad))
        bad = dict(dts)
        bad[MT6363_DTSI] = bad[MT6363_DTSI] + (
            '\nadc2 { compatible = "mediatek,mt6363-auxadc"; };\n')
        muts.append((configs, bad))
        muts.append(({}, dts))
        muts.append((configs, {}))
        for mut in muts:
            self.assertTrue(check(*mut), mut)


if __name__ == "__main__":
    unittest.main()
