#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do cluster providers (fase B): cada um obrigado a
falhar nomeando schema/no. NAO-FLASHABLE, HW=0.

Fixture = copia dos 5 schemas + dtsi reais que contem os nos
provider/rails; mutacao e textual sobre a copia, nunca sobre
a arvore. Verde aqui prova que o gate morde, nao que o DTB
valida contra dtschema (fase B upstream).
"""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/ci/check-providers-binding.py"
DTS_FILES = [
    "mt6899.dtsi", "mt6899-mt6363.dtsi", "mt6899-i2c-spi.dtsi",
    "mt6899-gpio-eint.dtsi", "mt6899-apu-root.dtsi",
    "mt6899-nfc.dtsi", "mt6899-sensors.dtsi",
]


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "check_providers_binding", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ProvidersBindingTest(unittest.TestCase):
    def setUp(self):
        self.mod = load_checker()
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bindings = self.tmp / "bindings"
        for rel in self.mod.SCHEMAS:
            src = ROOT / "Documentation/devicetree/bindings" / rel
            dst = self.bindings / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
        self.dts = self.tmp / "dts"
        self.dts.mkdir()
        for name in DTS_FILES:
            shutil.copy(
                ROOT / "arch/arm64/boot/dts/mediatek" / name,
                self.dts / name)

    def run_checker(self):
        return self.mod.main([
            "--bindings-dir", str(self.bindings),
            "--dts-dir", str(self.dts)])

    def mutate(self, path, old, new, count=1):
        text = path.read_text()
        self.assertIn(old, text, f"ancora ausente em {path}: {old!r}")
        path.write_text(text.replace(old, new, count))

    def test_fixture_valida_passa(self):
        self.assertEqual(self.run_checker(), 0)

    def test_status_okay_no_schema_falha(self):
        self.mutate(self.bindings / "spmi/mediatek,mt6899-spmi.yaml",
                    "const: disabled", "const: okay")
        self.assertEqual(self.run_checker(), 1)

    def test_fechamento_aberto_falha(self):
        self.mutate(self.bindings / "pinctrl/mediatek,mt6899-pinctrl.yaml",
                    "unevaluatedProperties: false",
                    "unevaluatedProperties: true")
        self.assertEqual(self.run_checker(), 1)

    def test_example_okay_falha(self):
        self.mutate(
            self.bindings / "iommu/mediatek,rv-apummu-mt6899.yaml",
            'status = "disabled";\n        };',
            'status = "okay";\n        };')
        self.assertEqual(self.run_checker(), 1)

    def test_compatible_removido_do_enum_falha(self):
        self.mutate(
            self.bindings / "clock/mediatek,mt6899-imp-iic-wrap.yaml",
            "          - mediatek,mt6899-imp_iic_wrap_c\n", "")
        self.assertEqual(self.run_checker(), 1)

    def test_no_spmi_flip_okay_no_dts_falha(self):
        # primeiro status apos o compatible do spmi em mt6899.dtsi
        path = self.dts / "mt6899.dtsi"
        text = path.read_text()
        anchor = 'compatible = "mediatek,mt6899-spmi";'
        head, tail = text.split(anchor, 1)
        tail = tail.replace('status = "disabled";',
                            'status = "okay";', 1)
        path.write_text(head + anchor + tail)
        self.assertEqual(self.run_checker(), 1)

    def test_regulator_always_on_falha(self):
        self.mutate(self.dts / "mt6899-mt6363.dtsi",
                    'regulator-name = "mt6363_vbuck1";',
                    'regulator-name = "mt6363_vbuck1";\n'
                    '\t\t\t\tregulator-always-on;')
        self.assertEqual(self.run_checker(), 1)

    def test_rail_inventado_falha(self):
        self.mutate(self.dts / "mt6899-mt6363.dtsi",
                    'regulator-compatible = "VBUCK7";',
                    'regulator-compatible = "VBUCK9";')
        self.assertEqual(self.run_checker(), 1)

    def test_nodename_vendor_revertido_falha(self):
        # mutante noite-0512/09: gap upstream 4->1 (so isink-load);
        # reverter qualquer rename canonico reabre o gap e falha
        for canonico, vendor in (("vio0p75", "vio075"),
                                 ("vrf0p9", "vrf09"),
                                 ("vrf-io18", "vrfio18")):
            with self.subTest(canonico=canonico):
                path = self.dts / "mt6899-mt6363.dtsi"
                orig = path.read_text()
                self.mutate(path, f": {canonico} {{",
                            f": {vendor} {{")
                self.assertEqual(self.run_checker(), 1)
                path.write_text(orig)

    def test_swap_compatible_vbuck7_vrf09_falha(self):
        # conjunto+gap identicos; so o pareamento no<->compatible
        # pega buck VBUCK7 trocado com LDO VRF09 (e VRFIO18 idem)
        path = self.dts / "mt6899-mt6363.dtsi"
        text = path.read_text()
        text = text.replace('regulator-compatible = "VBUCK7";',
                            'regulator-compatible = "SWAP";', 1)
        text = text.replace('regulator-compatible = "VRF09";',
                            'regulator-compatible = "VBUCK7";', 1)
        text = text.replace('regulator-compatible = "SWAP";',
                            'regulator-compatible = "VRF09";', 1)
        path.write_text(text)
        self.assertEqual(self.run_checker(), 1)

    def test_swap_modes_ramp_vbuck7_vrfio18_falha(self):
        # modes/ramp divergentes buck<->LDO sem tocar conjunto
        path = self.dts / "mt6899-mt6363.dtsi"
        text = path.read_text()
        anchor = 'regulator-name = "mt6363_vbuck7";'
        head, tail = text.split(anchor, 1)
        tail = tail.replace(
            "regulator-enable-ramp-delay = <300>;",
            "regulator-enable-ramp-delay = <180>;", 1)
        tail = tail.replace("regulator-allowed-modes = <0 1 2>;",
                            "regulator-allowed-modes = <0 2>;", 1)
        path.write_text(head + anchor + tail)
        self.assertEqual(self.run_checker(), 1)

    def test_regulator_name_duplicado_falha(self):
        self.mutate(self.dts / "mt6899-mt6363.dtsi",
                    'regulator-name = "mt6363_vrfio18";',
                    'regulator-name = "mt6363_vrf09";')
        self.assertEqual(self.run_checker(), 1)

    def test_override_spmi_okay_falha(self):
        # "&spmi {" nao vira no no parse_dts: flip via override
        # appended era invisivel p/ este gate
        path = self.dts / "mt6899.dtsi"
        path.write_text(path.read_text()
                        + '\n&spmi {\n\tstatus = "okay";\n};\n')
        self.assertEqual(self.run_checker(), 1)

    def test_override_spmi_delete_status_falha(self):
        path = self.dts / "mt6899.dtsi"
        path.write_text(path.read_text()
                        + "\n&spmi {\n\t/delete-property/ status;\n};\n")
        self.assertEqual(self.run_checker(), 1)

    def test_override_mt6363_okay_falha(self):
        path = self.dts / "mt6899-mt6363.dtsi"
        path.write_text(path.read_text()
                        + '\n&mt6363 {\n\tstatus = "okay";\n};\n')
        self.assertEqual(self.run_checker(), 1)

    def test_fixed_clock_disabled_falha(self):
        self.mutate(self.dts / "mt6899.dtsi",
                    'compatible = "fixed-clock";\n'
                    '\t\t#clock-cells = <0>;\n'
                    '\t\tclock-frequency = <26000000>;',
                    'compatible = "fixed-clock";\n'
                    '\t\t#clock-cells = <0>;\n'
                    '\t\tclock-frequency = <26000000>;\n'
                    '\t\tstatus = "disabled";')
        self.assertEqual(self.run_checker(), 1)


if __name__ == "__main__":
    unittest.main()
