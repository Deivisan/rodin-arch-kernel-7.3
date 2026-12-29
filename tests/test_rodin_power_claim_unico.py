#!/usr/bin/env python3
"""Mutantes do gate de claim unico power/thermal (vigia-2003 lane8).

Base = arquivos reais da main; cada mutante quebra um invariante
e tem que reprovar. Resolver o duplicado tem que passar.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "claim_unico", ROOT / "scripts/check-rodin-power-claim-unico.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def base_texts():
    return {p: (ROOT / p).read_text(errors="replace")
            for p in mod.DRIVERS + mod.CONFIGS}


class ClaimUnico(unittest.TestCase):
    def test_base_real_passa(self):
        self.assertEqual(mod.check(base_texts()), [])

    def test_co_habilitacao_reprova(self):
        t = base_texts()
        cfg = "arch/arm64/configs/rodin_defconfig"
        t[cfg] = t[cfg].replace(
            "# CONFIG_BATTERY_RODIN_DIAG is not set",
            "CONFIG_BATTERY_RODIN_DIAG=m")
        self.assertTrue(any("co-habilitacao" in e
                            for e in mod.check(t)))

    def test_terceiro_reivindicante_reprova(self):
        t = base_texts()
        drv = "drivers/power/supply/mt6363-charger-rodin.c"
        t[drv] += '\n{ .compatible = "mediatek,mt6375-gauge" },\n'
        self.assertTrue(any("duplicado" in e for e in mod.check(t)))

    def test_duplicado_novo_reprova(self):
        t = base_texts()
        drv = "drivers/thermal/mt6899-lvts.c"
        t[drv] += '\n{ .compatible = "mediatek,mt6375-chg" },\n'
        self.assertTrue(any("duplicado" in e for e in mod.check(t)))

    def test_resolver_duplicado_passa(self):
        t = base_texts()
        drv = "drivers/power/supply/rodin-battery-diag.c"
        t[drv] = t[drv].replace(
            '{ .compatible = "mediatek,mt6375-gauge" },', "")
        self.assertEqual(mod.check(t), [])

    def test_arquivo_ausente_reprova(self):
        t = base_texts()
        del t["drivers/mfd/mt6375-rodin.c"]
        self.assertTrue(mod.check(t))


if __name__ == "__main__":
    unittest.main()
