#!/usr/bin/env python3
"""F5 pinctrl binding+DT: checker verde na arvore e vermelho em mutacao."""
import importlib.util, pathlib, shutil, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-pinctrl-binding-dt.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)

FILES = [chk.BIND, chk.EINT_BIND, chk.DTSI, chk.PINMUX, chk.GPIOE, chk.HDR]
DTS_EXTRA = ["arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"]


class PinctrlBindingDt(unittest.TestCase):
    def test_arvore_real_pass(self):
        self.assertEqual(chk.check_root(ROOT), [])

    def _mutant(self, rel, old, new):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for f in FILES + DTS_EXTRA:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, dst)
        # glob mt6899*.dts* do checker: so os copiados existem no tmp
        p = tmp / rel
        t = p.read_text()
        self.assertIn(old, t, (rel, old))
        p.write_text(t.replace(old, new, 1))
        return chk.check_root(tmp)

    def test_mutacoes_falham(self):
        cases = [
            # DT: endereco, nome, gpio-ranges, status, eint, consumidor
            (chk.DTSI, "<0 0x11b30000 0 0x1000>", "<0 0x11b31000 0 0x1000>"),
            (chk.DTSI, '"iocfg_rt1"', '"iocfg_rtX"'),
            (chk.DTSI, "gpio-ranges = <&pio 0 0 235>;", "gpio-ranges = <&pio 0 0 234>;"),
            (chk.PINMUX, 'status = "disabled";', 'status = "okay";'),
            (chk.DTSI, "gpio-ranges = <&pio 0 0 235>;",
             "gpio-ranges = <&pio 0 0 235>;\n\t\t\tmediatek,eint = <&eint>;"),
            (chk.DTSI, "gpio-ranges = <&pio 0 0 235>;",
             "gpio-ranges = <&pio 0 0 235>;\n\t\t\tpinctrl-0 = <&uart0_pins>;"),
            # binding: const reg, status livre
            (chk.BIND, "0x11b30000", "0x11b31000"),
            (chk.BIND, "const: disabled", "enum: [disabled, okay]"),
            # binding EINT: status livre ou fora do required
            (chk.EINT_BIND, "const: disabled", "enum: [disabled, okay]"),
            (chk.EINT_BIND, "  - mediatek,pins\n  - status\n",
             "  - mediatek,pins\n"),
            # driver: base e npins
            (chk.HDR, '{ "iocfg_rt1",\t0x11b30000 }', '{ "iocfg_rt1",\t0x11b31000 }'),
            (chk.HDR, "#define MT6899_NPINS\t\t235", "#define MT6899_NPINS\t\t234"),
        ]
        for rel, old, new in cases:
            with self.subTest(rel=rel, old=old):
                self.assertTrue(self._mutant(rel, old, new),
                                f"mutacao passou verde: {rel} {old!r}")


if __name__ == "__main__":
    unittest.main()
