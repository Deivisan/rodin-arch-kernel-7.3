#!/usr/bin/env python3
"""Okay x driver / shape (caca3 lane5): base real passa, mutante
de cada classe reprova. NAO-FLASHABLE, HW=0, sem flip."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "okay_driver", ROOT / "scripts/check-rodin-dts-okay-driver.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def load():
    dts = ROOT / "arch/arm64/boot/dts/mediatek"
    files = {p.name: p.read_text() for p in sorted(dts.glob("*.dts*"))}
    evidence = {k: (ROOT / rel).read_text()
                for k, rel in mod.EVIDENCE_FILES.items()}
    return files, evidence


class OkayDriver(unittest.TestCase):
    def run_mut(self, mutate):
        files, evidence = load()
        before = (dict(files), dict(evidence))
        mutate(files, evidence)
        # Mutante no-op (needle que apodreceu vs DTS real) nao
        # prova nada: era o caso do label duplicado, cuja
        # string do stub ganhou regulator-name e o replace
        # virou identidade em silencio.
        self.assertNotEqual((files, evidence), before,
                            "mutante no-op: needle nao casa o DTS real")
        return mod.check_texts(files, evidence)[0]

    def assertFails(self, mutate, needle):
        errors = self.run_mut(mutate)
        self.assertTrue(any(needle in e for e in errors),
                        f"{needle!r} nao em {errors}")

    def test_base_real_passes(self):
        files, evidence = load()
        errors, census = mod.check_texts(files, evidence)
        self.assertEqual(errors, [])
        self.assertEqual(census["available"], 19)
        self.assertEqual(census["compats"]["arm,armv8"], 8)

    def test_okay_sem_driver_registrado(self):
        # uart0 troca de compatible: okay sem driver na tabela.
        def mut(files, _ev):
            files["mt6899.dtsi"] = files["mt6899.dtsi"].replace(
                'compatible = "mediatek,mt6577-uart";',
                'compatible = "mediatek,mt6899-uart-inventado";', 1)
        self.assertFails(mut, "sem driver registrado")

    def test_driver_desligado_no_defconfig(self):
        def mut(_files, ev):
            ev["defconfig"] = ev["defconfig"].replace(
                "CONFIG_SERIAL_8250_MT6577=y",
                "# CONFIG_SERIAL_8250_MT6577 is not set")
        self.assertFails(mut, "okay sem driver provado")

    def test_compatible_duplicado_disponivel(self):
        # Segundo fixed-clock alem do teto x3 (okay implicito).
        def mut(files, _ev):
            files["mt6899-rodin.dts"] += (
                "\n/ { clkextra: clkextra {"
                ' compatible = "fixed-clock";'
                " #clock-cells = <0>; clock-frequency = <26000000>;"
                " }; };\n")
        self.assertFails(mut, "compatible duplicado")

    def test_shape_phandle_inexistente(self):
        def mut(files, _ev):
            name = "mt6899-rodin-panel-o10-shape.dts"
            files[name] = files[name].replace(
                "remote-endpoint = <&panel_in>;",
                "remote-endpoint = <&panel_que_nao_existe>;", 1)
        self.assertFails(mut, "phandle &panel_que_nao_existe")

    def test_shape_label_duplicado(self):
        def mut(files, _ev):
            name = "mt6899-rodin-panel-o10-shape.dts"
            files[name] = files[name].replace(
                'mt6368_vibr: regulator-vibr '
                '{ regulator-name = "mt6368_vibr"; };',
                'pio: regulator-vibr '
                '{ regulator-name = "mt6368_vibr"; };', 1)
        self.assertFails(mut, "label duplicado pio")

    def test_shape_stub_com_compatible(self):
        # Stub ganha compatible: okay implicito sem driver no shape.
        def mut(files, _ev):
            name = "mt6899-rodin-panel-o10-shape.dts"
            files[name] = files[name].replace(
                "pio: pinctrl {",
                'pio: pinctrl { compatible = "mediatek,mt6899-pinctrl";',
                1)
        self.assertFails(mut, "no disponivel")


if __name__ == "__main__":
    unittest.main()
