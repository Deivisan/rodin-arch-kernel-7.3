#!/usr/bin/env python3
"""Testes do checker anti-decoy GPU Mali MT6899 (lane8 produtividade).

Fixtures sinteticas minimas; phandles ficticios so p/ provar o gate
estrutural, nenhum provider/rate real e afirmado. Os mutantes M1-M4/
M7 sao os decoys provados contra check-rodin-gpu-mali-disabled.py
(passam nele, tem que reprovar aqui).
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-gpu-anti-decoy.py"
spec = importlib.util.spec_from_file_location("gpu_anti_decoy", CHECKER)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

GPU = """
gpu: gpu@13000000 {
\tcompatible = "mediatek,mt6899-mali", "arm,mali-valhall-csf";
\treg = <0 0x13000000 0 0x480000>;
\tstatus = "disabled";
};
"""
RODIN = '&gpu {\n\tstatus = "disabled";\n};\n'
CFG = {"rodin_defconfig": "CONFIG_DRM_PANTHOR=m\n"
       "# CONFIG_DRM_PANFROST is not set\n"}


def base():
    return {"mt6899-gpu.dtsi": GPU, "mt6899-rodin.dts": RODIN}


class AntiDecoyTest(unittest.TestCase):
    def ok(self, dts, cfg=None):
        self.assertEqual(mod.validate(dts, cfg or CFG), [])

    def bad(self, dts, cfg=None, needle=""):
        errs = mod.validate(dts, cfg or CFG)
        self.assertTrue(errs, "mutante passou (decoy invisivel)")
        if needle:
            self.assertTrue(any(needle in e for e in errs),
                            f"{needle!r} fora de {errs}")

    def test_base_passa(self):
        self.ok(base())

    def test_mali_em_comentario_nao_reprova(self):
        dts = base()
        dts["mt6899-clocks.dtsi"] = (
            '/* vendor mali@13000000 "arm,mali-valhall" clocks */\n'
            "clk: clock-controller@10000000 { status = \"okay\"; };\n")
        self.ok(dts)

    def test_m1_decoy_rodin_panfrost_okay_supply_inventado(self):
        dts = base()
        dts["mt6899-rodin.dts"] = RODIN + (
            '/soc { mali@13000000 { compatible = "arm,mali-valhall";'
            ' reg = <0 0x13000000 0 0x480000>; clocks = <&fake 1>;'
            ' mali-supply = <&fake_reg>; status = "okay"; }; };\n')
        self.bad(dts, needle="decoy")

    def test_m2_decoy_segundo_no_no_gpu_dtsi(self):
        dts = base()
        dts["mt6899-gpu.dtsi"] = GPU + (
            'mali2: mali@13000000 { compatible = "arm,mali-valhall-csf";'
            ' clocks = <&fake>; status = "okay"; };\n')
        self.bad(dts, needle="decoy")

    def test_m3_overlay_fragment_target_gpu(self):
        dts = base()
        dts["mt6899-rodin.dts"] = RODIN + (
            '/ { fragment@9 { target = <&gpu>; __overlay__ {'
            ' status = "okay"; clocks = <&fake>;'
            ' mali-supply = <&fake_reg>; }; }; };\n')
        self.bad(dts, needle="overlay")

    def test_m4_decoy_terceiro_dtsi(self):
        dts = base()
        dts["mt6899-clocks.dtsi"] = (
            'mali@13000000 { compatible = "arm,mali-valhall";'
            ' status = "okay"; clocks = <&fake>; };\n')
        self.bad(dts, needle="decoy")

    def test_m7_overlay_target_path(self):
        dts = base()
        dts["mt6899-clocks.dtsi"] = (
            '/ { fragment@1 { target-path = "/soc/mali@13000000";'
            ' __overlay__ { status = "okay"; }; }; };\n')
        self.bad(dts, needle="target-path")

    def test_dtso_decoy(self):
        dts = base()
        dts["mt6899-rodin-gpu.dtso"] = (
            '&gpu { status = "okay"; clocks = <&fake>; };\n')
        self.bad(dts, needle="&gpu fora")

    def test_canonico_okay_ou_com_supply_nome_alternativo(self):
        dts = base()
        dts["mt6899-gpu.dtsi"] = GPU.replace('"disabled"', '"okay"')
        self.bad(dts, needle="status")
        dts = base()
        dts["mt6899-gpu.dtsi"] = GPU.replace(
            'status = "disabled";',
            'gpu-supply = <&fake_reg>;\n\tstatus = "disabled";')
        self.bad(dts, needle="gpu-supply")

    def test_canonico_ausente_ou_duplicado(self):
        self.bad({"mt6899-rodin.dts": RODIN}, needle="canonico")
        dts = base()
        dts["copia/mt6899-gpu.dtsi"] = GPU
        self.bad(dts, needle="canonico")

    def test_panfrost_em_defconfig_vizinho_e_panthor_y(self):
        cfg = dict(CFG, **{"rodin2_defconfig": "CONFIG_DRM_PANFROST=y\n"})
        self.bad(base(), cfg, needle="PANFROST")
        cfg = dict(CFG, **{"frag/gpu.config": "CONFIG_DRM_PANTHOR=y\n"})
        self.bad(base(), cfg, needle="PANTHOR=y")
        cfg = dict(CFG, **{"x.config": "CONFIG_DRM_LIMA=m\n"})
        self.bad(base(), cfg, needle="LIMA")

    def test_scan_vazio_fail_closed(self):
        self.assertTrue(mod.validate({}, CFG))
        self.assertTrue(mod.validate(base(), {}))


if __name__ == "__main__":
    unittest.main()
